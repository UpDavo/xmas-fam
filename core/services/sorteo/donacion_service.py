import unicodedata

from core.models import Donacion, Evento
from core.repositories.sorteo.donacion_repository import DonacionRepository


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

    @staticmethod
    def agregar(participante_id: int, producto: str, cantidad: str) -> None:
        producto = " ".join(producto.split())
        if not producto:
            raise ValueError("Escribe qué quieres donar")
        if len(producto) > 80:
            raise ValueError("El producto admite hasta 80 caracteres")
        try:
            numero = int(cantidad)
        except (TypeError, ValueError):
            raise ValueError("La cantidad debe ser un número entero")
        if not 1 <= numero <= 100_000:
            raise ValueError("La cantidad debe ser de 1 en adelante")
        DonacionRepository.crear(participante_id, producto, numero)

    @staticmethod
    def quitar(participante_id: int, donacion_id: int) -> None:
        if not DonacionRepository.eliminar(participante_id, donacion_id):
            raise ValueError("Esa donación ya no se puede quitar")
