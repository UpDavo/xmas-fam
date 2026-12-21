from functools import wraps

from django.http import Http404

from core.services.sorteo.errores import NoEncontrado


def o_404(vista):
    """Convierte NoEncontrado del servicio en una pagina 404."""

    @wraps(vista)
    def envuelta(*args, **kwargs):
        try:
            return vista(*args, **kwargs)
        except NoEncontrado:
            raise Http404

    return envuelta
