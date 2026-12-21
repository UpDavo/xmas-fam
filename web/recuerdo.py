"""Lo que este dispositivo ya abrio. Vive en la sesion, nunca en la URL."""
from django.urls import reverse

from core.services.sorteo.mis_eventos_service import MisEventosService

MAXIMO = 100
PARTICIPA, ORGANIZA, TELEFONOS = "participa", "organiza", "telefonos"
VOLVER = "volver"


def _guardar(request, clave: str, valor) -> None:
    lista = request.session.get(clave, [])
    if valor not in lista:
        request.session[clave] = [*lista, valor][-MAXIMO:]


def _guardar_volver(request, evento_id: int, ruta: str, token: str) -> None:
    """Ultima pagina propia de cada evento, para regresar desde el arbol."""
    paginas = request.session.get(VOLVER, {})
    clave, valor = str(evento_id), [ruta, token]
    if paginas.get(clave) != valor:
        paginas.pop(clave, None)
        request.session[VOLVER] = dict(
            [*paginas.items(), (clave, valor)][-MAXIMO:])


def recordar_participante(request, participante) -> None:
    _guardar(request, PARTICIPA, participante.id)
    _guardar_volver(
        request, participante.evento_id, "participante", participante.token)


def recordar_organizador(request, evento) -> None:
    _guardar(request, ORGANIZA, evento.id)
    _guardar_volver(
        request, evento.id, "organizador", evento.token_organizador)


def volver(request, evento) -> dict | None:
    """Direccion y texto del boton que regresa a la pagina propia."""
    pagina = request.session.get(VOLVER, {}).get(str(evento.id))
    if not pagina:
        return None
    ruta, token = pagina
    texto = (
        "Volver al panel" if ruta == "organizador"
        else "Volver a mi amigo secreto" if evento.es_amigo_secreto
        else "Volver a mis donaciones")
    return {"url": reverse(ruta, args=[token]), "texto": texto}


def recordar_telefono(request, telefono: list[str]) -> None:
    _guardar(request, TELEFONOS, telefono)


def olvidar(request) -> None:
    for clave in (PARTICIPA, ORGANIZA, TELEFONOS, VOLVER):
        request.session.pop(clave, None)


def hay_eventos(request) -> bool:
    return bool(
        request.session.get(PARTICIPA) or request.session.get(ORGANIZA))


def mis_eventos(request, excepto_evento: int | None = None) -> dict:
    return MisEventosService.listar(
        request.session.get(PARTICIPA, []), request.session.get(ORGANIZA, []),
        request.session.get(TELEFONOS, []), excepto_evento)


def contexto(request) -> dict:
    """Procesador de contexto para la cabecera."""
    return {"hay_eventos": hasattr(request, "session")
            and hay_eventos(request)}
