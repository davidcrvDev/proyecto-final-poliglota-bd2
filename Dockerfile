# =============================================================================
# Imagen de la aplicacion Django del proyecto final.
#
# Se construye como sexto servicio del docker-compose para que levantar todo el
# sistema sea un solo comando y no haga falta tener Python instalado.
# =============================================================================
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DJANGO_SETTINGS_MODULE=config.settings

WORKDIR /app

# curl se usa en el healthcheck del propio contenedor.
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

# Las dependencias van en una capa aparte: cambiar el codigo no obliga a
# reinstalarlas en cada build.
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
 && pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

HEALTHCHECK --interval=20s --timeout=5s --start-period=20s --retries=5 \
  CMD curl -fsS http://localhost:8000/ > /dev/null || exit 1

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000", "--noreload"]
