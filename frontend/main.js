import gsap from "gsap";
import { cargando, prepararCarga } from "./carga.js";
import { confirmar, escribir, formulario, mostrarParejas } from "./modal.js";
import { alCambiarLado, arbolTapado } from "./pantalla.js";
import { prepararTelefono } from "./telefono.js";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const pagina = document.body.dataset.pagina;
const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;
if (reducido) gsap.defaults({ duration: 0.01 });

prepararCarga();

const publicar = (url, datos = {}) => fetch(url, {
  method: "POST", keepalive: true,
  headers: { "X-CSRFToken": document.body.dataset.csrf },
  body: new URLSearchParams(datos),
});

async function crearArbol() {
  try {
    const { Arbol } = await import("./arbol.js");
    const arbol = new Arbol($("#escena"), $("#panel"), $("#rotulo"));
    arbol.entrar();
    return arbol;
  } catch (e) {
    console.warn("Sin escena 3D:", e);
    $("#escena").remove();
    return null;
  }
}

function avisar(texto, falla = false) {
  const p = document.createElement("p");
  p.className = `aviso ${falla ? "bg-baya" : "bg-pino"}`;
  p.textContent = texto;
  $("#avisos").append(p);
  mostrarAviso(p);
}
function mostrarAviso(p) {
  gsap.timeline().from(p, { y: 50, opacity: 0, duration: 0.5, ease: "back.out(1.6)" })
    .to(p, { opacity: 0, y: 20, duration: 0.3, delay: 6, onComplete: () => p.remove() });
}

function entrada(ambito = document) {
  if (reducido) return;
  const e = $$("[data-entra]", ambito);
  if (e.length) gsap.from(e, { opacity: 0, y: 18, duration: 0.6, stagger: 0.06, ease: "power2.out", clearProps: "all" });
}

const sinModal = () => avisar("No se pudo abrir. Revisa tu conexión.", true);

// Mensaje anonimo: un formulario normal que espera el si.
function confirmarMensaje() {
  const f = $("#form-mensaje");
  f?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const { para } = f.dataset;
    const texto = await escribir({ clave: "amigo", titulo: `Mensaje para ${para}`, etiqueta: "¿Qué le quieres decir?",
      ejemplo: "Una pista, una broma, un saludo", boton: "Enviar mensaje",
      pregunta: { titulo: `¿Enviar este mensaje a ${para}?`, detalle: "No sabrá que fuiste tú. Después no se puede borrar.", boton: "Sí, enviar" } }).catch(sinModal);
    if (!texto) return;
    f.elements.texto.value = texto;
    cargando("Enviando");
    f.submit();
  });
}

// La nota cae y se balancea desde el acebo que la sostiene.
function colgarNota(espera = 0) {
  const nota = $("[data-nota]");
  if (!nota || reducido) return;
  gsap.from(nota, { rotation: -16, transformOrigin: "50% -14px", duration: 2, delay: espera, ease: "elastic.out(1.1,.3)", clearProps: "transform" });
}

function amigo(arbol) {
  const panel = $("#panel"), cerrado = $("#cerrado"), abierto = $("#abierto");
  if (panel.dataset.visto) { entrada(); return colgarNota(0.2); }
  arbol?.ponerSorpresa();
  gsap.from(cerrado.children, { opacity: 0, y: 18, stagger: 0.08, duration: 0.6 });
  $("#abrir").addEventListener("click", (e) => {
    e.currentTarget.disabled = true;
    publicar(panel.dataset.urlVisto).catch(() => {});
    const tl = arbol ? arbol.abrirSorpresa() : gsap.timeline();
    panel.scrollTo({ top: 0, behavior: reducido ? "auto" : "smooth" });
    tl.to(cerrado, { opacity: 0, y: -12, duration: 0.4 }, 0.2);
    tl.add(() => {
      const antes = panel.getBoundingClientRect().top;
      cerrado.hidden = true;
      abierto.hidden = false;
      const ahora = panel.getBoundingClientRect().top;
      if (antes - ahora > 1 && !reducido) {
        gsap.from(panel, { y: antes - ahora, duration: 0.8, ease: "power2.inOut", clearProps: "transform" });
        arbol?.acompanar(antes, ahora, 0.8);
      } else arbol?.ajustar();
      const nombre = $("#nombre-amigo");
      nombre.tabIndex = -1;
      nombre.focus({ preventScroll: true });
      if (reducido) return;
      gsap.from(nombre, { scale: 0.4, rotation: -5, opacity: 0, transformOrigin: "left center", duration: 1.1, ease: "elastic.out(1,.55)" });
      gsap.from($$("[data-entra]", abierto).slice(1), { opacity: 0, y: 24, duration: 0.6, delay: 0.7, stagger: 0.08 });
      colgarNota(0.8);
    }, tl.labels.nombre ?? 0.7);
    tl.add(() => panel.classList.remove("con-arbol"));
  });
}

