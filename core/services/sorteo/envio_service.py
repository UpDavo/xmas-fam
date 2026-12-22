import logging
import math
import random
import time
from datetime import datetime, timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.formats import date_format

from core.models import Envio, Evento, Participante
from core.repositories.sorteo.envio_repository import EnvioRepository
from core.repositories.sorteo.participante_repository import (
    ParticipanteRepository,
)
from core.services.sorteo.donacion_service import DonacionService
from core.services.whatsapp_service import WhatsAppLimite, WhatsAppService

logger = logging.getLogger(__name__)

MINUTOS_ENTRE_REENVIOS = 5
# Salen muchos seguidos: van despacio. Los demas los espera una persona.
MASIVOS = (Envio.Tipo.INVITACION, Envio.Tipo.AVISO)


class EnvioService:

    # ------------------------------------------------------------ encolar
    @staticmethod
    def encolar(
        participantes: list[Participante], tipo: str, texto: str = ""
    ) -> int:
        envios = []
        for p in participantes:
            for canal, contacto in (
                (Envio.Canal.CORREO, p.correo),
                (Envio.Canal.WHATSAPP, p.whatsapp),
            ):
                if contacto:
                    envios.append({
                        "participante": p, "tipo": tipo, "canal": canal,
                        "texto": texto})
        return len(EnvioRepository.crear_varios(envios))

    @staticmethod
    def reenviar_enlace(participante: Participante) -> bool:
        """Manda el enlace personal ya mismo. False si se pidio hace poco."""
        desde = timezone.now() - timedelta(minutes=MINUTOS_ENTRE_REENVIOS)
        if EnvioRepository.enlace_reciente(participante.id, desde):
            return False
        EnvioService.encolar([participante], Envio.Tipo.ENLACE)
        # Un correo y un WhatsApp como maximo: cabe en la misma peticion.
        for _ in range(3):
            resultado = EnvioService.procesar_siguiente(
                participante.evento_id, Envio.Tipo.ENLACE, participante.id)
            if resultado["estado"] == "listo":
                break
            if resultado["estado"] == "espera":
                time.sleep(resultado["segundos"])
        return True

    # ------------------------------------------------------------ procesar
    @staticmethod
    def procesar_siguiente(
        evento_id: int, tipo: str, participante_id: int | None = None
    ) -> dict:
        espera = EnvioService._segundos_para_whatsapp(tipo)
        envio = EnvioRepository.tomar(
            evento_id, tipo, con_whatsapp=espera == 0,
            participante_id=participante_id)

        if envio is None:
            progreso = EnvioRepository.resumen(
                evento_id, tipo, participante_id)
            if progreso["pendientes"]:
                return {
                    "estado": "espera", "segundos": espera or 3,
                    "minutos": EnvioService._minutos_restantes(
                        tipo, progreso["pendientes"]),
                    "progreso": progreso}
            return {"estado": "listo", "progreso": progreso}

        estado, error = Envio.Estado.ENVIADO, ""
        try:
            if envio.canal == Envio.Canal.CORREO:
                EnvioService._mandar_correo(envio)
            else:
                WhatsAppService.send_message(
                    envio.participante.whatsapp,
                    EnvioService.texto_plano(envio))
        except WhatsAppLimite:
            estado = Envio.Estado.PENDIENTE
        except ValueError as e:
            estado, error = Envio.Estado.ERROR, str(e)
        except Exception:
            logger.exception("Fallo el envio %s", envio.id)
            estado, error = Envio.Estado.ERROR, "El correo no se pudo entregar"
        EnvioRepository.guardar_resultado(envio, estado, error)

        return {
            "estado": estado,
            "participante": envio.participante_id,
            "error": error,
            "progreso": EnvioRepository.resumen(
                evento_id, tipo, participante_id),
        }

    @staticmethod
    def _segundos_para_whatsapp(tipo: str) -> int:
        if not settings.ENVIOS_REALES:
            return 0
        ultimo = EnvioRepository.ultimo_whatsapp()
        if not ultimo:
            return 0
        pasado = (timezone.now() - ultimo).total_seconds()
        return max(0, math.ceil(EnvioService._pausa(tipo, ultimo) - pasado))

    @staticmethod
    def _pausa(tipo: str, ultimo: datetime) -> float:
        """
        Segundos que deben pasar desde el ultimo mensaje.

        El azar sale de la hora de ese mensaje: preguntar otra vez, o desde
        otra pestaña, da la misma pausa y no la acorta.
        """
        if tipo not in MASIVOS:
            return settings.WHATSAPP_ESPERA_SEGUNDOS
        return random.Random(ultimo.timestamp()).uniform(
            *settings.WHATSAPP_ESPERA_MASIVA)

    @staticmethod
    def _minutos_restantes(tipo: str, pendientes: int) -> int:
        pausa = (
            sum(settings.WHATSAPP_ESPERA_MASIVA) / 2 if tipo in MASIVOS
            else settings.WHATSAPP_ESPERA_SEGUNDOS)
        return math.ceil(pendientes * pausa / 60)

    # ------------------------------------------------------------ contenido
    @staticmethod
    def _contexto(envio: Envio) -> dict:
        participante = envio.participante
        evento: Evento = participante.evento
        organizador = ParticipanteRepository.organizador(evento.id)
        enlace = f"{settings.BASE_URL}/p/{participante.token}/"
        if envio.canal == Envio.Canal.WHATSAPP:
            enlace = f"{settings.BASE_URL}/i/{participante.clave}"
        me_toca = (
            DonacionService.asignadas(participante)
            if evento.reparto_automatico else [])
        return {
            "envio": envio,
            "participante": participante,
            "evento": evento,
            "organizador": organizador.nombre if organizador else "",
            "fecha": date_format(evento.fecha, r"j \d\e F \d\e Y"),
            "enlace": enlace,
            "enlace_organizador": (
                f"{settings.BASE_URL}/o/{evento.token_organizador}/"
                if participante.es_organizador else ""),
            "me_toca": me_toca,
            "boton": (
                "Mira lo que te toca llevar" if me_toca
                else "Elige qué donar" if not evento.es_amigo_secreto
                else "Descubre a tu amigo secreto" if participante.amigo_id
                else "Mira el evento y deja tus ideas de regalo"),
        }

    @staticmethod
    def _asunto(envio: Envio) -> str:
        evento = envio.participante.evento
        if envio.tipo == Envio.Tipo.AVISO:
            return f"Mensaje de {evento.nombre}"
        if envio.tipo == Envio.Tipo.CREADO:
            return f"Creaste {evento.nombre}"
        if envio.tipo == Envio.Tipo.ENLACE:
            return f"Tu enlace para {evento.nombre}"
        if evento.es_amigo_secreto:
            return f"Ya tienes amigo secreto en {evento.nombre}"
        return f"Te invitaron a donar en {evento.nombre}"

    @staticmethod
    def texto_plano(envio: Envio) -> str:
        return render_to_string(
            "correo/creado.txt" if envio.tipo == Envio.Tipo.CREADO
            else "correo/mensaje.txt",
            EnvioService._contexto(envio)).strip()

    @staticmethod
    def _mandar_correo(envio: Envio) -> None:
        contexto = EnvioService._contexto(envio)
        correo = EmailMultiAlternatives(
            subject=EnvioService._asunto(envio),
            body=EnvioService.texto_plano(envio),
            to=[envio.participante.correo],
        )
        correo.attach_alternative(
            render_to_string("correo/mensaje.html", contexto), "text/html")
        correo.send()
