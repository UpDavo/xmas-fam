import { cargando, listo } from "./carga.js";
import { confirmar } from "./modal.js";
import gsap from "gsap";
import { borrarBorrador, guardarBorrador, leerBorrador } from "./borrador.js";
import { crearSelector } from "./selector.js";
import { leerTelefono, ponerTelefono, prepararTelefono, revisarTelefono } from "./telefono.js";

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const MAXIMO = 60, MAXIMO_PRODUCTOS = 60;
const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;

// Una persona por linea: nombre y numero en cualquier orden, con o sin comas.
export function leerLista(texto) {
  const personas = [], sinNumero = [];
  for (const linea of texto.split(/\r?\n/)) {
    // "Organiza" al final lo pone la lista que se copia o descarga del panel.
    const rol = /[,;\t]\s*organiza\s*$/i;
    const sinComillas = linea.replace(/"/g, ""), organiza = rol.test(sinComillas);
    const limpia = sinComillas.replace(rol, "").replace(/\S+@\S+/g, " ").replace(/^\s*'(?=[=+@-])/, "");
    // Si hay un numero con +, es ese: el nombre tambien puede llevar cifras.
    const numero = limpia.match(/\+\d[\d\s().-]{2,}\d/)?.[0] ?? limpia.match(/\+?\d[\d\s().-]{2,}\d/)?.[0];
    if (!numero) {
      const resto = limpia.trim();
      if (resto && !/nombre|whatsapp|tel[eé]fono|celular/i.test(resto)) sinNumero.push(resto);
      continue;
    }
    const nombre = limpia.replace(numero, " ").replace(/[,;:\t<>+]+/g, " ").replace(/\s+/g, " ").trim();
    personas.push({ nombre: nombre.slice(0, 60), whatsapp: numero.trim(), organiza });
  }
  return { personas, sinNumero };
}

// La misma regla que clave_producto, en donacion_service.py.
const claveProducto = (t) => t.toLowerCase().normalize("NFKD").replace(/\p{M}/gu, "").split(/\s+/).filter(Boolean)
  .map((p) => (p.length > 4 && /[lnr]es$/.test(p) ? p.slice(0, -2) : p.length > 3 && p.endsWith("s") ? p.slice(0, -1) : p)).join(" ");

// Una lista pegada: un producto por linea, o todos en una sola con comas. Quita viñetas y numeracion.
export function leerProductos(texto) {
  const lineas = texto.split(/\r?\n/).filter((l) => l.trim());
  // La coma de "1,5 litros" no separa.
  const partes = lineas.length === 1 ? lineas[0].split(/;|,(?!\d)/) : lineas;
  return partes.map((l) => l.replace(/^\s*(?:[-*•·]|\d+[.)](?=\s))\s*/, "").replace(/\s+/g, " ").trim()).filter(Boolean);
}

export function iniciarAsistente(arbol) {
  const form = $("#asistente"), cajaError = $("#error"), siguiente = $("#siguiente"), atras = $("#atras");
  const personas = $("#personas"), plantilla = $("#plantilla-persona");
  const exclusiones = new Map(); // fila -> Set de filas que no le pueden tocar
  let pantalla = "participantes", enviando = false;
  // Hasta que la persona decida que hacer con el borrador no se escribe encima.
  let guardar = false, espera = 0;

  const tipo = () => form.elements.tipo.value;
  const esAmigo = () => tipo() === "amigo";
  const pantallas = () => esAmigo()
    ? ["participantes", "exclusiones", "fiesta", "revisar"] : ["participantes", "fiesta", "productos", "revisar"];
  const pasoDe = { participantes: 1, exclusiones: 1, fiesta: 2, productos: 2, revisar: 3 };

  const filas = () => $$(".persona");
  const telefono = (fila) => $("[data-telefono]", fila);
  const datos = (fila) => ({
    nombre: $('[data-c="nombre"]', fila).value.trim(), whatsapp: leerTelefono(telefono(fila)).completo });
  const vacia = (d) => !d.nombre && !d.whatsapp;
  const llenas = () => filas().filter((f, i) => i === 0 || !vacia(datos(f)));

  function nuevaFila(valores, animar = true) {
    const fila = plantilla.content.firstElementChild.cloneNode(true);
    prepararTelefono(telefono(fila));
    if (valores) {
      $('[data-c="nombre"]', fila).value = valores.nombre;
      ponerTelefono(telefono(fila), valores.whatsapp);
    }
    if (animar) gsap.from(fila, { opacity: 0, y: -14, duration: 0.35, ease: "power2.out", clearProps: "all" });
    return fila;
  }

  const yo = nuevaFila(null, false);
  yo.classList.add("mt-3");
  $("[data-quitar]", yo).remove();
  $("#organizador").append(yo);
  personas.append(nuevaFila(null, false), nuevaFila(null, false));

  const adornar = () => arbol?.adornar(llenas().map((f) => datos(f).nombre).filter(Boolean));

  // Compartir telefono se permite; solo se avisa lo que implica.
  function avisarRepetidos() {
    const grupos = new Map();
    for (const f of llenas()) {
      if (leerTelefono(telefono(f)).error) continue;
      const d = datos(f);
      grupos.set(d.whatsapp, [...(grupos.get(d.whatsapp) || []), d.nombre || "Alguien sin nombre"]);
    }
    const y = new Intl.ListFormat("es", { type: "conjunction" });
    const lineas = [...grupos].filter(([, n]) => n.length > 1).map(([w, n]) => `${y.format(n)} comparten el ${w}.`);
    const texto = !lineas.length ? "" : `${lineas.join(" ")} Puedes seguir, pero ${esAmigo()
      ? "quien tenga ese teléfono recibirá los enlaces de todos y podría ver sus amigos secretos."
      : "ese teléfono recibirá los enlaces de todos."}`;
    for (const nota of $$("[data-repetidos]")) {
      const nueva = nota.hidden && texto;
      if (nota.textContent !== texto) nota.textContent = texto;
      nota.hidden = !texto;
      if (nueva && !reducido) gsap.fromTo(nota, { opacity: 0, y: -8 }, { opacity: 1, y: 0, duration: 0.35, ease: "power2.out", clearProps: "all" });
    }
  }

  function pintarTipo() {
    $("#ayuda-tipo").textContent = esAmigo()
      ? "Necesitas al menos 3 personas, cada una con su WhatsApp."
      : "Invita a quien ya sepas que va a donar. Los demás se registran luego con el código del evento.";
    $("#ayuda-organizador").textContent = esAmigo() ? "También participas en el sorteo." : "También puedes donar.";
    $$("[data-solo-amigo]").forEach((e) => { e.hidden = !esAmigo(); });
    $$("[data-solo-donaciones]").forEach((e) => { e.hidden = esAmigo(); });
  }
  // El borde que avanza llega antes que el de atras, asi la pildora se estira.
  function cambiarTipo() {
    const sentido = esAmigo() ? -1 : 1;
    const destino = esAmigo() ? { left: "0%", right: "50%" } : { left: "50%", right: "0%" };
    const textos = ["#ayuda-tipo", "#ayuda-organizador"];
    gsap.killTweensOf(["#pildora", ...textos]);
    if (reducido) {
      gsap.set("#pildora", destino);
      gsap.set(textos, { clearProps: "all" });
      return pintarTipo();
    }
    const [delante, detras] = sentido > 0 ? ["right", "left"] : ["left", "right"];
    gsap.to("#pildora", { [delante]: destino[delante], duration: 0.28, ease: "power3.out" });
    gsap.to("#pildora", { [detras]: destino[detras], duration: 0.6, delay: 0.06, ease: "back.out(1.5)" });
    gsap.to(textos, {
      opacity: 0, x: -14 * sentido, duration: 0.14, ease: "power2.in",
      onComplete() {
        pintarTipo();
        gsap.fromTo(textos, { opacity: 0, x: 18 * sentido },
          { opacity: 1, x: 0, duration: 0.4, stagger: 0.06, ease: "power3.out", clearProps: "all" });
      },
    });
    arbol?.impulsar(sentido);
  }
  function pintarNumero() {
    const n = Number(form.elements.numero_donaciones.value) || 1;
    $("#ayuda-numero").textContent = n > 1
      ? `Lo que ponga cada persona se multiplica por ${n}. Si alguien dona 1 aceite, traerá ${n}.`
      : "Si son varias iguales, lo que ponga cada persona se multiplica por ese número.";
  }

  const seReparte = () => !esAmigo() && form.elements.reparto.value === "asignado";
  let productos = [];

  function pintarProductos() {
    $("#lista-productos").replaceChildren(...productos.map((p) => {
      const li = $("#plantilla-producto").content.firstElementChild.cloneNode(true), quitar = $("button", li);
      $("span", li).textContent = p;
      quitar.setAttribute("aria-label", `Quitar ${p}`);
      quitar.addEventListener("click", () => {
        productos = productos.filter((o) => o !== p);
        pintarProductos();
        anotar();
        $("#producto-nuevo").focus();
      });
      return li;
    }));
    pintarReparto();
  }

  // Devuelve lo que no se pudo añadir, para avisar.
  function sumarProductos(nuevos) {
    const claves = new Set(productos.map(claveProducto)), repetidos = [], largos = [], sobran = [];
    for (const p of nuevos) {
      const clave = claveProducto(p);
      if (claves.has(clave)) repetidos.push(p);
      else if (p.length > 80) largos.push(`${p.slice(0, 30)}…`);
      else if (productos.length >= MAXIMO_PRODUCTOS) sobran.push(p);
      else { claves.add(clave); productos.push(p); }
    }
    pintarProductos();
    anotar();
    return [
      repetidos.length && `Ya ${repetidos.length === 1 ? "estaba" : "estaban"} en la lista: ${repetidos.join(", ")}.`,
      largos.length && `Pasan de 80 caracteres: ${largos.join(", ")}.`,
      sobran.length && `El máximo es ${MAXIMO_PRODUCTOS} productos. No entraron: ${sobran.join(", ")}.`,
    ].filter(Boolean).join(" ");
  }
  // Lo escrito y sin añadir tambien cuenta al seguir.
  function sumarEscrito() {
    const uno = $("#producto-nuevo"), varios = $("#productos-texto");
    const nuevos = [uno.value.replace(/\s+/g, " ").trim(), ...leerProductos(varios.value)].filter(Boolean);
    uno.value = varios.value = "";
    return nuevos.length ? sumarProductos(nuevos) : "";
  }

  function pintarReparto() {
    const reparte = seReparte(), n = productos.length, gente = llenas().length;
    const iguales = Number(form.elements.numero_donaciones.value) || 1;
    $("#ayuda-reparto").textContent = reparte
      ? "Añade los productos y al crear el evento repartimos los productos al azar, sin repetir. Los regalos aparecen de una vez bajo el árbol."
      : "Cada persona entra con su enlace y pone el producto y la cantidad que quiera.";
    $("#caja-productos").hidden = !reparte;
    const cada = Math.floor(n / gente), sobran = n % gente;
    const personas = (c) => `${c} ${c === 1 ? "persona" : "personas"}`;
    const partes = !n ? [] : [`${n} ${n === 1 ? "producto" : "productos"} para ${personas(gente)}.`,
      !cada ? `${personas(gente - sobran)} ${gente - sobran === 1 ? "queda" : "quedan"} sin producto y ${gente - sobran === 1 ? "podrá" : "podrán"} elegir otra cosa.`
        : !sobran ? (gente > 1 ? `A cada una le ${cada === 1 ? "toca" : "tocan"} ${cada}.` : "")
          : `A cada una le ${cada === 1 ? "toca" : "tocan"} ${cada}, y ${sobran === 1 ? "una lleva" : `${sobran} llevan`} uno más.`,
      iguales > 1 ? `De cada producto se llevan ${iguales}, uno por donación.` : ""];
    const texto = partes.filter(Boolean).join(" "), cuenta = $("#cuenta-productos");
    if (cuenta.textContent !== texto) cuenta.textContent = texto;
  }

  function error(texto) {
    cajaError.textContent = texto || "";
    cajaError.hidden = !texto;
    if (texto) {
      gsap.fromTo(cajaError, { x: -8 }, { x: 0, duration: 0.5, ease: "elastic.out(1,.3)" });
      cajaError.scrollIntoView({ block: "center", behavior: "smooth" });
    }
  }

  function pintarExclusiones() {
    const caja = $("#exclusiones"), lista = llenas();
    // Si alguien salio de la lista, sus exclusiones tambien.
    for (const [f, s] of exclusiones) {
      if (!lista.includes(f)) exclusiones.delete(f);
      else for (const o of s) if (!lista.includes(o)) s.delete(o);
    }
    const personas = lista.map((fila) => ({ valor: fila, ...datos(fila) }));
    const repetido = (n) => personas.filter((p) => p.nombre.toLowerCase() === n.toLowerCase()).length > 1;
    const opciones = personas.map((p) => ({
      valor: p.valor, texto: p.nombre,
      // Dos personas con el mismo nombre se distinguen por el numero.
      detalle: repetido(p.nombre) ? `termina en ${p.whatsapp.slice(-4)}` : "",
    }));
    const limpiar = $("#limpiar");
    const pintarLimpiar = () => { limpiar.hidden = ![...exclusiones.values()].some((e) => e.size); };
    caja.replaceChildren(...opciones.map((yo) => {
      if (!exclusiones.has(yo.valor)) exclusiones.set(yo.valor, new Set());
      const bloque = document.createElement("div"), h = document.createElement("h2");
      bloque.className = "grid items-center gap-x-4 gap-y-1.5 py-3 @lg:grid-cols-[10rem_1fr]";
      h.className = "break-words font-semibold";
      h.textContent = yo.detalle ? `${yo.texto} (${yo.detalle})` : yo.texto;
      bloque.append(h, crearSelector({
        opciones: opciones.filter((o) => o !== yo), elegidos: exclusiones.get(yo.valor),
        etiqueta: `Quién no le puede tocar a ${yo.texto}`, vacio: "Le puede tocar cualquiera",
        alCambiar() { pintarLimpiar(); anotar(); },
      }));
      return bloque;
    }));
    pintarLimpiar();
  }

  const CAMPOS = ["nombre", "fecha", "monto", "lugar", "descripcion", "numero_donaciones", "reparto"];

  function guardarYa() {
    clearTimeout(espera);
    if (!guardar) return;
    const lista = llenas(), campos = Object.fromEntries(CAMPOS.map((c) => [c, form.elements[c].value]));
    const hayAlgo = productos.length || lista.some((f) => !vacia(datos(f)))
      || CAMPOS.some((c) => !["numero_donaciones", "reparto"].includes(c) && campos[c].trim());
    if (!hayAlgo) return borrarBorrador();
    const pares = [];
    for (const [f, s] of exclusiones) for (const o of s) {
      const par = [lista.indexOf(f), lista.indexOf(o)];
      if (!par.includes(-1)) pares.push(par);
    }
    guardarBorrador({
      pantalla, tipo: tipo(), campos, productos, exclusiones: pares,
      personas: lista.map((f) => ({
        nombre: $('[data-c="nombre"]', f).value,
        pais: $("select", f).value, numero: $("[data-telefono] input", f).value })),
    });
  }
  function anotar() {
    clearTimeout(espera);
    espera = setTimeout(guardarYa, 250);
  }

  function retomar(b) {
    form.elements.tipo.value = b.tipo;
    gsap.set("#pildora", esAmigo() ? { left: "0%", right: "50%" } : { left: "50%", right: "0%" });
    for (const c of CAMPOS) form.elements[c].value = b.campos[c] ?? "";
    const llenar = (fila, p) => {
      $('[data-c="nombre"]', fila).value = p.nombre;
      $("select", fila).value = p.pais;
      ponerTelefono(telefono(fila), p.numero);
      return fila;
    };
    const [organiza, ...otras] = b.personas;
    llenar(yo, organiza);
    const nuevas = otras.map((p) => llenar(nuevaFila(null, false), p));
    while (nuevas.length < 2) nuevas.push(nuevaFila(null, false));
    personas.replaceChildren(...nuevas);
    const lista = [yo, ...nuevas];
    for (const [a, o] of b.exclusiones) {
      if (!exclusiones.has(lista[a])) exclusiones.set(lista[a], new Set());
      exclusiones.get(lista[a]).add(lista[o]);
    }
    productos = b.productos ?? [];
    pintarProductos();
    pintarTipo();
    pintarNumero();
    avisarRepetidos();
    adornar();
    // Si algo dejo de ser valido (una fecha que ya paso), vuelve a ese paso.
    let destino = pantallas()[0];
    for (const p of pantallas()) {
      destino = pantalla = p;
      if (p === b.pantalla || validar()) break;
    }
    mostrar(destino);
  }

  async function preguntar(b) {
    const n = b.personas.filter((p) => p.nombre || p.numero).length;
    const cuando = new Date(b.guardado), hoy = cuando.toDateString() === new Date().toDateString();
    const hora = cuando.toLocaleTimeString("es", { hour: "2-digit", minute: "2-digit" });
    const dia = hoy ? "hoy" : `el ${cuando.toLocaleDateString("es", { day: "numeric", month: "long" })}`;
    const que = b.tipo === "amigo" ? "un amigo secreto" : "un evento de donaciones";
    const detalle = `Dejaste sin terminar ${b.campos.nombre.trim() ? `"${b.campos.nombre.trim()}", ` : ""}${que} con ${n} ${n === 1 ? "persona" : "personas"}. Se guardó en este dispositivo ${dia} a las ${hora}.`;
    // Solo el boton descarta. Escape, o que el modal no cargue, no pierden nada.
    let descartar = false;
    await confirmar({
      titulo: "¿Seguimos donde quedaste?", detalle, boton: "Continuar", cancelButtonText: "Empezar de nuevo",
      focusCancel: false, allowOutsideClick: false,
    }, (r) => { descartar = r.dismiss === "cancel"; }).catch(() => {});
    guardar = true;
    if (!descartar) return retomar(b);
    borrarBorrador();
    $('[data-c="nombre"]', yo).focus();
  }

  function resumen() {
    const v = (n) => form.elements[n].value.trim();
    $("#r-nombre").textContent = v("nombre");
    const [a, m, d] = v("fecha").split("-").map(Number);
    const pares = [["Fecha", new Date(a, m - 1, d).toLocaleDateString("es", { day: "numeric", month: "long", year: "numeric" })], ["Lugar", v("lugar")]];
    if (esAmigo()) { if (v("monto")) pares.push(["Monto a gastar", v("monto")]); }
    else pares.push(["Donaciones por armar", v("numero_donaciones")],
      ["Productos", seReparte() ? `Se reparten: ${productos.join(", ")}` : "Cada quien elige"]);
    pares.push(["Personas", String(llenas().length)]);
    $("#r-datos").replaceChildren(...pares.map(([k, t]) => {
      const div = document.createElement("div"), dt = document.createElement("dt"), dd = document.createElement("dd");
      dt.className = "dato"; dt.textContent = k; dd.className = "break-words"; dd.textContent = t;
      div.append(dt, dd);
      return div;
    }));
    $("#r-descripcion").textContent = v("descripcion");
    $("#r-personas").replaceChildren(...llenas().map((f) => {
      const li = document.createElement("li");
      li.className = "rounded-full bg-nieve px-4 py-1.5"; li.textContent = datos(f).nombre;
      return li;
    }));
  }

  function validar() {
    if (pantalla === "participantes") {
      const filasLlenas = llenas(), lista = filasLlenas.map(datos);
      // Marca todos los numeros malos a la vez, no de uno en uno.
      const malos = filasLlenas.filter((f) => revisarTelefono(telefono(f)).error);
      if (vacia(lista[0])) return "Completa tu nombre y tu WhatsApp";
      for (const d of lista) if (!d.nombre) return `Falta el nombre de ${d.whatsapp}`;
      if (malos.length) return `Revisa el WhatsApp de ${malos.map((f) => datos(f).nombre).join(", ")}`;
      if (esAmigo() && lista.length < 3) return "Necesitas al menos 3 personas para el sorteo";
      if (lista.length > MAXIMO) return `El máximo es ${MAXIMO} personas por evento`;
    }
    if (pantalla === "fiesta") {
      const { nombre, fecha, lugar, numero_donaciones: n } = form.elements;
      if (!nombre.value.trim()) return "Ponle nombre al evento";
      if (!fecha.value) return "Elige la fecha del evento";
      if (fecha.value < fecha.min) return "La fecha del evento ya pasó";
      if (!esAmigo() && !(Number.isInteger(+n.value) && +n.value >= 1 && +n.value <= 500)) return "Puedes armar de 1 a 500 donaciones";
      if (!lugar.value.trim()) return "Falta el lugar del evento";
    }
    if (pantalla === "productos" && seReparte()) {
      const falla = sumarEscrito();
      if (falla) return falla;
      if (!productos.length) return "Añade los productos que quieres repartir";
    }
    if (pantalla === "revisar" && !$("#autorizado").checked) return "Confirma que tienes permiso para usar los contactos";
    return "";
  }

  function mostrar(nueva, sentido = 1) {
    if (nueva === "exclusiones") pintarExclusiones();
    if (nueva === "productos") pintarReparto();
    if (nueva === "revisar") resumen();
    pantalla = nueva;
    $$("[data-pantalla]").forEach((s) => { s.hidden = s.dataset.pantalla !== nueva; });
    if (sentido) {
      gsap.fromTo(`[data-pantalla="${nueva}"]`, { opacity: 0, x: 36 * sentido }, { opacity: 1, x: 0, duration: 0.45, ease: "power3.out", clearProps: "all" });
      $("#panel").scrollTop = 0;
    }
    const paso = pasoDe[nueva];
    $$("[data-paso]").forEach((p) => {
      p.classList.toggle("activo", +p.dataset.paso <= paso);
      +p.dataset.paso === paso ? p.setAttribute("aria-current", "step") : p.removeAttribute("aria-current");
    });
    gsap.to("#linea", { scaleX: (paso - 1) / 2, duration: 0.6, ease: "power2.inOut" });
    atras.style.visibility = nueva === "participantes" ? "hidden" : "visible";
    siguiente.textContent = nueva === "revisar" ? "Crear evento" : "Siguiente";
    anotar();
  }

  async function crear() {
    enviando = true;
    cargando("Creando tu evento");
    siguiente.disabled = true;
    siguiente.textContent = "Creando evento";
    const lista = llenas(), v = (n) => form.elements[n].value.trim();
    const pares = [];
    if (esAmigo()) for (const [f, s] of exclusiones) for (const o of s) pares.push([lista.indexOf(f), lista.indexOf(o)]);
    try {
      const r = await fetch(location.pathname, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": document.body.dataset.csrf },
        body: JSON.stringify({
          tipo: tipo(), participantes: lista.map(datos), exclusiones: pares,
          nombre: v("nombre"), fecha: v("fecha"), monto: v("monto"), lugar: v("lugar"),
          descripcion: v("descripcion"), numero_donaciones: v("numero_donaciones"),
          reparto: seReparte() ? "asignado" : "libre", productos: seReparte() ? productos : [],
          autorizado: $("#autorizado").checked,
        }),
      });
      if (r.status === 403) throw new Error("caducada");
      const cuerpo = await r.json();
      if (r.ok) {
        guardar = false;
        borrarBorrador();
        location.href = cuerpo.url;
        return;
      }
      error(cuerpo.error);
    } catch (e) {
      error(e.message === "caducada"
        ? "La página estuvo abierta mucho tiempo. Actualízala y continúa: lo que escribiste está guardado."
        : "No se pudo crear el evento. Revisa tu conexión e intenta otra vez.");
    }
    enviando = false;
    listo();
    siguiente.disabled = false;
    siguiente.textContent = "Crear evento";
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    if (enviando) return;
    const falla = validar();
    error(falla);
    if (falla) return;
    if (pantalla === "revisar") return crear();
    const p = pantallas();
    mostrar(p[p.indexOf(pantalla) + 1]);
  });
  atras.addEventListener("click", () => {
    error("");
    const p = pantallas();
    mostrar(p[p.indexOf(pantalla) - 1], -1);
  });
  form.addEventListener("change", (e) => {
    if (e.target.name === "tipo") { cambiarTipo(); error(""); }
    if (e.target.name === "reparto") { pintarReparto(); error(""); }
    if (e.target.dataset.c === "nombre") adornar();
    avisarRepetidos();
    anotar();
  });
  form.addEventListener("input", (e) => {
    if (e.target.closest(".persona")) avisarRepetidos();
    anotar();
  });
  // Al cerrar o actualizar no se espera al temporizador.
  addEventListener("pagehide", guardarYa);
  form.elements.numero_donaciones.addEventListener("input", pintarNumero);
  const uno = $("#producto-nuevo");
  const agregarProducto = () => {
    const p = uno.value.replace(/\s+/g, " ").trim();
    if (p) { error(sumarProductos([p])); uno.value = ""; }
    uno.focus();
  };
  $("#agregar-producto").addEventListener("click", agregarProducto);
  uno.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.isComposing) return;
    e.preventDefault(); // no pasa de pantalla
    agregarProducto();
  });
  // Pegar varias lineas en el campo de uno tambien las separa.
  uno.addEventListener("paste", (e) => {
    const texto = e.clipboardData?.getData("text") ?? "";
    if (!/\n/.test(texto.trim())) return;
    e.preventDefault();
    error(sumarProductos(leerProductos(texto)));
  });
  const abrirPegar = (abrir) => {
    $("#pegar-productos").hidden = !abrir;
    $("#ver-lista-productos").setAttribute("aria-expanded", String(abrir));
  };
  $("#ver-lista-productos").addEventListener("click", () => {
    abrirPegar($("#pegar-productos").hidden);
    if (!$("#pegar-productos").hidden) $("#productos-texto").focus();
  });
  $("#importar-productos").addEventListener("click", () => {
    const caja = $("#productos-texto"), nuevos = leerProductos(caja.value);
    if (!nuevos.length) return error("Pega la lista de productos primero");
    error(sumarProductos(nuevos));
    caja.value = "";
    abrirPegar(false);
  });
  $("#agregar").addEventListener("click", () => {
    const f = nuevaFila();
    personas.append(f);
    $("input", f).focus();
  });
  personas.addEventListener("click", (e) => {
    const fila = e.target.closest("[data-quitar]")?.closest(".persona");
    if (!fila) return;
    gsap.to(fila, { opacity: 0, x: 24, duration: 0.2, onComplete: () => { fila.remove(); adornar(); avisarRepetidos(); anotar(); } });
  });
  $("#limpiar").addEventListener("click", () => { exclusiones.clear(); pintarExclusiones(); anotar(); });

  $("#ver-lista").addEventListener("click", (e) => {
    const caja = $("#lista");
    caja.hidden = !caja.hidden;
    e.currentTarget.setAttribute("aria-expanded", String(!caja.hidden));
    if (!caja.hidden) { gsap.from(caja, { opacity: 0, y: -10, duration: 0.3 }); $("#lista-texto").focus(); }
  });
  $("#archivo").addEventListener("change", async (e) => {
    const f = e.target.files[0];
    if (f) $("#lista-texto").value = await f.text();
    e.target.value = "";
  });
  $("#importar").addEventListener("click", () => {
    const { personas: nuevas, sinNumero } = leerLista($("#lista-texto").value);
    if (!nuevas.length) return error("No encontramos números de WhatsApp en esa lista");
    error("");
    // Pegar dos veces la misma lista no duplica a nadie; un numero compartido si entra.
    const clave = (d) => `${d.nombre.toLowerCase()}|${d.whatsapp}`;
    // Quien organizaba el otro evento va en su sitio, si sigue vacio.
    const organiza = nuevas.findIndex((p) => p.organiza);
    if (organiza >= 0 && vacia(datos(yo))) {
      const [p] = nuevas.splice(organiza, 1);
      $('[data-c="nombre"]', yo).value = p.nombre;
      ponerTelefono(telefono(yo), p.whatsapp);
    }
    const usados = new Set(filas().map((f) => clave(datos(f))));
    filas().slice(1).filter((f) => vacia(datos(f))).forEach((f) => f.remove());
    for (const p of nuevas) {
      const fila = nuevaFila(p), k = clave(datos(fila));
      if (usados.has(k)) continue;
      usados.add(k);
      personas.append(fila);
    }
    if (sinNumero.length) error(`Estas líneas no tenían número y no se añadieron: ${sinNumero.join("; ")}`);
    $("#lista-texto").value = "";
    $("#lista").hidden = true;
    $("#ver-lista").setAttribute("aria-expanded", "false");
    adornar();
    avisarRepetidos();
    anotar();
  });

  pintarTipo();
  pintarNumero();
  mostrar("participantes", 0);
  const borrador = leerBorrador();
  if (borrador) preguntar(borrador);
  else guardar = true;

  // Por si el arbol llega despues, al girar el telefono.
  return (nuevo) => { arbol = nuevo; adornar(); };
}
