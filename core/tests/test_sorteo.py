import json
import re
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from core.models import Donacion, Envio, Evento, Mensaje, Participante
from core.services.sorteo.contacto import limpiar_whatsapp
from core.services.sorteo.donacion_service import clave_producto
from core.services.sorteo.envio_service import EnvioService
from core.services.sorteo.evento_service import EventoService
from core.services.sorteo.mis_eventos_service import MisEventosService
from core.services.sorteo.sorteo_service import SorteoService
from core.services.whatsapp_service import WhatsAppLimite

ENVIAR = "core.services.sorteo.envio_service.WhatsAppService.send_message"


def datos_evento(**cambios) -> dict:
    return {
        "tipo": "amigo", "autorizado": True, "nombre": "Navidad",
        "fecha": (timezone.localdate() + timedelta(days=4)).isoformat(),
        "monto": "$5", "lugar": "Casa", "descripcion": "Traer bocaditos",
        "participantes": [
            {"nombre": n, "whatsapp": f"099000000{i}"}
            for i, n in enumerate(("Ana", "Beto", "Carla", "Dani"))],
        "exclusiones": [], **cambios,
    }


class SorteoTests(SimpleTestCase):

    def test_reparto_valido(self):
        for n in (3, 4, 10, 60):
            exclusiones = {(0, 1), (1, 0)} if n > 3 else set()
            for _ in range(30):
                r = SorteoService.emparejar(n, exclusiones)
                self.assertEqual(sorted(r), list(range(n)))
                self.assertTrue(all(
                    i != x and (i, x) not in exclusiones
                    for i, x in enumerate(r)))

    def test_encuentra_la_unica_combinacion(self):
        n = 14
        unica = {(i, (i + 1) % n) for i in range(n)}
        exclusiones = {
            (a, b) for a in range(n) for b in range(n) if (a, b) not in unica}
        self.assertEqual(
            SorteoService.emparejar(n, exclusiones),
            [(i + 1) % n for i in range(n)])

    def test_combinacion_imposible(self):
        with self.assertRaises(ValueError):
            SorteoService.emparejar(3, {(0, 1), (0, 2)})

    def test_whatsapp(self):
        for entrada in ("0991234567", "991234567", "+593 99 123 4567",
                        "593991234567", "00593991234567", "+593 0991234567"):
            self.assertEqual(limpiar_whatsapp(entrada), "+593991234567")
        for pais, entrada, salida in (
            ("1", "(305) 123-4567", "+13051234567"),
            ("57", "300 123 4567", "+573001234567"),
            ("593", "+34 612345678", "+34612345678"),
            ("", "+41 79 123 45 67", "+41791234567"),
        ):
            self.assertEqual(limpiar_whatsapp(entrada, pais), salida)
        for pais, mala in (
            ("593", "123"), ("593", ""), ("593", "022345678"),
            ("593", "99123456"), ("593", "09912345678"),
            ("593", "ana@ejemplo.com"), ("593", "99123456a"),
            ("999", "991234567"), ("57", "991234567"), ("", "12"),
        ):
            with self.assertRaises(ValueError, msg=mala):
                limpiar_whatsapp(mala, pais)

    def test_clave_producto(self):
        for a, b in (("Pañales", "pañal"), ("Aceites", "aceite"),
                     ("Dulces", "dulce"), ("Atún", "atunes")):
            self.assertEqual(clave_producto(a), clave_producto(b))


