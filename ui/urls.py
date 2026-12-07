from django.urls import path

from ui import views

urlpatterns = [
    path("", views.index, name="index"),
    path("api/motores/", views.api_motores, name="api_motores"),
    path("api/ejemplos/", views.api_ejemplos, name="api_ejemplos"),
    path("api/ejemplo/<str:nombre>/", views.api_ejemplo, name="api_ejemplo"),
    path("api/ejecutar/", views.api_ejecutar, name="api_ejecutar"),
    path("api/estado/<str:id_corrida>/", views.api_estado, name="api_estado"),
    path("api/descargar/<str:id_corrida>/", views.api_descargar, name="api_descargar"),
]
