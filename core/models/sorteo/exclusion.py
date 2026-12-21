from django.db import models

from core.models.sorteo.participante import Participante


class Exclusion(models.Model):
    """`participante` no puede regalarle a `excluido`."""

    participante = models.ForeignKey(
        Participante, on_delete=models.CASCADE, related_name="exclusiones")
    excluido = models.ForeignKey(
        Participante, on_delete=models.CASCADE, related_name="excluido_por")

    class Meta:
        db_table = "exclusiones"
        constraints = [
            models.UniqueConstraint(
                fields=["participante", "excluido"], name="exclusion_unica"),
        ]
