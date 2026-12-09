# ENTREGA — Proyecto Final de Bases de Datos II

**Persistencia Políglota con Agentes de IA**
Juan David Carvajal Osorno · Docente: Manolo Pájaro Borrás
Politécnico Colombiano Jaime Isaza Cadavid

Esta carpeta reúne los entregables listos para revisar, sin tener que navegar el repositorio.
El código fuente, la infraestructura y las pruebas están en la raíz del proyecto.

---

## Qué hay aquí

| Archivo | Qué es | Duración / tamaño |
|---|---|---|
| **`demostracion_CON_VOZ.mp4`** | **El video demostrativo que pide la guía.** El flujo completo: se carga un script con errores, se elige el número de registros, se ejecuta y se verifica en los cuatro destinos | **4:30** |
| `presentacion_CON_VOZ.mp4` | Las cinco diapositivas narradas, para abrir la sustentación | 2:01 |
| `completo_CON_VOZ.mp4` | Los dos anteriores unidos: presentación y después demostración | 6:31 |
| **`informe_tecnico.pdf`** | **El informe de evidencias que pide la guía.** Datos consultados a los cinco motores y once capturas de pantalla | 11 páginas |
| `presentacion_sustentacion.pptx` | La presentación editable, por si se proyecta en vivo | 5 diapositivas |
| `Guia_sustentacion_en_vivo.docx` | Guion paso a paso para el día de la sustentación | 8 secciones |

> **Nota sobre la duración del video:** la guía pide entre 3 y 5 minutos. El entregable que
> cumple ese rango es **`demostracion_CON_VOZ.mp4` (4:30)**. El unido de 6:31 se incluye solo
> como material adicional.

---

## Dónde está lo demás

Todo lo exigido por la sección 4 de la guía vive en la raíz del repositorio:

| Artefacto | Ubicación |
|---|---|
| Código fuente modular | `ui/` · `agentes/` · `db/` |
| Infraestructura Docker | `docker-compose.yml` — los 5 motores + la aplicación |
| Gestión de entorno | `requirements.txt` · `.gitignore` · `.env.example` |
| Documentación de instalación | `README.md` |
| Batería de scripts de prueba | `ejemplos_sql/` — 4 scripts con PK/FK y errores intencionales |
| Informe técnico en Markdown | `docs/informe_tecnico.md` |
| Pruebas automatizadas | `pruebas/` — 49 pruebas |

---

## Cómo levantar el proyecto

```bash
copy .env.example .env     # y pegar una GEMINI_API_KEY
docker compose up -d
# abrir http://localhost:8000
```

No hace falta instalar Python ni ninguna librería: la aplicación es el sexto servicio del
`docker-compose`.
