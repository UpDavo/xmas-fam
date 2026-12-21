import random

INTENTOS_AL_AZAR = 200


class SorteoService:

    @staticmethod
    def emparejar(cantidad: int, exclusiones: set[tuple[int, int]]) -> list[int]:
        """
        Devuelve, por posicion, a quien le regala cada persona.

        Primero prueba mezclas completas, que dan un reparto uniforme. Si las
        exclusiones son muy estrictas busca una combinacion de forma exhaustiva,
        asi solo falla cuando de verdad no existe ninguna.
        """
        azar = random.SystemRandom()

        def permitido(da: int, recibe: int) -> bool:
            return da != recibe and (da, recibe) not in exclusiones

        orden = list(range(cantidad))
        for _ in range(INTENTOS_AL_AZAR):
            azar.shuffle(orden)
            if all(permitido(i, r) for i, r in enumerate(orden)):
                return orden

        opciones = []
        for i in range(cantidad):
            posibles = [r for r in range(cantidad) if permitido(i, r)]
            azar.shuffle(posibles)
            opciones.append(posibles)
        regalador: dict[int, int] = {}

        def ubicar(da: int, vistos: set[int]) -> bool:
            for recibe in opciones[da]:
                if recibe in vistos:
                    continue
                vistos.add(recibe)
                if recibe not in regalador or ubicar(regalador[recibe], vistos):
                    regalador[recibe] = da
                    return True
            return False

        for da in range(cantidad):
            if not ubicar(da, set()):
                raise ValueError(
                    "Con esas exclusiones no hay forma de que todos tengan "
                    "amigo secreto. Quita alguna e intenta de nuevo.")
        return [r for _, r in sorted((da, r) for r, da in regalador.items())]
