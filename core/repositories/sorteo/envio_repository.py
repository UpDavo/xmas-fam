from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from core.models import Envio

# Un envio que quedo a medias (se cayo el servidor) vuelve a la cola.
MINUTOS_ABANDONADO = 2


def _por_salir() -> Q:
    limite = timezone.now() - timedelta(minutes=MINUTOS_ABANDONADO)
    return Q(estado=Envio.Estado.PENDIENTE) | Q(
        estado=Envio.Estado.ENVIANDO, tomado_en__lt=limite)


class EnvioRepository:

    @staticmethod
    def crear_varios(envios: list[dict]) -> list[Envio]:
        return Envio.objects.bulk_create(Envio(**e) for e in envios)

    @staticmethod
    @transaction.atomic
    def tomar(
        evento_id: int, tipo: str, con_whatsapp: bool,
        participante_id: int | None = None
    ) -> Envio | None:
        """Reserva el siguiente envio para que nadie mas lo mande."""
        envios = Envio.objects.select_for_update(
            skip_locked=True, of=("self",)
        ).select_related("participante__evento").filter(
            _por_salir(), participante__evento_id=evento_id, tipo=tipo)
        if not con_whatsapp:
            envios = envios.exclude(canal=Envio.Canal.WHATSAPP)
        if participante_id:
            envios = envios.filter(participante_id=participante_id)
        envio = envios.order_by("id").first()
        if envio:
            envio.estado = Envio.Estado.ENVIANDO
            envio.tomado_en = timezone.now()
            envio.save(update_fields=["estado", "tomado_en"])
        return envio

    @staticmethod
    def guardar_resultado(envio: Envio, estado: str, error: str = "") -> None:
        envio.estado = estado
        envio.error = error[:200]
        envio.save(update_fields=["estado", "error"])

    @staticmethod
    def ultimo_whatsapp() -> datetime | None:
        return (
            Envio.objects.filter(
                canal=Envio.Canal.WHATSAPP, tomado_en__isnull=False)
            .order_by("-tomado_en").values_list("tomado_en", flat=True).first()
        )

    @staticmethod
    def enlace_reciente(participante_id: int, desde: datetime) -> bool:
        return Envio.objects.filter(
            participante_id=participante_id, tipo=Envio.Tipo.ENLACE,
            creado_en__gte=desde).exists()

    @staticmethod
    def resumen(
        evento_id: int, tipo: str, participante_id: int | None = None
    ) -> dict:
        envios = Envio.objects.filter(
            participante__evento_id=evento_id, tipo=tipo)
        if participante_id:
            envios = envios.filter(participante_id=participante_id)
        return envios.aggregate(
            total=Count("id"),
            enviados=Count("id", filter=Q(estado=Envio.Estado.ENVIADO)),
            errores=Count("id", filter=Q(estado=Envio.Estado.ERROR)),
            pendientes=Count("id", filter=Q(
                estado__in=[Envio.Estado.PENDIENTE, Envio.Estado.ENVIANDO])),
        )

    @staticmethod
    def listar(evento_id: int) -> list[Envio]:
        return list(Envio.objects.filter(participante__evento_id=evento_id))

    @staticmethod
    def reintentar_errores(evento_id: int, tipo: str) -> int:
        return Envio.objects.filter(
            participante__evento_id=evento_id, tipo=tipo,
            estado=Envio.Estado.ERROR
        ).update(estado=Envio.Estado.PENDIENTE, error="")

    @staticmethod
    def descartar_no_enviados(participante_id: int) -> None:
        Envio.objects.filter(
            participante_id=participante_id,
            estado__in=[Envio.Estado.PENDIENTE, Envio.Estado.ERROR]).delete()
