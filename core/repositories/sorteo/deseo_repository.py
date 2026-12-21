from django.db import transaction

from core.models import Deseo


class DeseoRepository:

    @staticmethod
    def listar(participante_id: int) -> list[Deseo]:
        return list(Deseo.objects.filter(participante_id=participante_id))

    @staticmethod
    @transaction.atomic
    def reemplazar(participante_id: int, deseos: list[dict]) -> None:
        Deseo.objects.filter(participante_id=participante_id).delete()
        Deseo.objects.bulk_create(
            Deseo(participante_id=participante_id, **d) for d in deseos)
