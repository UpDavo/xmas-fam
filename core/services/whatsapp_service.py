import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class WhatsAppLimite(Exception):
    """WaSender pidio esperar antes de seguir."""


class WhatsAppService:
    """Cliente de WaSender, basado en el de hint-back."""

    @staticmethod
    def send_message(to: str, text: str) -> None:
        if not settings.ENVIOS_REALES:
            logger.info("[WhatsApp simulado] para %s\n%s", to, text)
            return
        if not settings.WASENDER_KEY:
            raise ValueError("Falta configurar WASENDER_KEY")

        try:
            respuesta = requests.post(
                f"{settings.WASENDER_URL}/send-message",
                json={"to": to, "text": text},
                headers={"Authorization": f"Bearer {settings.WASENDER_KEY}"},
                timeout=15,
            )
        except requests.RequestException as e:
            raise ValueError("No se pudo conectar con WhatsApp") from e

        if respuesta.status_code == 429:
            raise WhatsAppLimite()
        try:
            datos = respuesta.json()
        except ValueError:
            datos = {}
        if not respuesta.ok or datos.get("success") is False:
            logger.warning(
                "WaSender respondio %s", respuesta.status_code)
            raise ValueError(
                f"WhatsApp rechazó el mensaje (código {respuesta.status_code})")
