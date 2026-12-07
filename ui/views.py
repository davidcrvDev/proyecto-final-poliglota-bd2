#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 1 - Vistas de la interfaz web.

La capa de presentacion no sabe nada de SQL, de Gemini ni de Cassandra: solo
recoge lo que el usuario pide, se lo pasa al orquestador y devuelve lo que este
reporta. Toda la logica vive en agentes/ y toda la conexion en db/.
"""

import json
from pathlib import Path

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET, require_POST

from agentes import llm
from agentes.orquestador import FASES, MAX_REGISTROS, MIN_REGISTROS, RangoInvalido, validar_cantidad
from db.conexiones import MONGO_DB_NAME, CASSANDRA_KEYSPACE, NEO4J_BROWSER, estado_motores
from ui import ejecuciones

DIR_EJEMPLOS = Path(settings.BASE_DIR) / "ejemplos_sql"


# ---------------------------------------------------------------------------
# Pagina principal
# ---------------------------------------------------------------------------
@require_GET
def index(request):
    return render(request, "ui/index.html", {
        "fases": FASES,
        "min_registros": MIN_REGISTROS,
        "max_registros": MAX_REGISTROS,
        "mongo_db": MONGO_DB_NAME,
        "cassandra_keyspace": CASSANDRA_KEYSPACE,
        "neo4j_browser": NEO4J_BROWSER,
    })


# ---------------------------------------------------------------------------
# Infraestructura y proveedor de IA
# ---------------------------------------------------------------------------
@require_GET
def api_motores(request):
    """Semaforo de los cinco motores + estado de la cascada de proveedores."""
    motores = estado_motores()
    return JsonResponse({
        "motores": motores,
        "todos_ok": all(m["ok"] for m in motores.values()),
        "ia": {
            "activo": llm.proveedor_activo(),
            "hay_proveedor": llm.hay_proveedor(),
            "cascada": llm.diagnostico(),
        },
    })


# ---------------------------------------------------------------------------
# Scripts de ejemplo incluidos
# ---------------------------------------------------------------------------
@require_GET
def api_ejemplos(request):
    if not DIR_EJEMPLOS.exists():
        return JsonResponse({"ejemplos": []})
    ejemplos = [
        {"nombre": f.name, "tamano": f.stat().st_size}
        for f in sorted(DIR_EJEMPLOS.glob("*.sql"))
    ]
    return JsonResponse({"ejemplos": ejemplos})


@require_GET
def api_ejemplo(request, nombre: str):
    archivo = (DIR_EJEMPLOS / nombre).resolve()
    # Nadie sale de ejemplos_sql/ con un ../ en el nombre.
    if DIR_EJEMPLOS.resolve() not in archivo.parents or not archivo.is_file():
        return JsonResponse({"error": "Ejemplo no encontrado."}, status=404)
    return JsonResponse({"nombre": nombre, "sql": archivo.read_text(encoding="utf-8")})


# ---------------------------------------------------------------------------
# Lanzar el flujo
# ---------------------------------------------------------------------------
@require_POST
def api_ejecutar(request):
    """
    Arranca una corrida y devuelve su id de inmediato.

    El trabajo pesado corre en un hilo: esta vista NO espera a que termine, por
    eso la interfaz nunca se congela.
    """
    archivo = request.FILES.get("archivo")
    if archivo:
        try:
            sql = archivo.read().decode("utf-8")
        except UnicodeDecodeError:
            return JsonResponse(
                {"error": "El archivo no esta codificado en UTF-8."}, status=400
            )
        nombre = archivo.name
    else:
        sql = request.POST.get("sql", "")
        nombre = request.POST.get("nombre", "script_pegado.sql")

    if not sql.strip():
        return JsonResponse(
            {"error": "No se recibio ningun script SQL para procesar."}, status=400
        )

    try:
        registros = validar_cantidad(request.POST.get("registros", 5))
    except RangoInvalido as e:
        return JsonResponse({"error": str(e)}, status=400)

    dialecto = request.POST.get("dialecto") or None
    if dialecto not in (None, "", "mysql", "postgres"):
        return JsonResponse({"error": "Dialecto invalido."}, status=400)
    dialecto = dialecto or None

    fases_crudas = request.POST.get("fases", "")
    fases = [int(f) for f in fases_crudas.split(",") if f.strip().isdigit()]

    corrida = ejecuciones.crear(sql, registros, nombre, dialecto)
    if fases and sorted(fases) != list(FASES.keys()):
        corrida.lanzar_fases(fases)
    else:
        corrida.lanzar_todo()

    return JsonResponse({"id": corrida.id, "registros": registros, "origen": nombre})


@require_GET
def api_estado(request, id_corrida: str):
    """Devuelve solo los eventos posteriores a 'desde'. Lo llama el polling."""
    corrida = ejecuciones.obtener(id_corrida)
    if not corrida:
        return JsonResponse({"error": "Ejecucion no encontrada."}, status=404)
    try:
        desde = int(request.GET.get("desde", 0))
    except ValueError:
        desde = 0
    return JsonResponse(corrida.estado(desde), json_dumps_params={"default": str})


@require_GET
def api_descargar(request, id_corrida: str):
    """Descarga el script corregido por el agente."""
    corrida = ejecuciones.obtener(id_corrida)
    if not corrida:
        return JsonResponse({"error": "Ejecucion no encontrada."}, status=404)

    sql = corrida.ejecucion.sql_corregido
    if not sql:
        return JsonResponse(
            {"error": "Todavia no hay script corregido para esta ejecucion."}, status=404
        )

    base = Path(corrida.ejecucion.nombre_origen).stem
    respuesta = HttpResponse(sql, content_type="text/plain; charset=utf-8")
    respuesta["Content-Disposition"] = f'attachment; filename="{base}_corregido.sql"'
    return respuesta
