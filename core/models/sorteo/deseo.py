from django.db import models

from core.models.sorteo.participante import Participante


class Deseo(models.Model):
    participante = models.ForeignKey(
        Participante, on_delete=models.CASCADE, related_name="deseos")
    posicion = models.PositiveSmallIntegerField()
    texto = models.CharField(max_length=120)
    enlace = models.URLField(max_length=500, blank=True)

    class Meta:
        db_table = "deseos"
        ordering = ["posicion"]
        constraints = [
            models.UniqueConstraint(
                fields=["participante", "posicion"], name="deseo_por_posicion"),
            models.CheckConstraint(
                condition=models.Q(posicion__gte=1, posicion__lte=3),
                name="maximo_tres_deseos"),
        ]
