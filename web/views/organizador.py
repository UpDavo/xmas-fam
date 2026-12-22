from django.contrib import messages
from django.http import HttpResponse, JsonResponse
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


@require_GET
@o_404
def exportar(request, token):
    codigo, contenido = EventoService.exportar_csv(token)
    # La marca inicial (BOM) hace que Excel respete las tildes.
    respuesta = HttpResponse(
        f"\ufeff{contenido}", content_type="text/csv; charset=utf-8")
    respuesta["Content-Disposition"] = (
        f'attachment; filename="participantes-{codigo}.csv"')
    respuesta["Cache-Control"] = "no-store"
    return respuesta


def _avisar_compartido(request, comparten: list[str]) -> None:
    if comparten:
        messages.warning(
            request, f"Ese número también es de {', '.join(comparten)}. "
            "Quien tenga el teléfono verá los enlaces de todos.")


@require_POST
@o_404
def agregar(request, token):
    try:
        nombre, comparten = EventoService.agregar_persona(
            token, request.POST.dict())
        messages.success(request, f"{nombre} ya está en la lista.")
        _avisar_compartido(request, comparten)
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("organizador", token=token)


@require_POST
@o_404
def quitar(request, token, participante_id):
    try:
        nombre = EventoService.quitar_persona(token, participante_id)
        messages.success(request, f"Quitaste a {nombre}.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("organizador", token=token)


@require_POST
@o_404
def exclusiones(request, token, participante_id):
    try:
        nombre = EventoService.guardar_exclusiones(
            token, participante_id, request.POST.getlist("excluido"))
        messages.success(request, f"Exclusiones de {nombre} guardadas.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("organizador", token=token)


@require_POST
@o_404
def sortear(request, token):
    try:
        cantidad = EventoService.sortear(token)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    return JsonResponse({"por_enviar": cantidad}, status=201)


@require_POST
@o_404
def emparejar(request, token):
    try:
        cantidad = EventoService.emparejar_reparto(token)
        messages.success(
            request, "El reparto ya estaba parejo." if not cantidad
            else "Un producto cambió de persona." if cantidad == 1
            else f"{cantidad} productos cambiaron de persona.")
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("organizador", token=token)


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
        messages.success(request, f"WhatsApp de {nombre} guardado.")
        _avisar_compartido(request, comparten)
    except ValueError as e:
        messages.error(request, str(e))
    return redirect("organizador", token=token)


@require_POST
@o_404
def recibida(request, token, donacion_id):
    EventoService.marcar_recibida(
        token, donacion_id, request.POST.get("recibida") == "1")
    return JsonResponse({"ok": True})
