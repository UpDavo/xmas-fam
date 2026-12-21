from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from core.services.sorteo.mis_eventos_service import MisEventosService
from core.services.sorteo.participante_service import ParticipanteService
from web import recuerdo
from web.views.comunes import o_404


@require_GET
@o_404
def enlace_corto(request, clave):
    token, telefono = MisEventosService.abrir_enlace_corto(clave)
    if telefono:
        recuerdo.recordar_telefono(request, telefono)
    return redirect("participante", token=token)


@require_GET
@o_404
def detalle(request, token):
    contexto = ParticipanteService.pagina(token)
    recuerdo.recordar_participante(request, contexto["yo"])
    if "wa" in request.GET:
        telefono = MisEventosService.telefono_comprobado(
            token, request.GET["wa"])
        if telefono:
            recuerdo.recordar_telefono(request, telefono)
        # Deja la direccion sin la firma, por si la copian.
        return redirect("participante", token=token)
    contexto["otros"] = recuerdo.mis_eventos(
        request, excepto_evento=contexto["evento"].id)
    plantilla = (
        "web/donar.html" if not contexto["evento"].es_amigo_secreto
        else "web/amigo.html" if contexto["amigo"] else "web/espera.html")
    return render(request, plantilla, contexto)


@require_POST
def visto(request, token):
    ParticipanteService.marcar_visto(token)
    return HttpResponse(status=204)


@require_POST
@o_404
def regalo(request, token):
    listo = request.POST.get("listo") == "1"
    try:
        nombre = ParticipanteService.marcar_regalo(token, listo)
        messages.success(
            request, f"El regalo para {nombre} ya está bajo el árbol."
            if listo else "Quitamos el regalo del árbol.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("participante", token=token)


@require_POST
@o_404
def mensaje(request, token):
    try:
        ParticipanteService.escribir_mensaje(
            token, request.POST.get("texto", ""))
        messages.success(request, "Mensaje enviado. No sabrá que fuiste tú.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("participante", token=token)


@require_POST
@o_404
def deseos(request, token):
    try:
        ParticipanteService.guardar_deseos(
            token, request.POST.getlist("texto"),
            request.POST.getlist("enlace"))
        messages.success(request, "Lista guardada.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("participante", token=token)


@require_POST
@o_404
def donar(request, token):
    try:
        ParticipanteService.agregar_donacion(
            token, request.POST.get("producto", ""),
            request.POST.get("cantidad", ""))
        messages.success(request, "Tu donación ya está bajo el árbol.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("participante", token=token)


@require_POST
@o_404
def quitar_donacion(request, token, donacion_id):
    try:
        ParticipanteService.quitar_donacion(token, donacion_id)
        messages.success(request, "Donación quitada.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("participante", token=token)
