import random
import unicodedata

from core.models import Donacion, Evento, Participante
from core.repositories.sorteo.donacion_repository import DonacionRepository


# Los regalos que caben bajo el arbol.
MAXIMO_PRODUCTOS = 60

azar = random.SystemRandom()


def clave_producto(nombre: str) -> str:
    """Agrupa 'Pañales', 'panales' y 'Pañal' bajo la misma clave."""
    plano = unicodedata.normalize("NFKD", nombre.lower())
    plano = "".join(c for c in plano if not unicodedata.combining(c))
    palabras = []
    for palabra in plano.split():
        if len(palabra) > 4 and palabra.endswith("es") \
                and palabra[-3] in "lnr":
            palabra = palabra[:-2]
        elif len(palabra) > 3 and palabra.endswith("s"):
            palabra = palabra[:-1]
        palabras.append(palabra)
    return " ".join(palabras)


class DonacionService:

    @staticmethod
    def resumen(evento: Evento) -> dict:
        """Cada persona anota unidades por donacion; aqui se multiplican."""
        donaciones = DonacionRepository.listar(evento.id)
        for d in donaciones:
            d.total = d.cantidad * evento.numero_donaciones
        productos: dict[str, dict] = {}
        for d in donaciones:
            grupo = productos.setdefault(
                clave_producto(d.producto),
                {"nombre": d.producto, "total": 0, "por_donacion": 0,
                 "donaciones": []})
            grupo["total"] += d.total
            grupo["por_donacion"] += d.cantidad
            grupo["donaciones"].append(d)
        lista = sorted(productos.values(), key=lambda g: g["nombre"].lower())
        return {
            "donaciones": donaciones,
            "productos": lista,
            "regalos": [
                DonacionService._regalo(d, evento) for d in donaciones],
        }

    @staticmethod
    def _regalo(d: Donacion, evento: Evento) -> dict:
        detalle = f"Lo trae {d.participante.nombre}"
        if evento.numero_donaciones > 1:
            detalle += (f", {d.cantidad} para cada una de las "
                        f"{evento.numero_donaciones} donaciones")
        if d.recibida:
            detalle += ". Ya se recogió"
        return {"id": d.id, "titulo": f"{d.total} de {d.producto}",
                "detalle": f"{detalle}."}

    # ------------------------------------------------------------ reparto
    @staticmethod
    def validar_productos(lista) -> list[str]:
        if not isinstance(lista, list) or not all(
                isinstance(p, str) for p in lista):
            raise ValueError("La lista de productos no es válida")
        productos: dict[str, str] = {}
        for texto in lista:
            nombre = " ".join(texto.split())
            if not nombre:
                continue
            DonacionService._validar_largo(nombre)
            if clave_producto(nombre) in productos:
                raise ValueError(f"{nombre} está repetido en la lista")
            productos[clave_producto(nombre)] = nombre
        if not productos:
            raise ValueError("Escribe los productos que quieres repartir")
        if len(productos) > MAXIMO_PRODUCTOS:
            raise ValueError(
                f"Puedes repartir hasta {MAXIMO_PRODUCTOS} productos")
        return list(productos.values())

    @staticmethod
    def repartir(
        productos: list[str], participantes: list[Participante]
    ) -> None:
        """Al azar y parejo: nadie lleva dos mas que otra persona."""
        personas = [p.id for p in participantes]
        azar.shuffle(personas)
        mezcla = azar.sample(productos, len(productos))
        DonacionRepository.asignar([
            (personas[i % len(personas)], producto)
            for i, producto in enumerate(mezcla)])

    @staticmethod
    def cambios_para_emparejar(
        donaciones: list[Donacion], personas: list[int]
    ) -> list[tuple[Donacion, int]]:
        """
        Los productos justos que deben cambiar de manos, y a quien pasan.

        Lo que ya se recogio cuenta, pero se queda con quien lo trajo.
        """
        carga = dict.fromkeys(personas, 0)
        movibles: dict[int, list[Donacion]] = {p: [] for p in personas}
        for d in donaciones:
            if d.asignada:
                carga[d.participante_id] += 1
                if not d.recibida:
                    movibles[d.participante_id].append(d)
        for lista in movibles.values():
            azar.shuffle(lista)
        cambios = []
        while True:
            pueden = [p for p in personas if movibles[p]]
            if not pueden:
                return cambios
            da, recibe = max(pueden, key=carga.get), min(personas, key=carga.get)
            if carga[da] - carga[recibe] < 2:
                return cambios
            # Quien recibe tiene menos que nadie: nunca vuelve a dar.
            cambios.append((movibles[da].pop(), recibe))
            carga[da] -= 1
            carga[recibe] += 1

    @staticmethod
    def emparejar(evento: Evento, participantes: list[Participante]) -> int:
        """Devuelve cuantos productos cambiaron de persona."""
        cambios = DonacionService.cambios_para_emparejar(
            DonacionRepository.listar(evento.id), [p.id for p in participantes])
        return sum(DonacionRepository.pasar(d.id, p) for d, p in cambios)

    @staticmethod
    def asignadas(participante: Participante) -> list[Donacion]:
        return [
            d for d in DonacionService.resumen(participante.evento)["donaciones"]
            if d.asignada and d.participante_id == participante.id]

    # ------------------------------------------------------------ eleccion libre
    @staticmethod
    def _validar_largo(producto: str) -> None:
        if len(producto) > 80:
            raise ValueError("El producto admite hasta 80 caracteres")

    @staticmethod
    def agregar(
        participante: Participante, producto: str, cantidad: str
    ) -> None:
        producto = " ".join(producto.split())
        if not producto:
            raise ValueError("Escribe qué quieres donar")
        DonacionService._validar_largo(producto)
        if participante.evento.reparto_automatico:
            DonacionService._validar_sin_repetir(participante, producto)
        try:
            numero = int(cantidad)
        except (TypeError, ValueError):
            raise ValueError("La cantidad debe ser un número entero")
        if not 1 <= numero <= 100_000:
            raise ValueError("La cantidad debe ser de 1 en adelante")
        DonacionRepository.crear(participante.id, producto, numero)

    @staticmethod
    def _validar_sin_repetir(participante: Participante, producto: str) -> None:
        for d in DonacionRepository.listar(participante.evento_id):
            if d.asignada and d.participante_id == participante.id:
                raise ValueError("Ya tienes un producto asignado")
            if clave_producto(d.producto) == clave_producto(producto):
                raise ValueError(
                    f"{d.participante.nombre} ya trae {d.producto}. "
                    "Elige otra cosa.")

    @staticmethod
    def quitar(participante_id: int, donacion_id: int) -> None:
        if not DonacionRepository.eliminar(participante_id, donacion_id):
            raise ValueError("Esa donación ya no se puede quitar")
