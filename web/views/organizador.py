from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from core.services.sorteo.evento_service import EventoService
from web import recuerdo
from web.views.comunes import o_404


@require_GET
@o_404
def panel(request, token):
    contexto = EventoService.panel(token)
    recuerdo.recordar_organizador(request, contexto["evento"])
    return render(request, "web/organizador.html", contexto)


@require_POST
@o_404
def parejas(request, token):
    respuesta = JsonResponse({"parejas": EventoService.parejas(token)})
    respuesta["Cache-Control"] = "no-store"
    return respuesta


@require_POST
@o_404
def borrar(request, token):
    try:
        nombre = EventoService.eliminar(token, request.POST.get("codigo", ""))
    except ValueError as e:
        messages.error(request, str(e))
        return redirect("organizador", token=token)
    messages.success(request, f"Borraste {nombre}.")
    return redirect("mis_eventos")


@require_POST
@o_404
def enviar(request, token):
    try:
        return JsonResponse(EventoService.procesar_envio(
            token, request.POST.get("tipo", "")))
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)


@require_POST
@o_404
def reintentar(request, token):
    try:
        cantidad = EventoService.reintentar(token, request.POST.get("tipo", ""))
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    return JsonResponse({"por_enviar": cantidad})


@require_POST
@o_404
def aviso(request, token):
    try:
        cantidad = EventoService.mensaje_a_todos(
            token, request.POST.get("texto", ""))
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    return JsonResponse({"por_enviar": cantidad}, status=201)


@require_POST
@o_404
def contacto(request, token, participante_id):
    try:
        nombre, comparten = EventoService.corregir_contacto(
            token, participante_id, request.POST.dict())
        messages.success(
            request, f"WhatsApp de {nombre} guardado. Ya puedes enviarle "
            "su invitación.")
        if comparten:
            messages.warning(
                request, f"Ese número también es de {', '.join(comparten)}. "
                "Quien tenga el teléfono verá los enlaces de todos.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("organizador", token=token)


@require_POST
@o_404
def recibida(request, token, donacion_id):
    EventoService.marcar_recibida(
        token, donacion_id, request.POST.get("recibida") == "1")
    return JsonResponse({"ok": True})
