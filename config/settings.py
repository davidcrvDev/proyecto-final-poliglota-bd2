#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Configuracion de Django para el proyecto final.

Nota de arquitectura: esta aplicacion NO usa la base de datos de Django ni su
ORM. Los cinco motores del proyecto se manejan desde la capa db/ con sus
drivers nativos, porque el objetivo academico es precisamente trabajar cada
paradigma con su propio lenguaje (SQL, documentos, CQL y Cypher).

Por eso DATABASES va vacio y se omiten las apps que dependerian de el
(sessions, auth, admin): no hay migraciones que correr ni fichero sqlite que
aparezca de la nada.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent

# La clave solo protege formularios locales. Si no se define en el .env se usa
# una de desarrollo: esta aplicacion es una herramienta de laboratorio que corre
# en localhost, no un servicio expuesto a internet.
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "clave-de-desarrollo-solo-para-localhost")

DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"

ALLOWED_HOSTS = [
    h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "*").split(",") if h.strip()
]
CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "DJANGO_CSRF_TRUSTED", "http://localhost:8000,http://127.0.0.1:8000"
    ).split(",")
    if o.strip()
]

INSTALLED_APPS = [
    "django.contrib.staticfiles",
    "ui",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES: dict = {}

LANGUAGE_CODE = "es-co"
TIME_ZONE = os.getenv("TZ", "America/Bogota")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Tamano maximo de un script .sql subido por el formulario.
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"consola": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["consola"], "level": "INFO"},
}
