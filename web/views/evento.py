from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from core.services.sorteo.evento_service import EventoService
from web import recuerdo
from web.views.comunes import o_404


@require_GET
@o_404
def detalle(request, codigo):
    contexto = EventoService.pagina_publica(codigo)
    contexto["volver"] = recuerdo.volver(request, contexto["evento"])
    return render(request, "web/evento.html", contexto)


@require_GET
@o_404
def arbol(request, codigo):
    contexto = EventoService.vista_arbol(codigo)
    contexto["volver"] = recuerdo.volver(request, contexto["evento"])
    return render(request, "web/arbol.html", contexto)


@require_GET
@o_404
def regalos(request, codigo):
    return JsonResponse(EventoService.regalos_publicos(codigo))


@require_POST
@o_404
def registrar(request, codigo):
    try:
        participante = EventoService.registrar_donante(
            codigo, request.POST.dict())
    except ValueError as e:
        messages.error(request, str(e))
        return redirect("evento", codigo=codigo)
    if participante is None:
        messages.success(
            request, "Ya estabas en la lista. Te enviamos tu enlace.")
        return redirect("evento", codigo=codigo)
    return redirect("participante", token=participante.token)
