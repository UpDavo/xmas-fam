from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from web import recuerdo


@require_GET
def lista(request):
    return render(
        request, "web/mis_eventos.html", {"mis": recuerdo.mis_eventos(request)})


@require_POST
def olvidar(request):
    recuerdo.olvidar(request)
    messages.success(request, "Listo, este dispositivo ya no guarda eventos.")
    return redirect("mis_eventos")
