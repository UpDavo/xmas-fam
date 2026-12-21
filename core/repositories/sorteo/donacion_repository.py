from core.models import Donacion


class DonacionRepository:

    @staticmethod
    def listar(evento_id: int) -> list[Donacion]:
        return list(
            Donacion.objects.select_related("participante")
            .filter(participante__evento_id=evento_id)
        )

    @staticmethod
    def crear(participante_id: int, producto: str, cantidad: int) -> Donacion:
        return Donacion.objects.create(
            participante_id=participante_id, producto=producto,
            cantidad=cantidad)

    @staticmethod
    def eliminar(participante_id: int, donacion_id: int) -> bool:
        borradas, _ = Donacion.objects.filter(
            id=donacion_id, participante_id=participante_id,
            recibida=False).delete()
        return borradas > 0

    @staticmethod
    def marcar_recibida(
        evento_id: int, donacion_id: int, recibida: bool
    ) -> bool:
        return Donacion.objects.filter(
            id=donacion_id, participante__evento_id=evento_id
        ).update(recibida=recibida) > 0
