from django.shortcuts import render


class PaginaMetodoNoPermitido:
    """Django responde 405 en blanco; muestra una pagina a quien navega."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        if respuesta.status_code == 405 and request.method == "GET":
            pagina = render(request, "405.html", status=405)
            pagina["Allow"] = respuesta.get("Allow", "")
            return pagina
        return respuesta
