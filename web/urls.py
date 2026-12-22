from django.conf import settings
from django.urls import path

from web.views import (
    crear, errores, evento, inicio, mis_eventos, organizador, participante,
)

urlpatterns = [
    path("", inicio.inicio, name="inicio"),
    path("salud/", inicio.salud, name="salud"),
    path("entrar/", inicio.entrar, name="entrar"),
    path("crear/", crear.crear, name="crear"),
    path("crear/clave/", crear.clave, name="clave_crear"),
    path("mis-eventos/", mis_eventos.lista, name="mis_eventos"),
    path("mis-eventos/olvidar/", mis_eventos.olvidar, name="olvidar_eventos"),

    path("e/<str:codigo>/", evento.detalle, name="evento"),
    path("e/<str:codigo>/arbol/", evento.arbol, name="arbol"),
    path("e/<str:codigo>/arbol/regalos/", evento.regalos, name="regalos"),
    path("e/<str:codigo>/registro/", evento.registrar, name="registrar"),

    path("i/<str:clave>", participante.enlace_corto, name="enlace_corto"),
    path("p/<str:token>/", participante.detalle, name="participante"),
    path("p/<str:token>/visto/", participante.visto, name="visto"),
    path("p/<str:token>/regalo/", participante.regalo, name="regalo"),
    path("p/<str:token>/mensaje/", participante.mensaje, name="mensaje"),
    path("p/<str:token>/deseos/", participante.deseos, name="deseos"),
    path("p/<str:token>/donar/", participante.donar, name="donar"),
    path("p/<str:token>/donar/<int:donacion_id>/quitar/",
         participante.quitar_donacion, name="quitar_donacion"),

    path("o/<str:token>/", organizador.panel, name="organizador"),
    path("o/<str:token>/participantes.csv", organizador.exportar,
         name="exportar"),
    path("o/<str:token>/agregar/", organizador.agregar, name="agregar"),
    path("o/<str:token>/quitar/<int:participante_id>/",
         organizador.quitar, name="quitar_persona"),
    path("o/<str:token>/exclusiones/<int:participante_id>/",
         organizador.exclusiones, name="exclusiones"),
    path("o/<str:token>/sortear/", organizador.sortear, name="sortear"),
    path("o/<str:token>/emparejar/", organizador.emparejar, name="emparejar"),
    path("o/<str:token>/parejas/", organizador.parejas, name="parejas"),
    path("o/<str:token>/borrar/", organizador.borrar, name="borrar"),
    path("o/<str:token>/enviar/", organizador.enviar, name="enviar"),
    path("o/<str:token>/reintentar/", organizador.reintentar,
         name="reintentar"),
    path("o/<str:token>/aviso/", organizador.aviso, name="aviso"),
    path("o/<str:token>/contacto/<int:participante_id>/",
         organizador.contacto, name="contacto"),
    path("o/<str:token>/recibida/<int:donacion_id>/",
         organizador.recibida, name="recibida"),
]

if settings.DEBUG:
    urlpatterns.append(path("errores/<str:codigo>/", errores.vista_previa))
