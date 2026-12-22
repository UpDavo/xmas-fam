import csv
import io
import logging
import secrets
from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from core.models import Envio, Evento, Participante
from core.repositories.sorteo.donacion_repository import DonacionRepository
from core.repositories.sorteo.envio_repository import EnvioRepository
from core.repositories.sorteo.evento_repository import EventoRepository
from core.repositories.sorteo.participante_repository import (
    ParticipanteRepository,
)
from core.services.sorteo.contacto import limpiar_whatsapp, separar_whatsapp
from core.services.sorteo.donacion_service import DonacionService
from core.services.sorteo.envio_service import EnvioService
from core.services.sorteo.errores import NoEncontrado
from core.services.sorteo.sorteo_service import SorteoService

# Sin 0, O, 1, I ni L: el codigo se dicta y se copia a mano.
ALFABETO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
MINIMO_AMIGOS = 3
MAXIMO_PARTICIPANTES = 60
MAXIMO_DONACIONES = 500

logger = logging.getLogger(__name__)


def _texto(datos: dict, campo: str, maximo: int, falta: str = "") -> str:
    valor = str(datos.get(campo) or "").strip()
    if falta and not valor:
        raise ValueError(falta)
    if len(valor) > maximo:
        raise ValueError(f"El campo {campo} admite hasta {maximo} caracteres")
    return valor


