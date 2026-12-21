from django.db.models import Q
from django.utils import timezone

from core.models import Evento, Exclusion, Participante
from core.models.sorteo.participante import nueva_clave


class ParticipanteRepository:

    @staticmethod
    def crear(evento: Evento, datos: dict) -> Participante:
        return Participante.objects.create(evento=evento, **datos)

    @staticmethod
    def listar(evento_id: int) -> list[Participante]:
        return list(Participante.objects.filter(evento_id=evento_id))

    @staticmethod
    def contar(evento_id: int) -> int:
        return Participante.objects.filter(evento_id=evento_id).count()

    @staticmethod
    def por_token(token: str) -> Participante | None:
        return (
            Participante.objects.select_related("evento", "amigo")
            .filter(token=token).first()
        )

    @staticmethod
    def por_clave(clave: str) -> Participante | None:
        return Participante.objects.filter(clave=clave).first()

    @staticmethod
    def por_id(evento_id: int, participante_id: int) -> Participante | None:
        return Participante.objects.filter(
            evento_id=evento_id, id=participante_id).first()

    @staticmethod
    def por_whatsapp(evento_id: int, whatsapp: str) -> list[Participante]:
        return list(Participante.objects.filter(
            evento_id=evento_id, whatsapp=whatsapp))

    @staticmethod
    def de_dispositivo(
        ids: set[int], organiza: set[int], numeros: set[str]
    ) -> list[Participante]:
        """Candidatos a 'mis eventos'; el servicio decide cuales muestra."""
        return list(
            Participante.objects.select_related("evento").filter(
                Q(id__in=ids) | Q(whatsapp__in=numeros)
                | Q(evento_id__in=organiza, es_organizador=True))
            .order_by("evento__fecha", "evento_id", "id"))

    @staticmethod
    def organizador(evento_id: int) -> Participante | None:
        return Participante.objects.filter(
            evento_id=evento_id, es_organizador=True).first()

    @staticmethod
    def asignar_amigos(parejas: list[tuple[Participante, Participante]]) -> None:
        for participante, amigo in parejas:
            participante.amigo = amigo
        Participante.objects.bulk_update([p for p, _ in parejas], ["amigo"])

    @staticmethod
    def hay_sorteo(evento_id: int) -> bool:
        return Participante.objects.filter(
            evento_id=evento_id, amigo__isnull=False).exists()

    @staticmethod
    def eliminar(participante: Participante) -> None:
        participante.delete()

    @staticmethod
    def exclusiones(evento_id: int) -> list[tuple[int, int]]:
        """Pares (quien regala, a quien no le puede tocar)."""
        return list(
            Exclusion.objects.filter(participante__evento_id=evento_id)
            .order_by("id").values_list("participante_id", "excluido_id"))

    @staticmethod
    def quitar_exclusiones(participante_id: int) -> None:
        Exclusion.objects.filter(participante_id=participante_id).delete()

    @staticmethod
    def con_amigo(evento_id: int) -> list[Participante]:
        return list(
            Participante.objects.select_related("amigo")
            .filter(evento_id=evento_id, amigo__isnull=False))

    @staticmethod
    def crear_exclusiones(
        pares: list[tuple[Participante, Participante]]
    ) -> None:
        Exclusion.objects.bulk_create(
            Exclusion(participante=p, excluido=e) for p, e in pares)

    @staticmethod
    def actualizar_whatsapp(participante: Participante, whatsapp: str) -> None:
        """Con otro numero, el enlace corto anterior deja de servir."""
        if participante.whatsapp != whatsapp:
            participante.clave = nueva_clave()
        participante.whatsapp = whatsapp
        participante.save(update_fields=["whatsapp", "clave"])

    @staticmethod
    def con_regalo_listo(evento_id: int) -> list[Participante]:
        """Quienes ya tienen un regalo esperandoles, sin decir de quien."""
        return list(Participante.objects.filter(
            evento_id=evento_id, regalador__regalo_listo_en__isnull=False))

    @staticmethod
    def marcar_regalo(participante: Participante, listo: bool) -> None:
        participante.regalo_listo_en = timezone.now() if listo else None
        participante.save(update_fields=["regalo_listo_en"])

    @staticmethod
    def marcar_visto(token: str) -> None:
        Participante.objects.filter(
            token=token, visto_en__isnull=True).update(visto_en=timezone.now())