function donar() {
  entrada();
  const plano = (t) => t.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "").trim();
  const producto = $("#producto"), aviso = $("#repetido"), cantidad = $("#cantidad"), total = $("#total-traer");
  if (!producto) return; // ya le toco uno en el reparto
  const lista = $$("[data-producto]").map((e) => ({ nombre: e.dataset.producto, total: e.dataset.total, clave: plano(e.dataset.producto) }));
  producto.addEventListener("input", () => {
    const t = plano(producto.value).replace(/e?s$/, "");
    const igual = t.length > 2 && lista.find((p) => p.clave.includes(t) || t.includes(p.clave));
    aviso.hidden = !igual;
    if (igual) aviso.textContent = `Ya hay ${igual.total} de ${igual.nombre}. Puedes sumar más o elegir otra cosa.`;
  });
  if (total) {
    const n = Number(producto.form.dataset.numero);
    const pintar = () => {
      const c = parseInt(cantidad.value, 10);
      total.textContent = c > 0 ? `Vas a traer ${c * n} en total: ${c} para cada una de las ${n} donaciones.` : "";
    };
    cantidad.addEventListener("input", pintar);
    pintar();
  }
}

function organizador() {
  entrada();
  const secciones = $$("[data-envio]");
  const esperar = (s) => new Promise((r) => setTimeout(r, s * 1000));
  const alSalir = (e) => e.preventDefault();

  // El aviso con el enlace del panel sale solo si no alcanzo al crear.
  const creado = $("#aviso-creado");
  (async () => {
    if (!Number(creado?.dataset.pendientes)) return;
    for (let i = 0; i < 20; i++) {
      const r = await publicar(creado.dataset.url, { tipo: "creado" });
      if (!r.ok) return;
      const d = await r.json();
      if (d.estado === "error") { creado.textContent = "No pudimos enviarte el enlace de este panel por WhatsApp. Guárdalo o revisa tu número en la lista de participantes."; return; }
      if (d.estado === "listo") { creado.textContent = "Te enviamos el enlace de este panel por WhatsApp."; return; }
      if (d.estado !== "enviado") await esperar(d.segundos || 10);
    }
  })().catch(() => {});

  // Envia todo lo pendiente de una seccion. `antes` deja listo lo que va a salir.
  async function despachar(seccion, antes) {
    const { envio: tipo, url } = seccion.dataset;
    const botones = secciones.flatMap((s) => $$("button", s));
    const caja = $("[data-progreso]", seccion), texto = $("[data-texto]", caja);
    botones.forEach((b) => { b.disabled = true; });
    try {
      const nuevos = antes ? await antes() : 0;
      const total = Number(seccion.dataset.pendientes) + nuevos;
      let fallas = 0, minutos = 0;
      seccion.dataset.pendientes = total;
      caja.hidden = false;
      texto.textContent = `Enviando a ${total} ${total === 1 ? "persona" : "personas"}. Salen de a poco, para que WhatsApp no bloquee el número. No cierres esta página.`;
      addEventListener("beforeunload", alSalir);
      for (;;) {
        const r = await publicar(url, { tipo });
        if (!r.ok) throw new Error();
        const d = await r.json();
        if (d.estado === "error") fallas++;
        minutos = d.minutos ?? minutos;
        const hechos = Math.max(0, total - d.progreso.pendientes);
        seccion.dataset.pendientes = d.progreso.pendientes;
        texto.textContent = `${hechos} de ${total}${fallas ? `, ${fallas} no ${fallas === 1 ? "salió" : "salieron"}` : ""}.${minutos ? ` ${minutos === 1 ? "Falta cerca de 1 minuto" : `Faltan unos ${minutos} minutos`}.` : ""} No cierres esta página.`;
        gsap.to($("[data-barra]", caja), { width: `${(hechos / (total || 1)) * 100}%`, duration: 0.5, ease: "power2.out" });
        if (d.estado === "listo") break;
        if (d.estado === "espera") await esperar(d.segundos);
        if (d.estado === "pendiente") await esperar(10); // WaSender pidio una pausa
      }
      await esperar(0.6);
      removeEventListener("beforeunload", alSalir);
      cargando();
      location.reload();
    } catch (e) {
      removeEventListener("beforeunload", alSalir);
      botones.forEach((b) => { b.disabled = false; });
      if (e.message) return avisar(e.message, true);
      texto.textContent = "Se cortó el envío. Actualiza la página para seguir donde quedó.";
      avisar("Se cortó el envío. Revisa tu conexión.", true);
    }
  }
  const pedir = async (url, datos) => {
    const r = await publicar(url, datos).catch(() => null);
    const d = await r?.json().catch(() => null);
    if (!r?.ok) throw new Error(d?.error || "No se pudo enviar. Revisa tu conexión.");
    return d.por_enviar;
  };
  const personas = (n) => `${n} ${n === 1 ? "persona" : "personas"}`;
  const preguntar = (seccion, n) => seccion.dataset.envio === "invitacion"
    ? { titulo: n === 1 ? "¿Enviar la invitación?" : `¿Enviar ${n} invitaciones?`,
      detalle: `Le llegará un WhatsApp a ${personas(n)} con su enlace privado. No se puede deshacer.`, boton: "Sí, enviar" }
    : { titulo: "¿Seguir con el mensaje?",
      detalle: `Le llegará por WhatsApp a ${personas(n)}. No se puede deshacer.`, boton: "Sí, enviar" };
  for (const s of secciones) {
    const { urlReintentar, envio: tipo, pendientes, errores } = s.dataset;
    $("[data-enviar]", s)?.addEventListener("click", async () => {
      if (await confirmar(preguntar(s, Number(pendientes))).catch(sinModal)) despachar(s);
    });
    // Reintentar tambien manda lo que siga pendiente.
    $("[data-reintentar]", s)?.addEventListener("click", async () => {
      if (await confirmar(preguntar(s, Number(errores) + Number(pendientes))).catch(sinModal)) despachar(s, () => pedir(urlReintentar, { tipo }));
    });
  }
  $("#escribir-aviso").addEventListener("click", async (e) => {
    const b = e.currentTarget;
    const texto = await escribir({ clave: "todos", titulo: "Mensaje a todos", etiqueta: "¿Qué les quieres decir?",
      ejemplo: "No olviden los bocaditos y un juego por familia", boton: "Enviar a todos",
      pregunta: { titulo: "¿Enviar este mensaje a todos?", boton: "Sí, enviar a todos",
        detalle: `Le llegará por WhatsApp a ${personas(Number(b.dataset.personas))}. No se puede deshacer.` } }).catch(sinModal);
    if (texto) despachar(b.closest("[data-envio]"), () => pedir(b.dataset.url, { texto }));
  });
  $("#sortear")?.addEventListener("click", async (e) => {
    const b = e.currentTarget;
    if (await confirmar({ titulo: "¿Generar los emparejamientos?", boton: "Sí, generar y enviar",
      detalle: `Se sortea entre ${personas(Number(b.dataset.personas))} y cada una recibe su enlace por WhatsApp. Después ya no podrás agregar ni quitar a nadie.` }).catch(sinModal)) {
      despachar(b.closest("[data-envio]"), () => pedir(b.dataset.url));
    }
  });
  $("#agregar")?.addEventListener("click", (e) => formulario({
    plantilla: e.currentTarget.nextElementSibling, titulo: "Agregar persona", boton: "Agregar",
    preparar: (f) => $$("[data-telefono]", f).forEach(prepararTelefono),
  }).catch(sinModal));
  $$("[data-exclusiones]").forEach((b) => b.addEventListener("click", () => {
    const { exclusiones, id, nombre, excluidos } = b.dataset, marcados = excluidos.split(",");
    formulario({
      plantilla: $("#plantilla-exclusiones"), titulo: `Exclusiones de ${nombre}`, boton: "Guardar",
      preparar: (f) => {
        f.action = exclusiones;
        $("p", f).textContent = `Marca a quién no le puede regalar ${nombre}.`;
        for (const c of $$("[name=excluido]", f)) {
          c.checked = marcados.includes(c.value);
          c.parentElement.hidden = c.value === id;
        }
      },
    }).catch(sinModal);
  }));
  $$("[data-quitar]").forEach((f) => f.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!await confirmar({ titulo: `¿Quitar a ${f.dataset.quitar}?`, detalle: "Sale de la lista y pierde las ideas de regalo que haya puesto.", boton: "Sí, quitar" }).catch(sinModal)) return;
    cargando();
    f.submit();
  }));
  $("#emparejar")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.currentTarget;
    if (!await confirmar({ titulo: "¿Emparejar el reparto?", boton: "Sí, emparejar",
      detalle: "Algunas personas dejarán de llevar un producto que ya tenían asignado. No les avisamos: puedes contarles con un mensaje a todos." }).catch(sinModal)) return;
    cargando();
    f.submit();
  });
  $("#ver-parejas")?.addEventListener("click", async (e) => {
    const b = e.currentTarget;
    try {
      if (!await confirmar({ titulo: "¿Ver todas las parejas?", boton: "Sí, ver",
        detalle: "juega" in b.dataset ? "Tú también participas: vas a saber quién te regala a ti." : "Vas a saber quién le regala a cada persona." })) return;
      b.disabled = true;
      const r = await publicar(b.dataset.url);
      if (!r.ok) throw new Error();
      await mostrarParejas((await r.json()).parejas);
    } catch { avisar("No se pudieron ver las parejas. Revisa tu conexión.", true); }
    finally { b.disabled = false; }
  });
  $$("[data-contacto]").forEach((b) => b.addEventListener("click", () => formulario({
    plantilla: b.nextElementSibling, titulo: `WhatsApp de ${b.dataset.contacto}`, boton: "Guardar",
    preparar: (f) => $$("[data-telefono]", f).forEach(prepararTelefono),
  }).catch(sinModal)));
  $$("[data-recibida]").forEach((c) => c.addEventListener("change", async () => {
    try {
      const r = await publicar(c.dataset.recibida, { recibida: c.checked ? "1" : "0" });
      if (!r.ok) throw new Error(r.status);
    } catch { c.checked = !c.checked; avisar("No se guardó la marca. Intenta otra vez.", true); }
  }));
}

