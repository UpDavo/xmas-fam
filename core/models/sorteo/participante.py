import secrets

from django.db import models

from core.models.sorteo.evento import Evento, nuevo_token

# Sin letras ni numeros que se confundan al copiarlos a mano.
ALFABETO = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def nueva_clave() -> str:
    return "".join(secrets.choice(ALFABETO) for _ in range(10))


class Participante(models.Model):
    evento = models.ForeignKey(
        Evento, on_delete=models.CASCADE, related_name="participantes")
    nombre = models.CharField(max_length=60)
    correo = models.EmailField(blank=True)
    # Puede repetirse: una familia comparte telefono.
    whatsapp = models.CharField(max_length=20, blank=True)
    token = models.CharField(max_length=40, unique=True, default=nuevo_token)
    # Enlace corto (/i/clave) que solo viaja por WhatsApp: abrirlo prueba que
    # el numero es suyo. Se renueva cuando cambia el numero.
    clave = models.CharField(max_length=12, unique=True, default=nueva_clave)
    es_organizador = models.BooleanField(default=False)
    # A quien le regala. Nulo en los eventos de donaciones.
    amigo = models.OneToOneField(
        "self", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="regalador")
    # Cuando avisa que ya tiene el regalo de su amigo; lo muestra en el arbol.
    regalo_listo_en = models.DateTimeField(null=True, blank=True)
    visto_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "participantes"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["evento", "correo"], name="correo_unico_por_evento",
                condition=~models.Q(correo="")),
        ]

    def __str__(self) -> str:
        return self.nombre
