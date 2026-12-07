#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
CAPA 2 - Puerta unica hacia los modelos de lenguaje.

Todo agente del proyecto llama a una sola funcion:

    from agentes import llm
    texto = llm.generar(prompt)

Debajo hay una CASCADA de proveedores configurable desde el .env. Si el
proveedor principal falla por cuota agotada, modelo retirado o saturacion,
se baja al siguiente sin abortar el pipeline a mitad de camino.

    LLM_PROVIDERS=gemini                  # solo Gemini (por defecto)
    LLM_PROVIDERS=gemini,openrouter       # Gemini y, si falla, OpenRouter
    LLM_PROVIDERS=gemini,anthropic        # Gemini y, si falla, Claude

Por que importa aqui: la capa gratuita de Gemini permite 20 peticiones por
modelo y por dia, y el pipeline completo consume cuatro. En una sustentacion en
vivo quedarse sin cuota a mitad de la demostracion seria fatal; esta cascada es
el seguro.

ESTADO DE LA IMPLEMENTACION
    gemini      IMPLEMENTADO y en uso.
    openrouter  Arquitectura lista, cuerpo sin escribir (ver la clase).
    anthropic   Arquitectura lista, cuerpo sin escribir (ver la clase).

Para activar uno de los dos pendientes basta con escribir su metodo _invocar()
y anadir su nombre a LLM_PROVIDERS. Ningun otro archivo del proyecto cambia.
"""

import os
from typing import List, Optional

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


# ---------------------------------------------------------------------------
# Clasificacion de errores
# ---------------------------------------------------------------------------
# Senales de que el problema es del proveedor y conviene rotar, no de nuestro
# prompt. Un 400 por prompt invalido, en cambio, se propaga: rotar no ayudaria.
SENALES_ROTAR = (
    "429", "RESOURCE_EXHAUSTED", "quota", "rate limit",
    "404", "not found", "no longer available",
    "503", "overloaded", "UNAVAILABLE",
    "500", "internal error",
    "timeout", "deadline",
)


def _conviene_rotar(error: Exception) -> bool:
    texto = str(error).lower()
    return any(s.lower() in texto for s in SENALES_ROTAR)


class SinProveedorDisponible(RuntimeError):
    """Ningun proveedor de la cascada pudo responder."""


# ---------------------------------------------------------------------------
# Contrato comun
# ---------------------------------------------------------------------------
class ProveedorLLM:
    """
    Contrato que cumple cualquier proveedor.

    Un proveedor nuevo solo necesita: nombre, lista de modelos, saber si esta
    configurado, y como invocar un modelo. La rotacion entre modelos y el
    manejo de errores los resuelve esta clase base.
    """

    nombre = "base"

    def __init__(self) -> None:
        self.modelos: List[str] = []
        self.modelo_activo: Optional[str] = None

    def configurado(self) -> bool:
        """True si hay API key y dependencias para usar este proveedor."""
        raise NotImplementedError

    def _invocar(self, modelo: str, prompt: str) -> str:
        """Llamada cruda a un modelo concreto. La implementa cada proveedor."""
        raise NotImplementedError

    def generar(self, prompt: str) -> str:
        """
        Intenta el modelo activo y, si falla por cuota o indisponibilidad,
        rota al siguiente modelo del mismo proveedor.
        """
        candidatos = list(self.modelos)
        if self.modelo_activo and self.modelo_activo in candidatos:
            candidatos.remove(self.modelo_activo)
            candidatos.insert(0, self.modelo_activo)

        ultimo: Optional[Exception] = None
        for modelo in candidatos:
            try:
                respuesta = self._invocar(modelo, prompt)
            except Exception as e:
                ultimo = e
                if _conviene_rotar(e):
                    continue
                raise
            self.modelo_activo = modelo
            return respuesta

        raise SinProveedorDisponible(
            f"{self.nombre}: ningun modelo respondio. Ultimo error: {ultimo}"
        )


# ---------------------------------------------------------------------------
# Gemini - IMPLEMENTADO
# ---------------------------------------------------------------------------
class ProveedorGemini(ProveedorLLM):
    """
    Google Gemini via el paquete google-genai.

    El enunciado del taller anterior proponia 'gemini-2.5-flash', pero Google lo
    retiro para las cuentas nuevas: la API responde 404 'no longer available to
    new users'. Se usa el flash vigente y se rota entre alternativas verificadas.
    """

    nombre = "gemini"

    def __init__(self) -> None:
        super().__init__()
        principal = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
        alternativos = os.getenv(
            "GEMINI_MODELOS_ALTERNATIVOS", "gemini-3.1-flash-lite,gemini-3.6-flash"
        )
        self.modelos = [principal] + [
            m.strip() for m in alternativos.split(",") if m.strip() and m.strip() != principal
        ]
        self._cliente = None

    def configurado(self) -> bool:
        if not os.getenv("GEMINI_API_KEY"):
            return False
        try:
            import google.genai  # noqa: F401
        except ImportError:
            return False
        return True

    def _obtener_cliente(self):
        if self._cliente is None:
            from google import genai

            self._cliente = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
        return self._cliente

    def _invocar(self, modelo: str, prompt: str) -> str:
        respuesta = self._obtener_cliente().models.generate_content(
            model=modelo, contents=prompt
        )
        return respuesta.text or ""


# ---------------------------------------------------------------------------
# OpenRouter - ARQUITECTURA LISTA, CUERPO PENDIENTE
# ---------------------------------------------------------------------------
class ProveedorOpenRouter(ProveedorLLM):
    """
    OpenRouter: un unico API key da acceso a modelos de varias casas.

    PARA ACTIVARLO:
      1. pip install requests  (o usar httpx)
      2. Escribir _invocar() con un POST a
         https://openrouter.ai/api/v1/chat/completions
         Cabeceras: Authorization: Bearer <OPENROUTER_API_KEY>
         Cuerpo:    {"model": modelo,
                     "messages": [{"role": "user", "content": prompt}]}
         Respuesta: data["choices"][0]["message"]["content"]
      3. En el .env:
            OPENROUTER_API_KEY=sk-or-...
            OPENROUTER_MODEL=...
            LLM_PROVIDERS=gemini,openrouter
    """

    nombre = "openrouter"

    def __init__(self) -> None:
        super().__init__()
        principal = os.getenv("OPENROUTER_MODEL", "")
        self.modelos = [m for m in [principal] if m]

    def configurado(self) -> bool:
        return bool(os.getenv("OPENROUTER_API_KEY")) and bool(self.modelos)

    def _invocar(self, modelo: str, prompt: str) -> str:
        raise NotImplementedError(
            "ProveedorOpenRouter no esta implementado. "
            "Ver las instrucciones en el docstring de la clase."
        )


# ---------------------------------------------------------------------------
# Anthropic - ARQUITECTURA LISTA, CUERPO PENDIENTE
# ---------------------------------------------------------------------------
class ProveedorAnthropic(ProveedorLLM):
    """
    API directa de Claude (Anthropic).

    PARA ACTIVARLO:
      1. pip install anthropic
      2. Escribir _invocar() con el SDK oficial: crear un mensaje y devolver el
         texto del primer bloque de contenido.
      3. En el .env:
            ANTHROPIC_API_KEY=sk-ant-...
            ANTHROPIC_MODEL=<id del modelo>
            LLM_PROVIDERS=gemini,anthropic

    NOTA: al implementarlo, confirmar el ID de modelo vigente y la firma exacta
    del SDK contra la documentacion oficial de Anthropic, no de memoria.
    """

    nombre = "anthropic"

    def __init__(self) -> None:
        super().__init__()
        principal = os.getenv("ANTHROPIC_MODEL", "")
        self.modelos = [m for m in [principal] if m]

    def configurado(self) -> bool:
        return bool(os.getenv("ANTHROPIC_API_KEY")) and bool(self.modelos)

    def _invocar(self, modelo: str, prompt: str) -> str:
        raise NotImplementedError(
            "ProveedorAnthropic no esta implementado. "
            "Ver las instrucciones en el docstring de la clase."
        )


# ---------------------------------------------------------------------------
# La cascada
# ---------------------------------------------------------------------------
_REGISTRO = {
    "gemini": ProveedorGemini,
    "openrouter": ProveedorOpenRouter,
    "anthropic": ProveedorAnthropic,
}

_cascada: Optional[List[ProveedorLLM]] = None
_activo: Optional[ProveedorLLM] = None


def _construir_cascada() -> List[ProveedorLLM]:
    global _cascada
    if _cascada is None:
        nombres = [
            n.strip().lower()
            for n in os.getenv("LLM_PROVIDERS", "gemini").split(",")
            if n.strip()
        ]
        _cascada = [_REGISTRO[n]() for n in nombres if n in _REGISTRO]
    return _cascada


def reiniciar() -> None:
    """Fuerza releer el .env. Util tras cambiar la configuracion sin reiniciar."""
    global _cascada, _activo
    _cascada = None
    _activo = None


def hay_proveedor() -> bool:
    """True si al menos un proveedor de la cascada esta configurado."""
    return any(p.configurado() for p in _construir_cascada())


def proveedor_activo() -> str:
    """
    Texto corto con el proveedor y modelo que esta respondiendo.
    La interfaz lo muestra en vivo durante la ejecucion.
    """
    if _activo and _activo.modelo_activo:
        return f"{_activo.nombre} · {_activo.modelo_activo}"
    for p in _construir_cascada():
        if p.configurado():
            modelo = p.modelos[0] if p.modelos else "?"
            return f"{p.nombre} · {modelo} (sin usar aun)"
    return "sin proveedor configurado"


def diagnostico() -> List[dict]:
    """Estado de cada proveedor de la cascada. Lo usa la interfaz."""
    return [
        {
            "nombre": p.nombre,
            "configurado": p.configurado(),
            "modelos": p.modelos,
            "activo": _activo is p,
        }
        for p in _construir_cascada()
    ]


def generar(prompt: str) -> str:
    """
    Pide una respuesta al primer proveedor disponible de la cascada.

    Rota de modelo dentro del proveedor y, si se agota, pasa al siguiente.
    Lanza SinProveedorDisponible solo cuando ya no queda ninguno.
    """
    global _activo

    cascada = _construir_cascada()
    configurados = [p for p in cascada if p.configurado()]

    if not configurados:
        raise SinProveedorDisponible(
            "Ningun proveedor de IA esta configurado. Defina GEMINI_API_KEY en el "
            "archivo .env (o anada otro proveedor a LLM_PROVIDERS)."
        )

    # El que ya venia respondiendo va primero: evita reintentar uno agotado.
    if _activo in configurados:
        configurados.remove(_activo)
        configurados.insert(0, _activo)

    ultimo: Optional[Exception] = None
    for proveedor in configurados:
        try:
            respuesta = proveedor.generar(prompt)
        except NotImplementedError as e:
            ultimo = e
            continue
        except Exception as e:
            ultimo = e
            if _conviene_rotar(e):
                continue
            raise
        _activo = proveedor
        return respuesta

    raise SinProveedorDisponible(
        f"Ningun proveedor de la cascada respondio. Ultimo error: {ultimo}"
    )
