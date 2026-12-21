import unicodedata
from datetime import date

from django.core import signing
from django.utils import timezone

from core.models import Participante
from core.repositories.sorteo.participante_repository import (
    ParticipanteRepository,
)
from core.services.sorteo.errores import NoEncontrado

firmador = signing.Signer(salt="whatsapp-comprobado")


def clave_nombre(nombre: str) -> str:
    plano = unicodedata.normalize("NFKD", nombre.casefold())
    return " ".join(
        "".join(c for c in plano if not unicodedata.combining(c)).split())


class MisEventosService:
    """
    Eventos de quien usa este dispositivo.

    El numero solo cuenta si se llego desde el enlace que salio por WhatsApp:
    escribir un numero, o tener un enlace por otra via, no prueba que sea suyo.
    """

    @staticmethod
    def abrir_enlace_corto(clave: str) -> tuple[str, list[str] | None]:
        """Token de la pagina personal y [numero, nombre] comprobado."""
        yo = ParticipanteRepository.por_clave(clave)
        if not yo:
            raise NoEncontrado()
        telefono = (
            [yo.whatsapp, clave_nombre(yo.nombre)] if yo.whatsapp else None)
        return yo.token, telefono

    @staticmethod
    def firma(participante: Participante) -> str:
        """Forma anterior (?wa=): hay mensajes enviados que la llevan."""
        return firmador.signature(
            f"{participante.id}:{participante.whatsapp}")

    @staticmethod
    def telefono_comprobado(token: str, firma: str) -> list[str] | None:
        """[numero, nombre] si la firma es la del mensaje enviado."""
        yo = ParticipanteRepository.por_token(token)
        if not yo or not yo.whatsapp:
            return None
        try:
            firmador.unsign(f"{yo.id}:{yo.whatsapp}:{firma}")
        except signing.BadSignature:
            return None
        return [yo.whatsapp, clave_nombre(yo.nombre)]

    @staticmethod
    def listar(
        participantes: list[int], organiza: list[int],
        telefonos: list[list[str]], excepto_evento: int | None = None,
    ) -> dict:
        """Eventos agrupados por dia: los que vienen y los que ya pasaron."""
        propios, paneles = set(participantes), set(organiza)
        numeros = {(numero, nombre) for numero, nombre in telefonos}
        hoy = timezone.localdate()
        dias: dict[date, dict] = {}
        total = 0
        for p in ParticipanteRepository.de_dispositivo(
                propios, paneles, {numero for numero, _ in numeros}):
            organizo = p.es_organizador and p.evento_id in paneles
            # Una familia comparte telefono: no se mezclan sus secretos.
            if p.evento_id == excepto_evento or not (
                    p.id in propios or organizo
                    or (p.whatsapp, clave_nombre(p.nombre)) in numeros):
                continue
            fecha = p.evento.fecha
            dia = dias.setdefault(fecha, {
                "fecha": fecha, "faltan": (fecha - hoy).days, "tarjetas": []})
            dia["tarjetas"].append(
                {"yo": p, "evento": p.evento, "organizo": organizo})
            total += 1
        orden = sorted(dias)
        return {
            "total": total,
            "proximos": [dias[f] for f in orden if f >= hoy],
            "pasados": [dias[f] for f in reversed(orden) if f < hoy],
        }
