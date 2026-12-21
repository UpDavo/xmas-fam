from django.db import models

from core.models.sorteo.participante import Participante


class Donacion(models.Model):
    participante = models.ForeignKey(
        Participante, on_delete=models.CASCADE, related_name="donaciones")
    producto = models.CharField(max_length=80)
    # Unidades para UNA donacion; el total depende de evento.numero_donaciones.
    cantidad = models.PositiveIntegerField()
    recibida = models.BooleanField(default=False)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "donaciones"
        ordering = ["id"]
