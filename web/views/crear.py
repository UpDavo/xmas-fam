import json

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from core.services.sorteo.clave_service import ClaveService
from core.services.sorteo.evento_service import EventoService


PERMISO = "puede_crear"


def _tipo(datos) -> str:
    return "donaciones" if datos.get("tipo") == "donaciones" else "amigo"


@require_POST
def clave(request):
    huella = ClaveService.comprobar(request.POST.get("clave", ""))
    if huella:
        request.session[PERMISO] = huella
    else:
        messages.error(request, "Esa clave no es correcta.")
    return redirect(f"{reverse('crear')}?tipo={_tipo(request.POST)}")


@require_http_methods(["GET", "POST"])
def crear(request):
    permitido = ClaveService.permite(request.session.get(PERMISO, ""))
    if request.method == "GET":
        tipo = _tipo(request.GET)
        if not permitido:
            return render(request, "web/clave.html", {"tipo": tipo})
        return render(request, "web/crear.html", {
            "tipo": tipo,
            "hoy": timezone.localdate().isoformat(),
        })
    if not permitido:
        return JsonResponse(
            {"error": "Falta la clave para crear eventos"}, status=403)
    try:
        evento = EventoService.crear(json.loads(request.body))
    except json.JSONDecodeError:
        return JsonResponse({"error": "Solicitud no válida"}, status=400)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    EventoService.avisar_creacion(evento)
    return JsonResponse(
        {"url": reverse("organizador", args=[evento.token_organizador])},
        status=201)