async function copiar(texto, copiado) {
  try { await navigator.clipboard.writeText(texto); avisar(copiado || "Enlace copiado"); }
  catch {
    if (copiado) return avisar("No se pudo copiar. Descarga el CSV.", true);
    avisar(`No se pudo copiar. Este es el enlace: ${texto}`, true);
  }
}

function enlaces() {
  $$("[data-copiar]").forEach((b) => b.addEventListener("click", () => copiar(b.dataset.copiar, b.dataset.copiado)));
  $$("[data-compartir]").forEach((b) => b.addEventListener("click", async () => {
    const { compartir: url, titulo: title } = b.dataset;
    // En el telefono abre el menu del sistema; en escritorio copia el enlace.
    if (!navigator.share || !matchMedia("(pointer: coarse)").matches) return copiar(url);
    try { await navigator.share({ title, url }); }
    catch (e) { if (e.name !== "AbortError") copiar(url); }
  }));
}

// Cuenta regresiva hasta el dia del evento.
function contador() {
  const caja = $("#contador"), cuenta = $("[data-cuenta]", caja), hoy = $("[data-hoy]", caja), pasado = $("[data-pasado]", caja);
  const empieza = Date.parse(caja.dataset.empieza), termina = Date.parse(caja.dataset.termina);
  let vivo = false;
  const pintar = () => {
    const ahora = Date.now(), falta = Math.ceil((empieza - ahora) / 1000);
    const esHoy = falta <= 0 && ahora < termina;
    cuenta.hidden = falta <= 0;
    pasado.hidden = falta > 0 || esHoy;
    if (esHoy && hoy.hidden) {
      hoy.hidden = false;
      // Si llega con la pagina abierta, entra con fuerza.
      if (vivo && !reducido) gsap.from(hoy, { scale: 0.2, rotation: -8, opacity: 0, transformOrigin: "left center", duration: 1.3, ease: "elastic.out(1,.5)" });
    } else if (!esHoy) hoy.hidden = true;
    if (falta > 0) {
      const partes = { d: Math.floor(falta / 86400), h: Math.floor(falta / 3600) % 24, m: Math.floor(falta / 60) % 60, s: falta % 60 };
      for (const [k, v] of Object.entries(partes)) {
        const e = $(`[data-t="${k}"]`, caja), texto = k === "d" ? String(v) : String(v).padStart(2, "0");
        if (e.textContent === texto) continue;
        e.textContent = texto;
        if (vivo && !reducido) gsap.fromTo(e, { yPercent: -55, opacity: 0 }, { yPercent: 0, opacity: 1, duration: 0.35, ease: "back.out(1.8)", overwrite: true });
      }
    }
    vivo = true;
    // Alineado al segundo del reloj, sin acumular retraso.
    if (ahora < termina) setTimeout(pintar, 1000 - (Date.now() % 1000));
  };
  pintar();
}

