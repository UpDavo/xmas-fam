from core.models import Evento


class EventoRepository:

    @staticmethod
    def existe_codigo(codigo: str) -> bool:
        return Evento.objects.filter(codigo=codigo).exists()

    @staticmethod
    def crear(datos: dict) -> Evento:
        return Evento.objects.create(**datos)

    @staticmethod
    def por_codigo(codigo: str) -> Evento | None:
        return Evento.objects.filter(codigo=codigo).first()

    @staticmethod
    def por_token(token: str) -> Evento | None:
        return Evento.objects.filter(token_organizador=token).first()

    @staticmethod
    def bloquear(evento_id: int) -> None:
        """Hasta que acabe la transaccion nadie mas cambia la lista."""
        Evento.objects.select_for_update().get(id=evento_id)

    @staticmethod
    def eliminar(evento: Evento) -> None:
        """Se lleva participantes, mensajes, deseos, donaciones y envios."""
        evento.delete()
