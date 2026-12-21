from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET

from core.services.sorteo.evento_service import EventoService
from web import recuerdo


@require_GET
def inicio(request):
    return render(
        request, "web/inicio.html", {"mis": recuerdo.mis_eventos(request)})


@require_GET
def salud(request):
    return HttpResponse("ok", content_type="text/plain")


@require_GET
def entrar(request):
    codigo = request.GET.get("codigo", "").strip().upper()
    if codigo and EventoService.existe(codigo):
        return redirect("evento", codigo=codigo)
    if codigo:
        messages.error(
            request, f"No hay ningún evento con el código {codigo}. "
            "Revísalo con quien organiza.")
    return render(request, "web/entrar.html", {"codigo": codigo})
