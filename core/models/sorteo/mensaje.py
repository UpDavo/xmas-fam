from django.db import models

from core.models.sorteo.participante import Participante


class Mensaje(models.Model):
    """Mensaje anonimo del amigo secreto a la persona que le toco."""

    remitente = models.ForeignKey(
        Participante, on_delete=models.CASCADE, related_name="mensajes_enviados")
    destinatario = models.ForeignKey(
        Participante, on_delete=models.CASCADE, related_name="mensajes_recibidos")
    texto = models.TextField(max_length=1000)
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "mensajes"
        ordering = ["-id"]
