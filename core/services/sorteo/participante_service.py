from django.core.exceptions import ValidationError
from django.core.validators import URLValidator

from core.models import Participante
from core.repositories.sorteo.deseo_repository import DeseoRepository
from core.repositories.sorteo.mensaje_repository import MensajeRepository
from core.repositories.sorteo.participante_repository import (
    ParticipanteRepository,
)
from core.services.sorteo.donacion_service import DonacionService
from core.services.sorteo.errores import NoEncontrado
from core.services.sorteo.evento_service import EventoService

MAXIMO_DESEOS = 3
validar_url = URLValidator(schemes=["http", "https"])


class ParticipanteService:

    @staticmethod
    def _por_token(token: str) -> Participante:
        participante = ParticipanteRepository.por_token(token)
        if not participante:
            raise NoEncontrado()
        return participante

    @staticmethod
    def pagina(token: str) -> dict:
        yo = ParticipanteService._por_token(token)
        nombres = [
            p.nombre for p in ParticipanteRepository.listar(yo.evento_id)]
        contexto = {
            "yo": yo, "evento": yo.evento,
            "escena": {"adornos": nombres, "regalos": []},
        }
        if yo.evento.es_amigo_secreto:
            mis_deseos = {d.posicion: d for d in DeseoRepository.listar(yo.id)}
            contexto.update({
                "amigo": yo.amigo,
                "deseos_amigo": (
                    DeseoRepository.listar(yo.amigo_id) if yo.amigo_id
                    else []),
                "mis_deseos": [
                    {"posicion": i, "deseo": mis_deseos.get(i)}
                    for i in range(1, MAXIMO_DESEOS + 1)],
                "enviados": MensajeRepository.enviados(yo.id),
                "recibidos": MensajeRepository.recibidos(yo.id),
            })
            # Antes de abrir su sorpresa, esa caja esta sola frente al arbol.
            if yo.visto_en:
                # El que puso esta persona va primero: queda al frente.
                contexto["escena"]["regalos"] = sorted(
                    EventoService.regalos(yo.evento),
                    key=lambda r: r["id"] != yo.amigo_id)
        else:
            contexto.update(DonacionService.resumen(yo.evento))
            contexto["me_toca"] = [
                d for d in contexto["donaciones"]
                if d.asignada and d.participante_id == yo.id]
            contexto["escena"]["regalos"] = contexto["regalos"]
        return contexto

    @staticmethod
    def marcar_visto(token: str) -> None:
        yo = ParticipanteRepository.por_token(token)
        # Antes del sorteo no hay nada que abrir.
        if yo and (yo.amigo_id or not yo.evento.es_amigo_secreto):
            ParticipanteRepository.marcar_visto(token)

    @staticmethod
    def marcar_regalo(token: str, listo: bool) -> str:
        yo = ParticipanteService._por_token(token)
        if not yo.amigo_id:
            raise ValueError("Este evento no tiene amigo secreto")
        ParticipanteRepository.marcar_regalo(yo, listo)
        return yo.amigo.nombre

    @staticmethod
    def escribir_mensaje(token: str, texto: str) -> None:
        yo = ParticipanteService._por_token(token)
        if not yo.amigo_id:
            raise ValueError("Este evento no tiene amigo secreto")
        texto = texto.strip()
        if not texto:
            raise ValueError("Escribe un mensaje")
        if len(texto) > 1000:
            raise ValueError("El mensaje admite hasta 1000 caracteres")
        MensajeRepository.crear(yo.id, yo.amigo_id, texto)

    @staticmethod
    def guardar_deseos(token: str, textos: list[str], enlaces: list[str]) -> None:
        yo = ParticipanteService._por_token(token)
        if not yo.evento.es_amigo_secreto:
            raise ValueError("Este evento no tiene lista de regalos")
        deseos = []
        for texto, enlace in list(zip(textos, enlaces))[:MAXIMO_DESEOS]:
            texto, enlace = texto.strip(), enlace.strip()
            if not texto and not enlace:
                continue
            if not texto:
                raise ValueError("Escribe el nombre del regalo del enlace")
            if len(texto) > 120:
                raise ValueError("Cada regalo admite hasta 120 caracteres")
            if enlace:
                if "://" not in enlace:
                    enlace = f"https://{enlace}"
                try:
                    validar_url(enlace)
                except ValidationError:
                    raise ValueError(f"El enlace de {texto} no es válido")
                if len(enlace) > 500:
                    raise ValueError(f"El enlace de {texto} es muy largo")
            deseos.append({
                "posicion": len(deseos) + 1, "texto": texto, "enlace": enlace})
        DeseoRepository.reemplazar(yo.id, deseos)

    @staticmethod
    def agregar_donacion(token: str, producto: str, cantidad: str) -> None:
        yo = ParticipanteService._por_token(token)
        if yo.evento.es_amigo_secreto:
            raise ValueError("Este evento no recibe donaciones")
        DonacionService.agregar(yo, producto, cantidad)

    @staticmethod
    def quitar_donacion(token: str, donacion_id: int) -> None:
        yo = ParticipanteService._por_token(token)
        DonacionService.quitar(yo.id, donacion_id)
