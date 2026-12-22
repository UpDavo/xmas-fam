import secrets

from django.db import models


def nuevo_token() -> str:
    return secrets.token_urlsafe(18)


class Evento(models.Model):
    class Tipo(models.TextChoices):
        AMIGO_SECRETO = "amigo", "Amigo secreto"
        DONACIONES = "donaciones", "Donaciones"

    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    codigo = models.CharField(max_length=6, unique=True)
    token_organizador = models.CharField(
        max_length=40, unique=True, default=nuevo_token)
    nombre = models.CharField(max_length=80)
    fecha = models.DateField()
    monto = models.CharField(max_length=40, blank=True)
    # Cuantas donaciones iguales se arman: multiplica lo que pone cada persona.
    numero_donaciones = models.PositiveSmallIntegerField(default=1)
    # Donaciones: los productos salen de una lista y se reparten solos.
    reparto_automatico = models.BooleanField(default=False)
    lugar = models.CharField(max_length=160)
    descripcion = models.TextField(max_length=2000, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "eventos"

    def __str__(self) -> str:
        return self.nombre

    @property
    def es_amigo_secreto(self) -> bool:
        return self.tipo == self.Tipo.AMIGO_SECRETO