// Vista publica: refresca los regalos sin recargar la pagina.
function vistaArbol(arbol, regalos) {
  const panel = $("#panel"), lista = $("#lista-regalos"), ayuda = $("#ayuda-arbol");
  const pintar = (items) => {
    ayuda.textContent = ayuda.dataset.lleno;
    ayuda.hidden = !items.length;
    lista.hidden = !items.length;
    $("ul", lista).replaceChildren(...items.map((r) => {
      const li = document.createElement("li"), b = document.createElement("button");
      b.type = "button";
      b.className = "w-full break-words rounded-2xl px-4 py-2 text-left hover:bg-escarcha";
      const t = document.createElement("span"), d = document.createElement("span");
      t.className = "block font-semibold"; t.textContent = r.titulo;
      d.className = "block text-[0.95rem] text-tenue"; d.textContent = r.detalle;
      b.append(t, d);
      b.addEventListener("click", () => { lista.open = false; arbol?.elegirRegalo(r.id); });
      li.append(b);
      return li;
    }));
  };
  pintar(regalos);
  arbol?.ajustar();
  let previo = JSON.stringify(regalos);
  setInterval(async () => {
    if (document.hidden) return;
    try {
      const r = await fetch(panel.dataset.url);
      if (!r.ok) return;
      const d = await r.json(), texto = JSON.stringify(d.regalos);
      if (texto === previo) return;
      previo = texto;
      $("#resumen").textContent = d.resumen;
      pintar(d.regalos);
      arbol?.ponerRegalos(d.regalos);
    } catch { /* sin conexion: se intenta en la proxima vuelta */ }
  }, 12000);
}

