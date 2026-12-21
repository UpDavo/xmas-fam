from core.models import Mensaje


class MensajeRepository:

    @staticmethod
    def crear(remitente_id: int, destinatario_id: int, texto: str) -> Mensaje:
        return Mensaje.objects.create(
            remitente_id=remitente_id, destinatario_id=destinatario_id,
            texto=texto)

    @staticmethod
    def recibidos(participante_id: int) -> list[Mensaje]:
        return list(Mensaje.objects.filter(destinatario_id=participante_id))

    @staticmethod
    def enviados(participante_id: int) -> list[Mensaje]:
        return list(Mensaje.objects.filter(remitente_id=participante_id))
