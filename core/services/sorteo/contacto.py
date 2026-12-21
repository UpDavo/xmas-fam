import re
from typing import NamedTuple

from django.conf import settings


class Pais(NamedTuple):
    codigo: str
    nombre: str
    regla: str  # celular sin codigo de pais ni cero inicial
    ejemplo: str


# Fuente unica de las reglas: los formularios las leen de aqui.
PAISES = [
    Pais("593", "Ecuador", r"9\d{8}", "99 123 4567"),
    Pais("54", "Argentina", r"9?\d{10}", "9 11 2345 6789"),
    Pais("55", "Brasil", r"\d{10,11}", "11 91234 5678"),
    Pais("56", "Chile", r"9\d{8}", "9 1234 5678"),
    Pais("57", "Colombia", r"3\d{9}", "300 123 4567"),
    Pais("34", "España", r"[67]\d{8}", "612 34 56 78"),
    Pais("1", "Estados Unidos y Canadá", r"[2-9]\d{9}", "305 123 4567"),
    Pais("39", "Italia", r"3\d{8,9}", "312 345 6789"),
    Pais("52", "México", r"\d{10}", "55 1234 5678"),
    Pais("507", "Panamá", r"6\d{7}", "6123 4567"),
    Pais("51", "Perú", r"9\d{8}", "912 345 678"),
    Pais("58", "Venezuela", r"4\d{9}", "412 123 4567"),
]
POR_CODIGO = {p.codigo: p for p in PAISES}


def separar_whatsapp(completo: str) -> tuple[str, str]:
    """+593991234567 a ("593", "991234567"). Pais vacio si no esta en la lista."""
    digitos = re.sub(r"\D", "", completo)
    for largo in (3, 2, 1):
        if digitos[:largo] in POR_CODIGO:
            return digitos[:largo], digitos[largo:]
    return "", f"+{digitos}" if digitos else ""


def limpiar_whatsapp(valor, pais: str | None = None) -> str:
    """
    Devuelve el celular en formato internacional o explica que esta mal.

    Acepta 0991234567, 991234567, 593991234567 y +593 99 123 4567.
    """
    original = str(valor or "").strip()
    if not original:
        raise ValueError("Falta el número de WhatsApp")
    if re.search(r"[^\d\s()+.\-]", original):
        raise ValueError(f"El WhatsApp {original} solo puede llevar números")
    digitos = re.sub(r"\D", "", original)
    pais = settings.CODIGO_PAIS if pais is None else str(pais).strip()

    if original.startswith("+") or digitos.startswith("00") or not pais:
        completo = digitos[2:] if digitos.startswith("00") else digitos
        pais, nacional = separar_whatsapp(completo)
        if not pais:
            if not 8 <= len(completo) <= 15 or completo.startswith("0"):
                raise ValueError(
                    f"El WhatsApp {original} no es válido. Escríbelo con el "
                    "código de país")
            return f"+{completo}"
    else:
        nacional = digitos
        if pais not in POR_CODIGO:
            raise ValueError("Elige un país de la lista")

    regla = POR_CODIGO[pais]
    nacional = nacional.lstrip("0")
    if not re.fullmatch(regla.regla, nacional) and nacional.startswith(pais):
        nacional = nacional[len(pais):].lstrip("0")
    if not re.fullmatch(regla.regla, nacional):
        raise ValueError(
            f"El WhatsApp {original} no es un celular de {regla.nombre}. "
            f"Ejemplo: +{pais} {regla.ejemplo}")
    return f"+{pais}{nacional}"
