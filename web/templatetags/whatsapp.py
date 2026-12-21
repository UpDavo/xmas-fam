from django import template
from django.conf import settings

from core.services.sorteo.contacto import PAISES, separar_whatsapp

register = template.Library()


@register.inclusion_tag("web/_whatsapp.html")
def campo_whatsapp(identificador="", valor="", etiqueta="WhatsApp"):
    pais, numero = separar_whatsapp(valor) if valor else (
        settings.CODIGO_PAIS, "")
    return {
        "paises": PAISES, "pais": pais, "numero": numero,
        "identificador": identificador, "etiqueta": etiqueta,
    }
