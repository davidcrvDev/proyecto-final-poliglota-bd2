/* ------------------------------------------------------------------
   Interfaz del pipeline poliglota.

   El flujo tarda minutos, asi que el navegador NO espera la respuesta: el
   servidor devuelve un id de corrida y aqui se consulta el estado cada segundo
   pidiendo solo los eventos nuevos. Asi la pagina nunca se congela, que es lo
   que exige la guia.
   ------------------------------------------------------------------ */
"use strict";

const $ = (sel) => document.querySelector(sel);
const CSRF = document.querySelector("[name=csrfmiddlewaretoken]").value;

let corridaActual = null;
let eventosLeidos = 0;
let temporizador = null;

/* ================= utilidades ================= */
function esc(valor) {
  return String(valor === null || valor === undefined ? "" : valor)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function tabla(cabeceras, filas) {
  const th = cabeceras.map((c) =>
    `<th class="${c.num ? "num" : ""}">${esc(c.texto ?? c)}</th>`).join("");
  const tr = filas.map((fila) =>
    "<tr>" + fila.map((celda) =>
      typeof celda === "object" && celda !== null
        ? `<td class="${celda.clase || ""}">${celda.html ?? esc(celda.texto)}</td>`
        : `<td>${esc(celda)}</td>`).join("") + "</tr>").join("");
  return `<table class="auditoria"><thead><tr>${th}</tr></thead><tbody>${tr}</tbody></table>`;
}

/* ================= semaforo de motores ================= */
async function cargarMotores() {
  try {
    const r = await fetch("/api/motores/");
    const d = await r.json();
    const chips = Object.entries(d.motores).map(([nombre, m]) =>
      `<span class="chip ${m.ok ? "ok" : "caido"}" title="${esc(m.detalle)}">${esc(nombre)}</span>`);
    chips.push(`<span class="chip ia" title="Cascada de proveedores">IA: ${esc(d.ia.activo)}</span>`);
    $("#semaforo").innerHTML = chips.join("");
    $("#proveedorIA").textContent = "IA: " + d.ia.activo;
  } catch (e) {
    $("#semaforo").innerHTML = '<span class="chip caido">sin respuesta del servidor</span>';
  }
}

async function cargarEjemplos() {
  try {
    const d = await (await fetch("/api/ejemplos/")).json();
    const sel = $("#ejemplos");
    d.ejemplos.forEach((e) => {
      const o = document.createElement("option");
      o.value = e.nombre; o.textContent = e.nombre;
      sel.appendChild(o);
    });
  } catch (e) { /* sin ejemplos, no es critico */ }
}

/* ================= carga del script ================= */
$("#archivo").addEventListener("change", (ev) => {
  const f = ev.target.files[0];
  if (!f) return;
  const lector = new FileReader();
  lector.onload = () => {
    $("#sqlOriginal").value = lector.result;
    $("#nombreArchivo").textContent = `Cargado: ${f.name} (${f.size} bytes)`;
    $("#ejemplos").value = "";
  };
  lector.readAsText(f, "UTF-8");
});

$("#ejemplos").addEventListener("change", async (ev) => {
  const nombre = ev.target.value;
  if (!nombre) return;
  const d = await (await fetch(`/api/ejemplo/${encodeURIComponent(nombre)}/`)).json();
  $("#sqlOriginal").value = d.sql;
  $("#nombreArchivo").textContent = `Ejemplo cargado: ${nombre}`;
  $("#archivo").value = "";
});

/* ================= validacion del rango 1-50 ================= */
const campoRegistros = $("#registros");
const MINR = Number(campoRegistros.min), MAXR = Number(campoRegistros.max);

function validarRegistros() {
  const v = Number(campoRegistros.value);
  if (!Number.isInteger(v) || v < MINR || v > MAXR) {
    $("#errorRegistros").textContent =
      `Debe ser un entero entre ${MINR} y ${MAXR}.`;
    return null;
  }
  $("#errorRegistros").textContent = "";
  return v;
}
campoRegistros.addEventListener("input", validarRegistros);

/* ================= lanzar ================= */
async function lanzar(fases) {
  const sql = $("#sqlOriginal").value.trim();
  if (!sql) { alert("Primero carga o pega un script SQL."); return; }
  const registros = validarRegistros();
  if (registros === null) { campoRegistros.focus(); return; }

  const cuerpo = new FormData();
  cuerpo.append("sql", sql);
  cuerpo.append("registros", registros);
  cuerpo.append("dialecto", $("#dialecto").value);
  cuerpo.append("nombre", ($("#nombreArchivo").textContent.match(/:\s*(\S+)/) || [, "script.sql"])[1]);
  if (fases && fases.length) cuerpo.append("fases", fases.join(","));

  $("#btnEjecutar").disabled = true;
  $("#btnFases").disabled = true;
  $("#consola").innerHTML = "";
  $("#btnDescargar").style.display = "none";
  eventosLeidos = 0;

  const r = await fetch("/api/ejecutar/", {
    method: "POST", body: cuerpo, headers: { "X-CSRFToken": CSRF },
  });
  const d = await r.json();
  if (!r.ok) {
    alert(d.error || "No se pudo iniciar la ejecucion.");
    $("#btnEjecutar").disabled = false; $("#btnFases").disabled = false;
    return;
  }
  corridaActual = d.id;
  temporizador = setInterval(consultar, 1000);
  consultar();
}

$("#btnEjecutar").addEventListener("click", () => lanzar(null));
$("#btnFases").addEventListener("click", () => {
  const fases = [...document.querySelectorAll(".chk-fase:checked")].map((c) => Number(c.value));
  if (!fases.length) { alert("Marca al menos una fase."); return; }
  lanzar(fases);
});

/* ================= polling ================= */
async function consultar() {
  if (!corridaActual) return;
  const d = await (await fetch(`/api/estado/${corridaActual}/?desde=${eventosLeidos}`)).json();

  d.eventos.forEach(pintarEvento);
  eventosLeidos = d.total_eventos;

  $("#barraProgreso").style.width = d.progreso + "%";
  $("#porcentaje").textContent = d.progreso + "%";
  $("#faseActual").textContent =
    d.estado === "completado" ? "Completado"
    : d.estado === "error" ? "Detenido por un error"
    : d.fase_actual ? `Fase ${d.fase_actual} de 6` : "Preparando";

  if (d.eventos.length) {
    const ult = d.eventos[d.eventos.length - 1];
    if (ult.proveedor) $("#proveedorIA").textContent = "IA: " + ult.proveedor;
  }

  if (d.estado === "completado" || d.estado === "error") {
    clearInterval(temporizador);
    $("#btnEjecutar").disabled = false;
    $("#btnFases").disabled = false;
    if (d.resultado) pintarAuditoria(d.resultado);
    cargarMotores();
  }
}

function pintarEvento(ev) {
  const consola = $("#consola");
  const p = document.createElement("p");
  p.className = "linea " + (ev.nivel || "info");
  p.innerHTML = `<span class="hora">${esc(ev.t)}</span>${esc(ev.mensaje)}`;
  consola.appendChild(p);
  consola.scrollTop = consola.scrollHeight;
}

/* ================= visor de auditoria ================= */
function pintarAuditoria(res) {
  pintarDeteccion(res);
  pintarSQL(res);
  pintarEsquema(res);
  pintarPoblado(res);
  pintarNoSQL(res);
}

function pintarDeteccion(res) {
  const d = res.deteccion;
  if (!d) return;
  const gana = d.dialecto === "mysql" ? "MySQL" : "PostgreSQL";
  const filas = [];
  d.patrones_mysql.forEach((p) =>
    filas.push(["MySQL", p.patron, { texto: p.peso, clase: "num" }, { texto: p.apariciones, clase: "num" }]));
  d.patrones_postgres.forEach((p) =>
    filas.push(["PostgreSQL", p.patron, { texto: p.peso, clase: "num" }, { texto: p.apariciones, clase: "num" }]));

  $("#vista-deteccion").innerHTML = `
    <div class="bloque">
      <h3>Dialecto detectado: ${esc(gana)}
        <span class="marcador ganador">${esc(d.puntos_mysql)} MySQL · ${esc(d.puntos_postgres)} PostgreSQL</span></h3>
      <div class="justificacion">
        <b>Desempate por parseo:</b> ${esc(d.desempate)}<br>
        <b>Parsea en MySQL:</b> ${d.valido_mysql ? "sí" : "no"} ·
        <b>Parsea en PostgreSQL:</b> ${d.valido_postgres ? "sí" : "no"}
        ${d.forzado_por_usuario ? "<br><b>Nota:</b> el dialecto fue forzado manualmente." : ""}
      </div>
    </div>
    <div class="bloque">
      <h3>Patrones ponderados encontrados</h3>
      <p class="aviso">Se evalúan sobre el script <b>desnudo</b>: sin comentarios y con las cadenas vaciadas,
         para que una palabra clave dentro de un comentario no sume puntos falsos.</p>
      ${filas.length ? tabla(["Motor", "Patrón", { texto: "Peso", num: true }, { texto: "Apariciones", num: true }], filas)
                     : '<p class="vacio">No se encontró ningún patrón característico.</p>'}
    </div>`;
}

function pintarSQL(res) {
  $("#sqlAntes").textContent = res.sql_original || "";
  $("#sqlDespues").textContent = res.sql_corregido || "";
  if (res.sql_corregido) {
    const b = $("#btnDescargar");
    b.href = `/api/descargar/${corridaActual}/`;
    b.style.display = "inline-block";
  }
}

function pintarEsquema(res) {
  const e = res.esquema;
  if (!e) return;
  const filas = Object.entries(e.tablas).map(([tabla, cols]) => {
    const pk = (e.pk[tabla] || []).join(", ") || "—";
    const fks = e.relaciones.filter((r) => r.tabla_hija === tabla)
      .map((r) => `${r.columna_fk} → ${r.tabla_padre}.${r.columna_pk}`).join("<br>") || "—";
    return [tabla, { texto: cols.length, clase: "num" }, pk, { html: fks }];
  });

  // Ojo: la variable del bucle NO puede llamarse "tabla" porque taparia a la
  // funcion tabla() que se usa justo debajo.
  const cols = Object.entries(e.tablas).map(([nombreTabla, lista]) => `
    <div class="bloque">
      <h3>${esc(nombreTabla)}</h3>
      ${tabla(["Columna", "Tipo", "Nulos", "Autogenerada"],
        lista.map((c) => [c.columna, c.tipo, c.nullable,
          { html: c.autogenerada ? '<span class="si">sí</span>' : "no" }]))}
    </div>`).join("");

  $("#vista-esquema").innerHTML = `
    <div class="bloque">
      <h3>Tablas, llaves primarias y foráneas verificadas en el motor real</h3>
      <p class="aviso">Leído de <code>information_schema</code>, no deducido del texto del script.</p>
      ${tabla(["Tabla", { texto: "Columnas", num: true }, "Llave primaria (PK)", "Llaves foráneas (FK)"], filas)}
    </div>
    <div class="bloque">
      <h3>Orden topológico de inserción</h3>
      <div class="justificacion">${esc((e.orden_insercion || []).join("  →  "))}</div>
    </div>
    ${cols}`;
}

function pintarPoblado(res) {
  const p = res.poblado;
  if (!p) return;
  const filas = p.tablas.map((t) => [
    t.tabla,
    { texto: t.objetivo, clase: "num" },
    { texto: t.final, clase: "num" },
    { html: t.exacto ? '<span class="si">EXACTO</span>' : '<span class="no">no coincide</span>' },
    { texto: t.intentos, clase: "num" },
  ]);
  $("#vista-poblado").innerHTML = `
    <div class="bloque">
      <h3>Cumplimiento exacto de la cantidad solicitada
        <span class="marcador ${p.conteo_exacto ? "ganador" : ""}">
          ${esc(p.tablas_exactas)}/${esc(p.tablas_totales)} tablas exactas</span></h3>
      <p class="aviso">Cada cifra de la columna <b>Insertados</b> sale de un
         <code>SELECT COUNT(*)</code> contra el motor, no de lo que dijo el agente.</p>
      ${tabla(["Tabla", { texto: "Solicitados", num: true }, { texto: "Insertados", num: true },
               "Resultado", { texto: "Intentos", num: true }], filas)}
      <div class="justificacion">
        <b>Orden topológico aplicado:</b> ${esc((p.orden_insercion || []).join("  →  "))}<br>
        Las tablas padre se pueblan antes que las hijas, y a cada hija se le entregan
        los valores de llave que sus padres ya tienen en la base. El modelo elige entre
        identificadores reales, no los inventa.
      </div>
    </div>`;
}

function bloqueNoSQL(titulo, datos, cuerpoHtml) {
  if (!datos) return "";
  return `
    <div class="bloque">
      <h3>${esc(titulo)}</h3>
      ${datos.justificacion ? `<div class="justificacion">${esc(datos.justificacion)}</div>` : ""}
      ${cuerpoHtml}
    </div>`;
}

function pintarNoSQL(res) {
  let html = "";

  if (res.mongodb) {
    const m = res.mongodb;
    const dec = (m.decisiones || []).map((d) =>
      [d.entidad, d.estrategia, d.dentro_de || "—", d.motivo || ""]);
    html += bloqueNoSQL(`MongoDB · base ${m.base} · ${m.total_documentos} documentos`, m, `
      ${tabla(["Colección", { texto: "Documentos", num: true }],
        m.colecciones.map((c) => [c.coleccion, { texto: c.documentos, clase: "num" }]))}
      <h3>Qué embebió y qué referenció</h3>
      ${dec.length ? tabla(["Entidad", "Estrategia", "Dentro de", "Motivo"], dec)
                   : '<p class="vacio">El agente no detalló decisiones.</p>'}`);
  }

  if (res.cassandra) {
    const c = res.cassandra;
    const dis = (c.diseno || []).map((t) => [
      t.nombre,
      (t.partition_key || []).join(", "),
      (t.clustering_key || []).join(", ") || "—",
      t.consulta_que_responde || "",
    ]);
    html += bloqueNoSQL(`Cassandra · keyspace ${c.keyspace} · ${c.total_filas} filas`, c, `
      ${tabla(["Tabla CQL", { texto: "Filas", num: true }],
        c.tablas.map((t) => [t.tabla, { texto: t.filas, clase: "num" }]))}
      <h3>Claves de partición y agrupamiento</h3>
      ${dis.length ? tabla(["Tabla", "Partition key", "Clustering key", "Consulta que responde"], dis)
                   : '<p class="vacio">El agente no detalló el diseño.</p>'}
      ${c.sentencias_rechazadas ? `<p class="aviso">${esc(c.sentencias_rechazadas)} sentencias fueron rechazadas por el motor.</p>` : ""}`);
  }

  if (res.neo4j) {
    const n = res.neo4j;
    html += bloqueNoSQL(`Neo4j · ${n.total_nodos} nodos y ${n.total_relaciones} relaciones`, n, `
      ${tabla(["Etiqueta de nodo", "Desde la tabla", { texto: "Nodos", num: true }],
        (n.nodos || []).map((x) => [":" + x.etiqueta, x.tabla, { texto: x.nodos, clase: "num" }]))}
      <h3>Relaciones dirigidas creadas</h3>
      ${tabla(["Relación", { texto: "Cantidad", num: true }, "Origen"],
        (n.relaciones || []).map((r) =>
          [`(${r.desde})-[:${r.tipo}]->(${r.hacia})`, { texto: r.relaciones, clase: "num" }, r.origen]))}
      ${n.tablas_puente && n.tablas_puente.length
        ? `<p class="aviso">Tablas puente N:M convertidas en relación: <b>${esc(n.tablas_puente.join(", "))}</b></p>` : ""}
      <p class="aviso">Inspección visual del grafo: <a href="${esc(n.navegador)}" target="_blank" rel="noopener">${esc(n.navegador)}</a></p>`);
  }

  $("#vista-nosql").innerHTML = html || '<p class="vacio">Las fases NoSQL no se ejecutaron.</p>';
}

/* ================= pestañas ================= */
document.querySelectorAll(".pestana").forEach((b) => {
  b.addEventListener("click", () => {
    document.querySelectorAll(".pestana").forEach((x) => x.classList.remove("activa"));
    document.querySelectorAll(".vista").forEach((x) => x.classList.remove("activa"));
    b.classList.add("activa");
    $("#vista-" + b.dataset.vista).classList.add("activa");
  });
});

/* ================= arranque ================= */
cargarMotores();
cargarEjemplos();
setInterval(cargarMotores, 30000);