class EventoService:

    # ------------------------------------------------------------ crear
    @staticmethod
    def crear(datos: dict) -> Evento:
        """
        La primera persona de la lista es quien organiza.

        El amigo secreto nace sin sorteo: se puede sumar gente hasta sortear.
        """
        if not isinstance(datos, dict):
            raise ValueError("Los datos del evento no son válidos")
        tipo = datos.get("tipo")
        if tipo not in Evento.Tipo.values:
            raise ValueError("Elige el tipo de evento")
        es_amigo = tipo == Evento.Tipo.AMIGO_SECRETO
        if datos.get("autorizado") is not True:
            raise ValueError(
                "Confirma que tienes permiso para usar los contactos")

        personas = EventoService._validar_personas(
            datos.get("participantes"), MINIMO_AMIGOS if es_amigo else 1)
        productos = (
            DonacionService.validar_productos(datos.get("productos"))
            if not es_amigo and datos.get("reparto") == "asignado" else [])
        campos = {
            "tipo": tipo,
            "reparto_automatico": bool(productos),
            "nombre": _texto(datos, "nombre", 80, "Ponle nombre al evento"),
            "fecha": EventoService._validar_fecha(datos.get("fecha")),
            "monto": _texto(datos, "monto", 40) if es_amigo else "",
            "numero_donaciones": 1 if es_amigo else (
                EventoService._validar_numero(datos.get("numero_donaciones"))),
            "lugar": _texto(datos, "lugar", 160, "Falta el lugar del evento"),
            "descripcion": _texto(datos, "descripcion", 2000),
        }

        exclusiones: set[tuple[int, int]] = set()
        if es_amigo:
            exclusiones = EventoService._validar_exclusiones(
                datos.get("exclusiones"), len(personas))
            # Avisa ahora si las exclusiones no dejan sortear.
            SorteoService.emparejar(len(personas), exclusiones)

        with transaction.atomic():
            evento = EventoRepository.crear(
                {**campos, "codigo": EventoService._codigo_libre()})
            creados = [
                ParticipanteRepository.crear(
                    evento, {**p, "es_organizador": i == 0})
                for i, p in enumerate(personas)
            ]
            if es_amigo:
                ParticipanteRepository.crear_exclusiones(
                    [(creados[a], creados[b]) for a, b in sorted(exclusiones)])
            else:
                if productos:
                    DonacionService.repartir(productos, creados)
                EnvioService.encolar(creados, Envio.Tipo.INVITACION)
            EnvioService.encolar(creados[:1], Envio.Tipo.CREADO)
        return evento

    @staticmethod
    def avisar_creacion(evento: Evento) -> None:
        """
        Manda a quien organiza el enlace de su panel.

        Un solo intento y sin esperar turno: si no sale ahora, lo termina el
        panel al abrirse. El evento ya existe, asi que nada de esto lo frena.
        """
        try:
            EnvioService.procesar_siguiente(evento.id, Envio.Tipo.CREADO)
        except Exception:
            logger.exception("Sin aviso de creacion del evento %s", evento.id)

    @staticmethod
    def _codigo_libre() -> str:
        while True:
            codigo = "".join(secrets.choice(ALFABETO) for _ in range(6))
            if not EventoRepository.existe_codigo(codigo):
                return codigo

    @staticmethod
    def _validar_fecha(valor) -> date:
        try:
            fecha = date.fromisoformat(str(valor or ""))
        except ValueError:
            raise ValueError("Elige la fecha del evento")
        if fecha < timezone.localdate():
            raise ValueError("La fecha del evento ya pasó")
        return fecha

    @staticmethod
    def _validar_numero(valor) -> int:
        try:
            numero = int(valor)
        except (TypeError, ValueError):
            raise ValueError("Indica cuántas donaciones van a armar")
        if not 1 <= numero <= MAXIMO_DONACIONES:
            raise ValueError(
                f"Puedes armar de 1 a {MAXIMO_DONACIONES} donaciones")
        return numero

    @staticmethod
    def _validar_personas(lista, minimo: int) -> list[dict]:
        if not isinstance(lista, list) or not all(
                isinstance(p, dict) for p in lista):
            raise ValueError("La lista de participantes no es válida")
        if len(lista) < minimo:
            raise ValueError(f"Necesitas al menos {minimo} personas")
        if len(lista) > MAXIMO_PARTICIPANTES:
            raise ValueError(
                f"El máximo es {MAXIMO_PARTICIPANTES} personas por evento")
        return [EventoService.validar_persona(p) for p in lista]

    @staticmethod
    def validar_persona(datos: dict) -> dict:
        nombre = _texto(datos, "nombre", 60, "A alguien le falta el nombre")
        try:
            whatsapp = limpiar_whatsapp(
                datos.get("whatsapp"), datos.get("pais"))
        except ValueError as e:
            raise ValueError(f"{nombre}: {e}")
        return {"nombre": nombre, "whatsapp": whatsapp}

    @staticmethod
    def _validar_exclusiones(lista, cantidad: int) -> set[tuple[int, int]]:
        pares = set()
        for par in lista or []:
            try:
                da, recibe = (int(x) for x in par)
            except (TypeError, ValueError):
                raise ValueError("Las exclusiones no son válidas")
            if not (0 <= da < cantidad and 0 <= recibe < cantidad):
                raise ValueError("Las exclusiones no son válidas")
            if da != recibe:
                pares.add((da, recibe))
        return pares

    # ------------------------------------------------------------ pagina publica
    @staticmethod
    def _por_codigo(codigo: str) -> Evento:
        evento = EventoRepository.por_codigo(codigo.strip().upper())
        if not evento:
            raise NoEncontrado()
        return evento

    @staticmethod
    def existe(codigo: str) -> bool:
        return EventoRepository.existe_codigo(codigo.strip().upper())

    @staticmethod
    def pagina_publica(codigo: str) -> dict:
        evento = EventoService._por_codigo(codigo)
        nombres = [p.nombre for p in ParticipanteRepository.listar(evento.id)]
        contexto = {
            "evento": evento,
            "sorteado": ParticipanteRepository.hay_sorteo(evento.id),
            "nombres": nombres,
            "escena": {
                "adornos": nombres, "regalos": EventoService.regalos(evento)},
        }
        if not evento.es_amigo_secreto:
            contexto.update(DonacionService.resumen(evento))
        return contexto

    @staticmethod
    def regalos(evento: Evento) -> list[dict]:
        """Lo que hay bajo el arbol. Es publico: nunca dice quien regala."""
        if not evento.es_amigo_secreto:
            return DonacionService.resumen(evento)["regalos"]
        return [
            {"id": p.id, "titulo": f"Para {p.nombre}",
             "detalle": "Su amigo secreto ya lo tiene listo."}
            for p in ParticipanteRepository.con_regalo_listo(evento.id)]

    @staticmethod
    def vista_arbol(codigo: str) -> dict:
        evento = EventoService._por_codigo(codigo)
        nombres = [p.nombre for p in ParticipanteRepository.listar(evento.id)]
        regalos = EventoService.regalos(evento)
        return {
            "evento": evento,
            # Medianoche en la zona del proyecto, no en la de quien mira.
            "empieza": EventoService._medianoche(evento.fecha),
            "termina": EventoService._medianoche(
                evento.fecha + timedelta(days=1)),
            "resumen": EventoService._resumen_arbol(
                evento, len(regalos), len(nombres)),
            "escena": {"adornos": nombres, "regalos": regalos},
        }

    @staticmethod
    def _medianoche(dia: date) -> str:
        return timezone.make_aware(datetime.combine(dia, time.min)).isoformat()

    @staticmethod
    def _resumen_arbol(evento: Evento, regalos: int, personas: int) -> str:
        if evento.es_amigo_secreto:
            return f"{regalos} de {personas} regalos bajo el árbol"
        nombre = "donación" if regalos == 1 else "donaciones"
        return f"{regalos} {nombre} bajo el árbol"

    @staticmethod
    def regalos_publicos(codigo: str) -> dict:
        evento = EventoService._por_codigo(codigo)
        regalos = EventoService.regalos(evento)
        return {
            "regalos": regalos,
            "resumen": EventoService._resumen_arbol(
                evento, len(regalos), ParticipanteRepository.contar(evento.id)),
        }

    @staticmethod
    def registrar_donante(codigo: str, datos: dict) -> Participante | None:
        """None si esa persona ya estaba: recibe su enlace de nuevo."""
        evento = EventoService._por_codigo(codigo)
        if evento.es_amigo_secreto:
            raise ValueError("Este evento no admite nuevos registros")
        persona = EventoService.validar_persona(datos)
        # El numero puede ser compartido; es la misma persona si coincide
        # tambien el nombre.
        existente = next(
            (p for p in ParticipanteRepository.por_whatsapp(
                evento.id, persona["whatsapp"])
             if p.nombre.casefold() == persona["nombre"].casefold()), None)
        if existente:
            EnvioService.reenviar_enlace(existente)
            return None
        if ParticipanteRepository.contar(evento.id) >= MAXIMO_PARTICIPANTES:
            raise ValueError("El evento ya llegó al máximo de personas")
        participante = ParticipanteRepository.crear(evento, persona)
        EnvioService.reenviar_enlace(participante)
        return participante

    # ------------------------------------------------------------ organizador
    @staticmethod
    def _por_token(token: str) -> Evento:
        evento = EventoRepository.por_token(token)
        if not evento:
            raise NoEncontrado()
        return evento

    @staticmethod
    def panel(token: str) -> dict:
        evento = EventoService._por_token(token)
        participantes = ParticipanteRepository.listar(evento.id)
        # Las invitaciones y los mensajes a todos son cosas aparte.
        invitaciones: dict[int, dict[str, Envio]] = {}
        mensajes: dict[str, dict] = {}
        for envio in EnvioRepository.listar(evento.id):
            if envio.tipo == Envio.Tipo.INVITACION:
                invitaciones.setdefault(
                    envio.participante_id, {})[envio.canal] = envio
            elif envio.tipo == Envio.Tipo.AVISO:
                grupo = mensajes.setdefault(envio.texto, {
                    "texto": envio.texto, "fecha": envio.creado_en,
                    "total": 0, "enviados": 0})
                grupo["total"] += 1
                grupo["enviados"] += envio.estado == Envio.Estado.ENVIADO
        nombres = {p.id: p.nombre for p in participantes}
        excluidos: dict[int, list[int]] = {}
        for da, recibe in ParticipanteRepository.exclusiones(evento.id):
            excluidos.setdefault(da, []).append(recibe)
        filas = [
            {"persona": p, "envios": list(invitaciones.get(p.id, {}).values()),
             "excluidos": excluidos.get(p.id, []),
             "no_le_toca": [nombres[i] for i in excluidos.get(p.id, [])]}
            for p in participantes
        ]
        contexto = {
            "evento": evento,
            "filas": filas,
            "lista": "\n".join(
                "\t".join(fila)
                for fila in EventoService._filas_lista(participantes)),
            "sorteado": any(p.amigo_id for p in participantes),
            "faltan": max(0, MINIMO_AMIGOS - len(participantes)),
            "organizador": next(
                (p for p in participantes if p.es_organizador), None),
            "invitaciones": EnvioRepository.resumen(
                evento.id, Envio.Tipo.INVITACION),
            "avisos": EnvioRepository.resumen(evento.id, Envio.Tipo.AVISO),
            "creado": EnvioRepository.resumen(evento.id, Envio.Tipo.CREADO),
            "mensajes": list(mensajes.values())[::-1],
            "simulado": not settings.ENVIOS_REALES,
            "escena": {
                "adornos": [p.nombre for p in participantes],
                "regalos": EventoService.regalos(evento)},
        }
        if not evento.es_amigo_secreto:
            contexto.update(DonacionService.resumen(evento))
        if evento.reparto_automatico:
            contexto["por_emparejar"] = len(
                DonacionService.cambios_para_emparejar(
                    contexto["donaciones"], [p.id for p in participantes]))
        return contexto

    @staticmethod
    def _filas_lista(participantes: list[Participante]) -> list[list[str]]:
        """
        La lista para llevarla a otro evento. La lee leerLista, en
        asistente.js.
        """
        filas = [["Nombre", "WhatsApp", "Rol"]]
        for p in participantes:
            nombre = " ".join(p.nombre.split())
            # Excel ejecutaria como formula un nombre que empiece asi.
            if nombre.startswith(("=", "+", "-", "@")):
                nombre = f"'{nombre}"
            # Con el espacio, Excel no convierte el numero en 5,93E+11.
            pais, numero = separar_whatsapp(p.whatsapp)
            filas.append([
                nombre, f"+{pais} {numero}" if pais else numero,
                "Organiza" if p.es_organizador else ""])
        return filas

    @staticmethod
    def exportar_csv(token: str) -> tuple[str, str]:
        """Devuelve el codigo del evento y el contenido del archivo."""
        evento = EventoService._por_token(token)
        salida = io.StringIO()
        # Punto y coma: es lo que Excel en español separa en columnas.
        csv.writer(salida, delimiter=";").writerows(
            EventoService._filas_lista(
                ParticipanteRepository.listar(evento.id)))
        return evento.codigo, salida.getvalue()

    @staticmethod
    def _antes_del_sorteo(evento: Evento) -> None:
        """Se llama dentro de una transaccion: aparta la lista."""
        EventoRepository.bloquear(evento.id)
        if ParticipanteRepository.hay_sorteo(evento.id):
            raise ValueError(
                "Los emparejamientos ya se generaron. La lista no se puede "
                "cambiar.")

    @staticmethod
    def _solo_amigo_secreto(evento: Evento) -> None:
        if not evento.es_amigo_secreto:
            raise ValueError("Este evento no tiene sorteo")

    @staticmethod
    @transaction.atomic
    def agregar_persona(token: str, datos: dict) -> tuple[str, list[str]]:
        """Devuelve el nombre y con quienes comparte ese numero."""
        evento = EventoService._por_token(token)
        EventoService._antes_del_sorteo(evento)
        persona = EventoService.validar_persona(datos)
        comparten = [
            p.nombre for p in ParticipanteRepository.por_whatsapp(
                evento.id, persona["whatsapp"])]
        if persona["nombre"].casefold() in (n.casefold() for n in comparten):
            raise ValueError(f"{persona['nombre']} ya está en la lista")
        if ParticipanteRepository.contar(evento.id) >= MAXIMO_PARTICIPANTES:
            raise ValueError(
                f"El máximo es {MAXIMO_PARTICIPANTES} personas por evento")
        nueva = ParticipanteRepository.crear(evento, persona)
        if not evento.es_amigo_secreto:
            EnvioService.encolar([nueva], Envio.Tipo.INVITACION)
        return nueva.nombre, comparten

    @staticmethod
    def _persona(evento: Evento, participante_id: int) -> Participante:
        persona = ParticipanteRepository.por_id(evento.id, participante_id)
        if not persona:
            raise NoEncontrado()
        return persona

    @staticmethod
    @transaction.atomic
    def quitar_persona(token: str, participante_id: int) -> str:
        evento = EventoService._por_token(token)
        EventoService._solo_amigo_secreto(evento)
        EventoService._antes_del_sorteo(evento)
        persona = EventoService._persona(evento, participante_id)
        if persona.es_organizador:
            raise ValueError("Quien organiza no se puede quitar")
        ParticipanteRepository.eliminar(persona)
        return persona.nombre

    @staticmethod
    @transaction.atomic
    def guardar_exclusiones(
        token: str, participante_id: int, excluidos: list[str]
    ) -> str:
        evento = EventoService._por_token(token)
        EventoService._solo_amigo_secreto(evento)
        EventoService._antes_del_sorteo(evento)
        persona = EventoService._persona(evento, participante_id)
        otros = {
            str(p.id): p for p in ParticipanteRepository.listar(evento.id)
            if p.id != persona.id}
        if not set(excluidos) <= set(otros):
            raise ValueError("Las exclusiones no son válidas")
        ParticipanteRepository.quitar_exclusiones(persona.id)
        ParticipanteRepository.crear_exclusiones(
            [(persona, otros[i]) for i in sorted(set(excluidos))])
        return persona.nombre

    @staticmethod
    @transaction.atomic
    def sortear(token: str) -> int:
        """Empareja a todos y deja listas las invitaciones. Una sola vez."""
        evento = EventoService._por_token(token)
        EventoService._solo_amigo_secreto(evento)
        EventoService._antes_del_sorteo(evento)
        personas = ParticipanteRepository.listar(evento.id)
        if len(personas) < MINIMO_AMIGOS:
            raise ValueError(f"Necesitas al menos {MINIMO_AMIGOS} personas")
        lugar = {p.id: i for i, p in enumerate(personas)}
        reparto = SorteoService.emparejar(len(personas), {
            (lugar[a], lugar[b])
            for a, b in ParticipanteRepository.exclusiones(evento.id)})
        ParticipanteRepository.asignar_amigos(
            [(personas[i], personas[r]) for i, r in enumerate(reparto)])
        return EnvioService.encolar(personas, Envio.Tipo.INVITACION)

    @staticmethod
    @transaction.atomic
    def emparejar_reparto(token: str) -> int:
        """Pasa productos a quien se sumo despues. Devuelve cuantos."""
        evento = EventoService._por_token(token)
        if not evento.reparto_automatico:
            raise ValueError("En este evento cada quien elige qué donar")
        EventoRepository.bloquear(evento.id)
        return DonacionService.emparejar(
            evento, ParticipanteRepository.listar(evento.id))

    @staticmethod
    def parejas(token: str) -> list[dict]:
        """Quien regala a quien. Va aparte del panel, que no debe revelarlo."""
        evento = EventoService._por_token(token)
        return [
            {"regala": p.nombre, "recibe": p.amigo.nombre}
            for p in ParticipanteRepository.con_amigo(evento.id)]

    @staticmethod
    def eliminar(token: str, codigo: str) -> str:
        """Borra el evento si quien organiza escribe su codigo."""
        evento = EventoService._por_token(token)
        if codigo.strip().upper() != evento.codigo:
            raise ValueError(
                "Ese no es el código del evento. No se borró nada.")
        EventoRepository.eliminar(evento)
        return evento.nombre

    @staticmethod
    def _tipo_envio(tipo: str) -> str:
        if tipo not in (
                Envio.Tipo.INVITACION, Envio.Tipo.AVISO, Envio.Tipo.CREADO):
            raise ValueError("Tipo de envío no válido")
        return tipo

    @staticmethod
    def procesar_envio(token: str, tipo: str) -> dict:
        evento = EventoService._por_token(token)
        return EnvioService.procesar_siguiente(
            evento.id, EventoService._tipo_envio(tipo))

    @staticmethod
    def mensaje_a_todos(token: str, texto: str) -> int:
        evento = EventoService._por_token(token)
        texto = _texto({"mensaje": texto}, "mensaje", 1000, "Escribe el mensaje")
        return EnvioService.encolar(
            ParticipanteRepository.listar(evento.id), Envio.Tipo.AVISO, texto)

    @staticmethod
    def reintentar(token: str, tipo: str) -> int:
        return EnvioRepository.reintentar_errores(
            EventoService._por_token(token).id,
            EventoService._tipo_envio(tipo))

    @staticmethod
    def corregir_contacto(
        token: str, participante_id: int, datos: dict
    ) -> tuple[str, list[str]]:
        """
        Guarda el numero y, si ya toca, deja la invitacion lista para salir.

        Devuelve el nombre y con quienes comparte ese numero.
        """
        evento = EventoService._por_token(token)
        participante = EventoService._persona(evento, participante_id)
        persona = EventoService.validar_persona(
            {**datos, "nombre": participante.nombre})
        comparten = [
            p.nombre for p in ParticipanteRepository.por_whatsapp(
                evento.id, persona["whatsapp"]) if p.id != participante.id]
        cambio = participante.whatsapp != persona["whatsapp"]
        with transaction.atomic():
            ParticipanteRepository.actualizar_whatsapp(
                participante, persona["whatsapp"])
            EnvioRepository.descartar_no_enviados(participante.id)
            if participante.amigo_id or not evento.es_amigo_secreto:
                EnvioService.encolar([participante], Envio.Tipo.INVITACION)
            if participante.es_organizador and cambio:
                EnvioService.encolar([participante], Envio.Tipo.CREADO)
        return participante.nombre, comparten

    @staticmethod
    def marcar_recibida(token: str, donacion_id: int, recibida: bool) -> None:
        evento = EventoService._por_token(token)
        if not DonacionRepository.marcar_recibida(
                evento.id, donacion_id, recibida):
            raise NoEncontrado()