async function iniciar() {
  $$("[data-telefono]").forEach(prepararTelefono);
  enlaces();
  $("[data-volver]")?.addEventListener("click", () => {
    // Vuelve a la pagina del formulario y la pide de nuevo, sin reenviar nada.
    cargando();
    const antes = document.referrer;
    if (antes.startsWith(`${location.origin}/`) && antes !== location.href) location.href = antes;
    else location.replace(location.pathname);
  });
  $$("#avisos .aviso").forEach(mostrarAviso);
  // La interfaz no espera al arbol salvo donde lo necesita.
  if (pagina === "donar") donar();
  else if (pagina === "organizador") organizador();
  else if (pagina !== "amigo" && pagina !== "crear") entrada();

  if (pagina === "arbol") contador();
  confirmarMensaje();

  const tapado = arbolTapado($("#panel"));
  const arbol = tapado ? null : await crearArbol();
  const ponerArbol = pagina === "crear" ? (await import("./asistente.js")).iniciarAsistente(arbol) : null;
  if (pagina === "amigo") amigo(arbol);
  const datos = $("#datos-escena");
  if (pagina === "arbol") vistaArbol(arbol, JSON.parse(datos.textContent).regalos);
  if (arbol) decorar(arbol);
  else if (tapado) alCambiarLado(async () => {
    const nuevo = await crearArbol();
    if (!nuevo) return;
    ponerArbol?.(nuevo);
    decorar(nuevo);
  });
}

function decorar(arbol) {
  const datos = $("#datos-escena");
  if (datos) {
    const { adornos, regalos } = JSON.parse(datos.textContent);
    adornos.forEach((n, i) => gsap.delayedCall(0.7 + i * 0.05, () => arbol.ponerAdorno(n)));
    arbol.ponerRegalos(regalos);
  } else if (pagina === "error") {
    const codigo = $("#panel").dataset.error;
    for (let i = 0; i < 24; i++) gsap.delayedCall(0.6 + i * 0.03, () => arbol.ponerAdorno());
    if (codigo === "404") arbol.regaloVacio();
    if (codigo === "500") arbol.apagarLuces();
  } else if (pagina !== "crear") {
    for (let i = 0; i < 38; i++) gsap.delayedCall(0.7 + i * 0.04, () => arbol.ponerAdorno());
    arbol.ponerRegalos([0, 1, 2, 3, 4].map((id) => ({ id, titulo: "" })));
  }
}
iniciar();
