from django.db import models

from core.models.sorteo.participante import Participante


class Envio(models.Model):
    """Cola de correos y mensajes de WhatsApp pendientes de salir."""

    class Tipo(models.TextChoices):
        INVITACION = "invitacion", "Invitación"
        ENLACE = "enlace", "Enlace personal"
        AVISO = "aviso", "Mensaje a todos"
        CREADO = "creado", "Evento creado"

    class Canal(models.TextChoices):
        CORREO = "correo", "Correo"
        WHATSAPP = "whatsapp", "WhatsApp"

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Por enviar"
        ENVIANDO = "enviando", "Enviando"
        ENVIADO = "enviado", "Enviado"
        ERROR = "error", "No salió"

    participante = models.ForeignKey(
        Participante, on_delete=models.CASCADE, related_name="envios")
    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    canal = models.CharField(max_length=10, choices=Canal.choices)
    texto = models.TextField(blank=True)
    estado = models.CharField(
        max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    error = models.CharField(max_length=200, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    # Momento del ultimo intento; marca el ritmo de WhatsApp.
    tomado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "envios"
        ordering = ["id"]
        indexes = [models.Index(fields=["estado", "canal"])]