@override_settings(ENVIOS_REALES=False)
class FlujoTests(TestCase):

    def crear(self, sortear=True, **cambios) -> Evento:
        evento = EventoService.crear(datos_evento(**cambios))
        if sortear and evento.es_amigo_secreto:
            EventoService.sortear(evento.token_organizador)
        return evento

    def donaciones(self, numero=3) -> Evento:
        return self.crear(
            tipo="donaciones", numero_donaciones=numero,
            participantes=[{"nombre": "Ana", "whatsapp": "0990000000"}])

    def test_crear_por_http(self):
        r = self.client.post(
            "/crear/", json.dumps(datos_evento()),
            content_type="application/json")
        self.assertEqual(r.status_code, 201)
        self.assertContains(self.client.get(r.json()["url"]), "4 participantes")
        # Nace sin sorteo ni invitaciones.
        self.assertFalse(
            Participante.objects.filter(amigo__isnull=False).exists())
        self.assertFalse(Envio.objects.filter(tipo="invitacion").exists())

    def test_sumar_personas_y_sortear_al_final(self):
        evento = self.crear(sortear=False, participantes=[
            {"nombre": n, "whatsapp": f"099000000{i}"}
            for i, n in enumerate(("Ana", "Beto", "Carla"))])
        base = f"/o/{evento.token_organizador}/"

        def publicar(ruta, **datos):
            return self.client.post(f"{base}{ruta}/", datos, follow=True)

        def persona(nombre):
            return evento.participantes.get(nombre=nombre)

        def agregar(nombre, numero):
            return publicar(
                "agregar", nombre=nombre, whatsapp=numero, pais="593")

        for i, nombre in enumerate(("Dani", "Eva", "Error")):
            self.assertContains(
                agregar(nombre, f"098000000{i}"), "ya está en la lista")
        self.assertContains(agregar("eva", "0980000001"), "eva ya está")
        self.assertContains(agregar("Fito", "12"), "Fito:")
        self.assertContains(
            agregar("Gabi", "0980000001"), "también es de Eva")
        self.assertEqual(evento.participantes.count(), 7)

        ana, eva = persona("Ana"), persona("Eva")
        self.assertContains(
            publicar(f"quitar/{ana.id}"), "Quien organiza no se puede quitar")
        self.assertContains(
            publicar(f"quitar/{persona('Error').id}"), "Quitaste a Error")
        prohibidos = [persona(n).id for n in ("Beto", "Carla", "Dani", "Gabi")]
        r = publicar(f"exclusiones/{ana.id}", excluido=prohibidos)
        self.assertContains(r, "No le puede tocar")
        for malo in (ana.id, 999999, "x"):
            self.assertContains(
                publicar(f"exclusiones/{ana.id}", excluido=[malo]),
                "no son válidas")

        # Antes del sorteo la pagina personal espera, y ya recibe ideas.
        pagina = f"/p/{eva.token}/"
        self.assertContains(self.client.get(pagina), "todavía no se hace")
        self.client.post(f"{pagina}visto/")
        self.client.post(
            f"{pagina}deseos/", {"texto": ["Libro"], "enlace": [""]})
        eva.refresh_from_db()
        self.assertIsNone(eva.visto_en)
        publicar(f"contacto/{eva.id}", whatsapp="0987654321", pais="593")
        self.assertFalse(Envio.objects.filter(tipo="invitacion").exists())
        self.assertContains(
            self.client.get(f"/e/{evento.codigo}/"), "todavía no se hace")

        r = self.client.post(f"{base}sortear/")
        self.assertEqual((r.status_code, r.json()), (201, {"por_enviar": 6}))
        personas = list(evento.participantes.all())
        self.assertEqual(
            {p.amigo_id for p in personas}, {p.id for p in personas})
        self.assertEqual(persona("Ana").amigo_id, eva.id)
        self.assertContains(
            self.client.get(f"/p/{ana.token}/"), "Libro")

        # Una sola vez, y con la lista ya cerrada.
        parejas = {p.id: p.amigo_id for p in personas}
        self.assertEqual(
            self.client.post(f"{base}sortear/").status_code, 400)
        for r in (agregar("Tarde", "0970000000"),
                  publicar(f"quitar/{eva.id}"),
                  publicar(f"exclusiones/{ana.id}")):
            self.assertContains(r, "ya se generaron")
        self.assertEqual(
            {p.id: p.amigo_id for p in evento.participantes.all()}, parejas)
        self.assertEqual(Envio.objects.filter(tipo="invitacion").count(), 6)

    def test_sorteo_imposible_no_cambia_nada(self):
        evento = self.crear(sortear=False)
        base = f"/o/{evento.token_organizador}/"
        ana, *otros = evento.participantes.all()
        self.client.post(
            f"{base}exclusiones/{ana.id}/", {"excluido": [p.id for p in otros]})
        r = self.client.post(f"{base}sortear/")
        self.assertContains(r, "Con esas exclusiones", status_code=400)
        for p in otros[:2]:
            self.client.post(f"{base}quitar/{p.id}/")
        r = self.client.post(f"{base}sortear/")
        self.assertContains(r, "al menos 3 personas", status_code=400)
        self.assertContains(self.client.get(base), "Falta 1 persona para")
        self.assertFalse(Envio.objects.filter(tipo="invitacion").exists())

    def test_agregar_donante_desde_el_panel(self):
        evento, otro = self.donaciones(), self.crear(sortear=False)
        base = f"/o/{evento.token_organizador}/"
        self.client.post(f"{base}agregar/", {
            "nombre": "Luis", "whatsapp": "0980000000", "pais": "593"})
        luis = evento.participantes.get(nombre="Luis")
        self.assertEqual(luis.envios.filter(tipo="invitacion").count(), 1)
        self.assertEqual(self.client.post(f"{base}sortear/").status_code, 400)
        self.client.post(f"{base}quitar/{luis.id}/")
        self.assertTrue(evento.participantes.filter(id=luis.id).exists())
        # Las personas de otro evento no se tocan.
        ajena = otro.participantes.last()
        r = self.client.post(
            f"/o/{self.crear(sortear=False).token_organizador}"
            f"/quitar/{ajena.id}/")
        self.assertEqual(r.status_code, 404)

    def test_errores_de_creacion(self):
        sin_numero = [
            {"nombre": n, "correo": f"{n}@a.com"} for n in "ABC"]
        for cambio in (
            {"autorizado": False}, {"participantes": []}, {"fecha": "2020-01-01"},
            {"participantes": sin_numero},
            {"exclusiones": [[0, 99]]},
            {"exclusiones": "xx"}, {"tipo": "otro"}, {"participantes": [1, 2, 3]},
            {"tipo": "donaciones", "numero_donaciones": 0},
        ):
            r = self.client.post(
                "/crear/", json.dumps(datos_evento(**cambio)),
                content_type="application/json")
            self.assertEqual(r.status_code, 400, cambio)
        self.assertEqual(Evento.objects.count(), 0)

    def test_paginas_no_filtran_datos(self):
        evento = self.crear()
        publica = self.client.get(f"/e/{evento.codigo.lower()}/").content.decode()
        panel = self.client.get(f"/o/{evento.token_organizador}/").content.decode()
        self.assertNotIn("9900000", publica)
        ajenos = Participante.objects.filter(es_organizador=False)
        for p in Participante.objects.all():
            self.assertNotIn(p.token, publica)
        for p in ajenos:
            self.assertNotIn(p.token, panel)
        for ruta in ("/e/ZZZZZZ/", "/p/nada/", "/o/nada/"):
            self.assertEqual(self.client.get(ruta).status_code, 404)

    def test_mensajes_anonimos_y_deseos(self):
        self.crear()
        yo = Participante.objects.select_related("amigo").first()
        amigo = yo.amigo
        for i in range(5):
            self.client.post(f"/p/{yo.token}/mensaje/", {"texto": f"pista {i}"})
        self.assertEqual(Mensaje.objects.filter(destinatario=amigo).count(), 5)
        self.client.post(f"/p/{amigo.token}/deseos/", {
            "texto": ["Libro", "", "Taza", "Cuarto"],
            "enlace": ["ejemplo.com/libro", "", "", ""]})
        self.assertEqual(
            list(amigo.deseos.values_list("texto", flat=True)),
            ["Libro", "Taza"])
        self.assertContains(self.client.get(f"/p/{yo.token}/"), "Libro")
        self.client.post(f"/p/{amigo.token}/deseos/", {
            "texto": ["Malo"], "enlace": ["javascript://alert(1)"]})
        self.assertFalse(amigo.deseos.filter(texto="Malo").exists())
        r = self.client.get(f"/p/{amigo.token}/")
        self.assertContains(r, "pista 4")
        self.assertNotContains(r, yo.token)

    def test_envio_de_invitaciones(self):
        evento = self.crear()
        ruta = "core.services.sorteo.envio_service.WhatsAppService.send_message"
        with patch(ruta) as enviar:
            while EventoService.procesar_envio(
                evento.token_organizador, "invitacion")["estado"] != "listo":
                pass
            EventoService.mensaje_a_todos(evento.token_organizador, "Hola <b>")
            EventoService.procesar_envio(evento.token_organizador, "aviso")
        self.assertEqual(enviar.call_count, 5)
        for numero, texto in (c.args for c in enviar.call_args_list[:4]):
            yo = Participante.objects.get(whatsapp=numero)
            self.assertIn(f"/i/{yo.clave}", texto)
            self.assertNotIn(yo.token, texto)
            self.assertEqual(
                evento.token_organizador in texto, yo.es_organizador)
            self.assertNotIn(
                yo.amigo.nombre, texto.replace("Ana te invitó", ""))
        self.assertIn("Hola <b>", enviar.call_args.args[1])

    def test_eventos_viejos_con_correo_siguen_enviando(self):
        evento = self.crear()
        beto = Participante.objects.get(nombre="Beto")
        beto.correo, beto.whatsapp = "beto@ejemplo.com", ""
        beto.save()
        EventoService.mensaje_a_todos(evento.token_organizador, "Hola <b>")
        while EventoService.procesar_envio(
                evento.token_organizador, "aviso")["estado"] != "listo":
            pass
        self.assertEqual(mail.outbox[-1].to, ["beto@ejemplo.com"])
        self.assertIn("Hola &lt;b&gt;", mail.outbox[-1].alternatives[0][0])

    def test_whatsapp_limite_y_error(self):
        evento = self.crear(participantes=[
            {"nombre": f"P{i}", "whatsapp": f"099123456{i}"} for i in range(3)])
        ruta = "core.services.sorteo.envio_service.WhatsAppService.send_message"
        procesar = lambda: EventoService.procesar_envio(
                evento.token_organizador, "invitacion")
        with patch(ruta, side_effect=WhatsAppLimite):
            self.assertEqual(procesar()["estado"], "pendiente")
        with patch(ruta, side_effect=ValueError("no existe")):
            self.assertEqual(procesar()["estado"], "error")
        with patch(ruta), override_settings(ENVIOS_REALES=True):
            espera = procesar()
            self.assertEqual(espera["estado"], "espera")
            self.assertLessEqual(espera["segundos"], 60)
            self.assertEqual(espera["minutos"], 2)
        EventoService.reintentar(evento.token_organizador, "invitacion")
        self.assertEqual(Envio.objects.filter(
            tipo="invitacion", estado="pendiente").count(), 3)

    def test_pausas_al_azar_entre_mensajes(self):
        ahora = timezone.now()
        horas = [ahora + timedelta(seconds=i) for i in range(50)]
        pausas = [EnvioService._pausa("invitacion", h) for h in horas]
        self.assertTrue(all(20 <= p <= 60 for p in pausas))
        self.assertGreater(len({round(p) for p in pausas}), 10)
        # Insistir no cambia la pausa que ya toco.
        self.assertEqual(
            pausas, [EnvioService._pausa("invitacion", h) for h in horas])
        # Quien pide su enlace no espera como un envio masivo.
        self.assertEqual(EnvioService._pausa("enlace", ahora), 6)

    def test_corregir_contacto(self):
        evento = self.crear()
        beto = Participante.objects.get(nombre="Beto")
        url = f"/o/{evento.token_organizador}/contacto/{beto.id}/"
        self.client.post(url, {"whatsapp": "0990000000", "pais": "593"})
        beto.refresh_from_db()
        self.assertEqual(beto.whatsapp, "+593990000000")
        r = self.client.post(
            url, {"whatsapp": "0990000000", "pais": "593"}, follow=True)
        self.assertContains(r, "Ese número también es de Ana")
        self.client.post(url, {"whatsapp": "98 765 4321", "pais": "593"})
        beto.refresh_from_db()
        self.assertEqual(beto.whatsapp, "+593987654321")
        self.assertEqual(beto.envios.count(), 1)

    def test_donaciones_se_multiplican(self):
        evento = self.donaciones(3)
        r = self.client.post(f"/e/{evento.codigo}/registro/", {
            "nombre": "Luis", "whatsapp": "0991234567"})
        luis = Participante.objects.get(nombre="Luis")
        self.assertRedirects(r, f"/p/{luis.token}/")
        ana = Participante.objects.get(nombre="Ana")
        self.client.post(f"/p/{ana.token}/donar/", {
            "producto": "Aceite", "cantidad": "1"})
        self.client.post(f"/p/{luis.token}/donar/", {
            "producto": "aceites", "cantidad": "2"})
        contexto = self.client.get(f"/e/{evento.codigo}/").context
        self.assertEqual(len(contexto["productos"]), 1)
        self.assertEqual(contexto["productos"][0]["total"], 9)
        self.assertEqual(contexto["productos"][0]["por_donacion"], 3)
        for mala in ("0", "-1", "x", ""):
            self.client.post(f"/p/{ana.token}/donar/", {
                "producto": "Mal", "cantidad": mala})
        self.assertFalse(Donacion.objects.filter(producto="Mal").exists())

    def test_quitar_solo_lo_propio(self):
        evento = self.donaciones(1)
        ana = Participante.objects.get(nombre="Ana")
        self.client.post(f"/e/{evento.codigo}/registro/", {
            "nombre": "Luis", "whatsapp": "0998888888"})
        luis = Participante.objects.get(nombre="Luis")
        self.client.post(f"/p/{ana.token}/donar/", {
            "producto": "Arroz", "cantidad": "4"})
        d = Donacion.objects.get()
        self.client.post(f"/p/{luis.token}/donar/{d.id}/quitar/")
        self.assertTrue(Donacion.objects.exists())
        self.client.post(
            f"/o/{evento.token_organizador}/recibida/{d.id}/", {"recibida": "1"})
        self.client.post(f"/p/{ana.token}/donar/{d.id}/quitar/")
        self.assertTrue(Donacion.objects.exists())
        self.client.post(
            f"/o/{evento.token_organizador}/recibida/{d.id}/", {"recibida": "0"})
        self.client.post(f"/p/{ana.token}/donar/{d.id}/quitar/")
        self.assertFalse(Donacion.objects.exists())

    def test_arbol_publico_no_dice_quien_regala(self):
        evento = self.crear()
        url = f"/e/{evento.codigo}/arbol/"
        self.assertContains(self.client.get(url), "0 de 4 regalos")
        yo = Participante.objects.select_related("amigo").get(nombre="Ana")
        self.client.post(f"/p/{yo.token}/regalo/", {"listo": "1"})
        r = self.client.get(f"{url}regalos/").json()
        self.assertEqual(r["regalos"], [{
            "id": yo.amigo_id, "titulo": f"Para {yo.amigo.nombre}",
            "detalle": "Su amigo secreto ya lo tiene listo."}])
        self.assertEqual(r["resumen"], "1 de 4 regalos bajo el árbol")
        pagina = self.client.get(url).content.decode()
        self.assertNotIn("9900000", pagina)
        for p in Participante.objects.all():
            self.assertNotIn(p.token, pagina)
        self.client.post(f"/p/{yo.token}/regalo/", {"listo": "0"})
        self.assertEqual(
            self.client.get(f"{url}regalos/").json()["regalos"], [])

    def test_regalos_en_la_pagina_de_amigo_secreto(self):
        self.crear()
        personas = list(Participante.objects.select_related("amigo"))
        for p in personas:
            self.client.post(f"/p/{p.token}/regalo/", {"listo": "1"})
        yo = personas[0]
        url = f"/p/{yo.token}/"

        def regalos():
            return self.client.get(url).context["escena"]["regalos"]

        self.assertEqual(regalos(), [])
        self.client.post(f"{url}visto/")
        self.assertEqual(len(regalos()), len(personas))
        self.assertEqual(regalos()[0]["titulo"], f"Para {yo.amigo.nombre}")
        self.client.post(f"{url}regalo/", {"listo": "0"})
        self.assertNotIn(yo.amigo_id, [r["id"] for r in regalos()])

    def test_parejas_solo_para_quien_organiza(self):
        evento = self.crear()
        url = f"/o/{evento.token_organizador}/parejas/"
        self.assertEqual(self.client.get(url).status_code, 405)
        r = self.client.post(url)
        self.assertEqual(r["Cache-Control"], "no-store")
        self.assertEqual(
            {(p["regala"], p["recibe"]) for p in r.json()["parejas"]},
            {(p.nombre, p.amigo.nombre) for p in
             Participante.objects.select_related("amigo")})
        yo = Participante.objects.first()
        for ajeno in (yo.token, evento.codigo, "x"):
            self.assertEqual(
                self.client.post(f"/o/{ajeno}/parejas/").status_code, 404)
        panel = self.client.get(f"/o/{evento.token_organizador}/")
        self.assertContains(panel, "Ver quién regala a quién")
        self.assertNotContains(panel, "le regala a")
        otro = self.donaciones()
        self.assertNotContains(
            self.client.get(f"/o/{otro.token_organizador}/"), "ver-parejas")

    def test_llevar_la_lista_a_otro_evento(self):
        evento = self.crear(participantes=[
            {"nombre": n, "whatsapp": f"099000000{i}"}
            for i, n in enumerate(("Ana", "=Beto", "Peña; Sofía"))])
        base = f"/o/{evento.token_organizador}/"
        r = self.client.get(f"{base}participantes.csv")
        self.assertIn(
            f"participantes-{evento.codigo}.csv", r["Content-Disposition"])
        self.assertEqual(r["Cache-Control"], "no-store")
        self.assertEqual(r.content.decode("utf-8-sig").splitlines(), [
            "Nombre;WhatsApp;Rol",
            "Ana;+593 990000000;Organiza",
            "'=Beto;+593 990000001;",
            '"Peña; Sofía";+593 990000002;'])
        self.assertContains(
            self.client.get(base), "Ana\t+593 990000000\tOrganiza")
        for ajeno in (Participante.objects.first().token, evento.codigo):
            self.assertEqual(self.client.get(
                f"/o/{ajeno}/participantes.csv").status_code, 404)

    def test_arbol_de_donaciones(self):
        evento = self.donaciones(3)
        ana = Participante.objects.get(nombre="Ana")
        self.client.post(f"/p/{ana.token}/donar/", {
            "producto": "Aceite", "cantidad": "1"})
        r = self.client.get(f"/e/{evento.codigo}/arbol/regalos/").json()
        self.assertEqual(r["regalos"][0]["titulo"], "3 de Aceite")
        self.assertIn("Lo trae Ana", r["regalos"][0]["detalle"])
        self.assertEqual(r["resumen"], "1 donación bajo el árbol")
        self.assertEqual(
            self.client.get("/e/ZZZZZZ/arbol/").status_code, 404)

    def repartido(self, productos, personas=("Ana", "Beto", "Carla"), numero=3):
        return self.crear(
            tipo="donaciones", numero_donaciones=numero, reparto="asignado",
            productos=productos, participantes=[
                {"nombre": n, "whatsapp": f"099000000{i}"}
                for i, n in enumerate(personas)])

    def cargas(self, evento) -> list[int]:
        return sorted(
            p.donaciones.filter(asignada=True).count()
            for p in evento.participantes.all())

    def test_reparto_automatico(self):
        lista = ["Arroz", "Aceite", " Atún ", "Azúcar", "", "Fideos"]
        evento = self.repartido(lista)
        self.assertEqual(self.cargas(evento), [1, 2, 2])
        regalos = self.client.get(
            f"/e/{evento.codigo}/arbol/regalos/").json()["regalos"]
        self.assertEqual(sorted(r["titulo"] for r in regalos), [
            "3 de Aceite", "3 de Arroz", "3 de Atún", "3 de Azúcar",
            "3 de Fideos"])
        d = Donacion.objects.select_related("participante").first()
        base = f"/p/{d.participante.token}/"
        pagina = self.client.get(base)
        self.assertContains(pagina, "esto te toca llevar")
        self.assertContains(pagina, f"3 de {d.producto}")
        self.assertNotContains(pagina, 'name="producto"')
        # Lo asignado no se quita ni se le suma otra cosa.
        self.client.post(f"{base}donar/{d.id}/quitar/")
        self.client.post(f"{base}donar/", {"producto": "Pan", "cantidad": "1"})
        self.assertEqual(Donacion.objects.count(), 5)
        envio = d.participante.envios.get(tipo="invitacion")
        texto = EnvioService.texto_plano(envio)
        self.assertIn(f"• 3 de {d.producto}", texto)
        self.assertNotIn("elige qué quieres", texto)

    def test_reparto_con_menos_productos_que_personas(self):
        evento = self.repartido(["Arroz", "Aceite"])
        self.assertEqual(self.cargas(evento), [0, 1, 1])
        libre = evento.participantes.get(donaciones=None)
        base = f"/p/{libre.token}/"
        self.assertContains(self.client.get(base), 'name="producto"')
        for producto in ("ARROZ", "Pan"):
            self.client.post(
                f"{base}donar/", {"producto": producto, "cantidad": "1"})
        self.assertEqual(libre.donaciones.get().producto, "Pan")
        self.assertIn("elige qué quieres", EnvioService.texto_plano(
            libre.envios.get(tipo="invitacion")))

    def test_emparejar_reparto(self):
        evento = self.repartido(
            ["Arroz", "Aceite", "Atún", "Azúcar", "Fideos", "Sal"], ("Ana",))
        base = f"/o/{evento.token_organizador}/"
        self.assertNotContains(self.client.get(base), "Emparejar reparto")
        recogida = Donacion.objects.first()
        self.client.post(f"{base}recibida/{recogida.id}/", {"recibida": "1"})
        for i, nombre in enumerate(("Luis", "Rosa")):
            self.client.post(f"{base}agregar/", {
                "nombre": nombre, "whatsapp": f"098000000{i}", "pais": "593"})
        self.assertEqual(self.cargas(evento), [0, 0, 6])
        self.assertContains(self.client.get(base), "4 productos pasarían")
        self.client.post(f"{base}emparejar/")
        self.assertEqual(self.cargas(evento), [2, 2, 2])
        recogida.refresh_from_db()
        self.assertEqual(recogida.participante.nombre, "Ana")
        self.assertNotContains(self.client.get(base), "Emparejar reparto")
        # Si todo lo de una persona ya se recogio, no se mueve nada.
        Donacion.objects.update(
            recibida=True, participante=recogida.participante)
        self.client.post(f"{base}emparejar/")
        self.assertEqual(self.cargas(evento), [0, 0, 6])

    def test_lista_de_productos_no_valida(self):
        for productos in (None, [], [" "], "Arroz", [1], ["x" * 81],
                          ["Panal", "Pañales"], [f"p{i}" for i in range(61)]):
            with self.assertRaises(ValueError, msg=productos):
                self.repartido(productos)
        self.assertEqual(Evento.objects.count(), 0)
        # En amigo secreto la lista no cuenta.
        evento = self.crear(reparto="asignado", productos=["Arroz"])
        self.assertFalse(evento.reparto_automatico)
        self.assertFalse(Donacion.objects.exists())
        libre = self.donaciones()
        self.client.post(f"/o/{libre.token_organizador}/emparejar/")
        self.assertNotContains(
            self.client.get(f"/o/{libre.token_organizador}/"), "Emparejar")

    def test_numero_compartido(self):
        self.crear(participantes=[
            {"nombre": n, "whatsapp": "0991234567"}
            for n in ("Anthony", "Daniela", "Lorena")])
        # Cada persona recibe su propia invitacion aunque compartan telefono.
        self.assertEqual(Envio.objects.filter(
            tipo="invitacion",
            participante__whatsapp="+593991234567").count(), 3)

    def test_donantes_con_el_mismo_numero(self):
        evento = self.donaciones(1)
        url = f"/e/{evento.codigo}/registro/"
        for nombre in ("Luis", "Rosa", "luis"):
            self.client.post(url, {
                "nombre": nombre, "whatsapp": "0998888888", "pais": "593"})
        self.assertEqual(
            Participante.objects.filter(whatsapp="+593998888888").count(), 2)

    @override_settings(ALLOWED_HOSTS=["127.0.0.1"], BASE_URL="http://otro:1")
    def test_enlaces_usan_la_direccion_abierta(self):
        evento = self.crear()
        base = f"http://127.0.0.1:8001/e/{evento.codigo}/"
        for ruta in (f"/o/{evento.token_organizador}/",
                     f"/e/{evento.codigo}/arbol/"):
            r = self.client.get(ruta, HTTP_HOST="127.0.0.1:8001")
            self.assertContains(r, f'data-compartir="{base}arbol/"')
            self.assertNotContains(r, "http://otro:1")

    def test_contador_usa_la_medianoche_local(self):
        evento = self.crear(fecha="2099-12-25")
        r = self.client.get(f"/e/{evento.codigo}/arbol/")
        self.assertContains(r, 'data-empieza="2099-12-25T00:00:00-05:00"')
        self.assertContains(r, 'data-termina="2099-12-26T00:00:00-05:00"')

    def test_invitaciones_y_mensajes_son_independientes(self):
        evento = self.crear()
        base = f"/o/{evento.token_organizador}/"
        r = self.client.post(f"{base}aviso/", {"texto": "Traigan juegos"})
        self.assertEqual((r.status_code, r.json()), (201, {"por_enviar": 4}))
        while self.client.post(
                f"{base}enviar/", {"tipo": "aviso"}).json()["estado"] != "listo":
            pass
        contexto = self.client.get(base).context
        self.assertEqual(contexto["avisos"]["enviados"], 4)
        self.assertEqual(contexto["invitaciones"]["pendientes"], 4)
        self.assertEqual(contexto["mensajes"][0]["enviados"], 4)
        for ruta, datos in (("aviso", {"texto": " "}), ("enviar", {}),
                            ("reintentar", {"tipo": "enlace"})):
            r = self.client.post(f"{base}{ruta}/", datos)
            self.assertEqual(r.status_code, 400, ruta)

    def test_paginas_de_error(self):
        ruta = "web.views.evento.EventoService.pagina_publica"
        cliente = Client(raise_request_exception=False)
        for falla, estado, texto, registro in (
            (RuntimeError("clave-secreta"), 500, "Se fue la luz del árbol",
             "django.request"),
            (PermissionDenied(), 403, "Esta página no es para ti",
             "django.request"),
            (SuspiciousOperation("x"), 400,
             "No pudimos leer esa dirección", "django.security"),
        ):
            with patch(ruta, side_effect=falla), \
                    self.assertLogs(registro, "WARNING"):
                r = cliente.get("/e/ABCDEF/")
            self.assertContains(r, texto, status_code=estado)
            self.assertNotContains(r, "clave-secreta", status_code=estado)
        self.assertContains(
            cliente.get("/nada/"), "Este regalo viene vacío", status_code=404)
        self.assertContains(
            cliente.get("/p/x/mensaje/"), "Aquí no hay nada que abrir",
            status_code=405)
        self.assertContains(
            self.client.get(f"/e/{self.crear().codigo}/"),
            "revisa el mensaje de WhatsApp")
        r = Client(enforce_csrf_checks=True).post("/p/x/mensaje/")
        self.assertContains(
            r, "Esta página caducó", status_code=403)

    def enlace_whatsapp(self, participante) -> str:
        envio = Envio.objects.get(
            participante=participante, tipo="invitacion")
        texto = EnvioService.texto_plano(envio)
        return re.search(r"/i/\w+", texto).group()

    def test_mis_eventos_guarda_lo_que_se_abre(self):
        evento, otro = self.crear(nombre="Navidad uno"), self.donaciones()
        yo = evento.participantes.get(nombre="Beto")
        self.assertContains(
            self.client.get("/mis-eventos/"), "Todavía no hay ninguno")
        self.client.get(f"/p/{yo.token}/")
        r = self.client.get("/mis-eventos/")
        self.assertEqual(r.context["mis"]["total"], 1)
        self.assertNotContains(r, evento.token_organizador)
        self.client.get(f"/o/{otro.token_organizador}/")
        r = self.client.get("/mis-eventos/")
        self.assertEqual(r.context["mis"]["total"], 2)
        self.assertContains(r, otro.token_organizador)
        self.assertContains(self.client.get(f"/p/{yo.token}/"), otro.nombre)
        Evento.objects.filter(id=evento.id).update(
            fecha=timezone.localdate() - timedelta(days=1))
        mis = self.client.get("/mis-eventos/").context["mis"]
        self.assertEqual((len(mis["proximos"]), len(mis["pasados"])), (1, 1))
        self.client.post("/mis-eventos/olvidar/")
        r = self.client.get("/mis-eventos/")
        self.assertEqual(r.context["mis"]["total"], 0)

    def test_volver_desde_el_arbol(self):
        evento = self.donaciones()
        yo = evento.participantes.first()
        arbol, panel = f"/e/{evento.codigo}/arbol/", evento.token_organizador
        r = self.client.get(arbol)
        self.assertContains(r, "Quiero donar")
        self.assertNotContains(r, "Volver a")
        for ruta, texto in ((f"/p/{yo.token}/", "Volver a mis donaciones"),
                            (f"/o/{panel}/", "Volver al panel")):
            self.client.get(ruta)
            for pagina in (arbol, f"/e/{evento.codigo}/"):
                r = self.client.get(pagina)
                self.assertContains(r, texto)
                self.assertContains(r, f'href="{ruta}"')
        # Quien solo recibe el arbol compartido no ve enlaces privados.
        self.assertNotContains(Client().get(arbol), yo.token)

    def test_mis_eventos_por_numero_solo_desde_whatsapp(self):
        uno = self.crear(nombre="Casa", participantes=[
            {"nombre": n, "whatsapp": "0991234567"}
            for n in ("Anthony", "Daniela", "Lorena")])
        self.crear(nombre="Oficina", participantes=[
            {"nombre": n, "whatsapp": w} for n, w in (
                ("Luis", "0990000001"), ("ANTHONY", "0991234567"),
                ("Eva", "0990000002"))])
        yo = uno.participantes.get(nombre="Anthony")

        def nombres():
            mis = self.client.get("/mis-eventos/").context["mis"]
            return sorted((t["evento"].nombre, t["yo"].nombre)
                          for d in mis["proximos"] for t in d["tarjetas"])

        # Tener el enlace, o inventar la firma, no abre los demas eventos.
        self.client.get(f"/p/{yo.token}/")
        self.client.get(f"/p/{yo.token}/?wa=inventada")
        self.assertEqual(nombres(), [("Casa", "Anthony")])
        ruta = self.enlace_whatsapp(yo)
        self.assertRedirects(self.client.get(ruta), f"/p/{yo.token}/")
        # Con el mismo telefono, pero sin los secretos de Daniela y Lorena.
        self.assertEqual(
            nombres(), [("Casa", "Anthony"), ("Oficina", "ANTHONY")])
        # Los mensajes enviados con la firma larga siguen sirviendo.
        vieja = f"/p/{yo.token}/?wa={MisEventosService.firma(yo)}"
        viejo = Client()
        self.assertRedirects(viejo.get(vieja), f"/p/{yo.token}/")
        self.assertEqual(
            viejo.get("/mis-eventos/").context["mis"]["total"], 2)
        # Si luego cambian el numero, ninguno de los dos prueba nada.
        self.client.post(
            f"/o/{uno.token_organizador}/contacto/{yo.id}/",
            {"pais": "593", "whatsapp": "0990000002"})
        otro = Client()
        self.assertEqual(otro.get(ruta).status_code, 404)
        otro.get(vieja)
        self.assertEqual(
            otro.get("/mis-eventos/").context["mis"]["total"], 1)

    def test_clave_para_crear(self):
        def crear():
            return self.client.post(
                "/crear/", json.dumps(datos_evento()), "application/json")

        def entrar(clave):
            return self.client.post(
                "/crear/clave/", {"clave": clave, "tipo": "donaciones"},
                follow=True)

        with override_settings(CLAVE_CREAR="pino-verde"):
            self.assertContains(self.client.get("/crear/"), 'name="clave"')
            self.assertEqual(crear().status_code, 403)
            for mala in ("", "otra", "Pino-Verde", "ñandú"):
                self.assertContains(entrar(mala), "Esa clave no es correcta")
            self.assertEqual(crear().status_code, 403)
            r = entrar(" pino-verde ")
            self.assertTemplateUsed(r, "web/crear.html")
            self.assertEqual(r.context["tipo"], "donaciones")
            self.assertEqual(crear().status_code, 201)
        with override_settings(CLAVE_CREAR="nueva"):
            self.assertEqual(crear().status_code, 403)
        self.assertEqual(Evento.objects.count(), 1)

    def test_borrar_evento(self):
        evento, otro = self.crear(), self.donaciones()
        yo = evento.participantes.first()
        Mensaje.objects.create(
            remitente=yo, destinatario=yo.amigo, texto="Hola")
        panel = f"/o/{evento.token_organizador}/"
        self.client.get(panel)
        self.client.get(f"/p/{yo.token}/")
        self.assertEqual(self.client.get(f"{panel}borrar/").status_code, 405)
        r = self.client.post(
            f"{panel}borrar/", {"codigo": otro.codigo}, follow=True)
        self.assertContains(r, "No se borró nada")
        # El enlace personal no sirve para borrar.
        r = self.client.post(
            f"/o/{yo.token}/borrar/", {"codigo": evento.codigo})
        self.assertEqual(r.status_code, 404)
        self.assertTrue(Evento.objects.filter(id=evento.id).exists())
        r = self.client.post(
            f"{panel}borrar/", {"codigo": evento.codigo.lower()}, follow=True)
        self.assertContains(r, "Borraste Navidad")
        self.assertEqual(r.context["mis"]["total"], 0)
        self.assertEqual(list(Evento.objects.all()), [otro])
        self.assertEqual(Mensaje.objects.count(), 0)
        self.assertFalse(
            Envio.objects.exclude(participante__evento=otro).exists())
        for ruta in (panel, f"/p/{yo.token}/", f"/e/{evento.codigo}/"):
            self.assertEqual(self.client.get(ruta).status_code, 404)

    def test_aviso_al_crear(self):
        with override_settings(ENVIOS_REALES=True), \
                patch(ENVIAR) as enviar:
            url = self.client.post(
                "/crear/", json.dumps(datos_evento()),
                "application/json").json()["url"]
        # Solo a quien organiza; las invitaciones esperan su boton.
        enviar.assert_called_once()
        numero, texto = enviar.call_args.args
        self.assertEqual(numero, "+593990000000")
        self.assertIn("Creaste *Navidad*", texto)
        self.assertIn(url, texto)
        self.assertNotIn("/p/", texto)
        r = self.client.get(url)
        self.assertContains(r, "Te enviamos el enlace de este panel")
        self.assertEqual(r.context["invitaciones"]["pendientes"], 0)

        # Si WhatsApp falla, el evento se crea igual y el panel lo dice.
        for falla, texto in (
                (ValueError("no"), "No pudimos enviarte"),
                (WhatsAppLimite(), "Enviándote el enlace")):
            with patch(ENVIAR, side_effect=falla):
                r = self.client.post(
                    "/crear/", json.dumps(datos_evento()), "application/json")
            self.assertEqual(r.status_code, 201)
            self.assertContains(self.client.get(r.json()["url"]), texto)

        # Al corregir el numero, el enlace del panel va al nuevo.
        evento = Evento.objects.get(token_organizador=r.json()["url"][3:-1])
        yo = evento.participantes.get(es_organizador=True)
        self.client.post(f"{r.json()['url']}contacto/{yo.id}/", {
            "pais": "593", "whatsapp": "0998887766"})
        self.assertEqual(Envio.objects.filter(
            participante=yo, tipo="creado", estado="pendiente").count(), 1)
