from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

PLANTILLAS = {
    "400": "400.html", "403": "403.html", "csrf": "403_csrf.html",
    "404": "404.html", "405": "405.html", "500": "500.html",
}


@require_GET
def vista_previa(request, codigo):
    """Solo con DEBUG: Django tapa estas paginas con las suyas de depuracion."""
    if codigo not in PLANTILLAS:
        raise Http404
    estado = 403 if codigo == "csrf" else int(codigo)
    return render(request, PLANTILLAS[codigo], status=estado)
