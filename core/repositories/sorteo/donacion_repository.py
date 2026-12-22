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
    def asignar(pares: list[tuple[int, str]]) -> None:
        """Pares (participante, producto): una unidad por donacion."""
        Donacion.objects.bulk_create(
            Donacion(participante_id=participante_id, producto=producto,
                     cantidad=1, asignada=True)
            for participante_id, producto in pares)

    @staticmethod
    def pasar(donacion_id: int, participante_id: int) -> bool:
        """Cambia quien la trae, salvo que ya se haya recogido."""
        return Donacion.objects.filter(
            id=donacion_id, asignada=True, recibida=False
        ).update(participante_id=participante_id) > 0

    @staticmethod
    def eliminar(participante_id: int, donacion_id: int) -> bool:
        borradas, _ = Donacion.objects.filter(
            id=donacion_id, participante_id=participante_id,
            recibida=False, asignada=False).delete()
        return borradas > 0

    @staticmethod
    def marcar_recibida(
        evento_id: int, donacion_id: int, recibida: bool
    ) -> bool:
        return Donacion.objects.filter(
            id=donacion_id, participante__evento_id=evento_id
        ).update(recibida=recibida) > 0
