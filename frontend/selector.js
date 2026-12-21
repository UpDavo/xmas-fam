import gsap from "gsap";

const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;
const plano = (t) => t.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
let serie = 0;

function crear(etiqueta, clase, atributos = {}) {
  const e = document.createElement(etiqueta);
  if (clase) e.className = clase;
  for (const [k, v] of Object.entries(atributos)) e.setAttribute(k, v);
  return e;
}

/**
 * Lista desplegable con busqueda y seleccion multiple.
 * opciones: [{ valor, texto, detalle }]; elegidos: Set de valores, que se
 * modifica directamente.
 */
export function crearSelector({ opciones, elegidos, etiqueta, vacio, alCambiar }) {
  const id = `selector-${serie++}`;
  const raiz = crear("div", "selector");
  const caja = crear("div", "selector-caja");
  const buscar = crear("input", "selector-buscar", {
    type: "text", role: "combobox", "aria-label": etiqueta, "aria-expanded": "false",
    "aria-controls": id, "aria-autocomplete": "list", autocomplete: "off", spellcheck: "false" });
  const lista = crear("ul", "selector-lista", { id, role: "listbox", "aria-multiselectable": "true", "aria-label": etiqueta });
  lista.hidden = true;
  caja.append(buscar);
  raiz.append(caja, lista);
  let visibles = [], activo = 0;

  function pintarFichas(nueva) {
    caja.querySelectorAll(".selector-ficha").forEach((f) => f.remove());
    for (const o of opciones) {
      if (!elegidos.has(o.valor)) continue;
      const ficha = crear("button", "selector-ficha", { type: "button", "aria-label": `Quitar a ${o.texto}` });
      const nombre = crear("span", "truncate");
      nombre.textContent = o.texto;
      const equis = crear("span", "", { "aria-hidden": "true" });
      equis.textContent = "×";
      ficha.append(nombre, equis);
      ficha.addEventListener("click", (e) => { e.stopPropagation(); alternar(o); buscar.focus(); });
      buscar.before(ficha);
      if (nueva === o && !reducido) gsap.from(ficha, { scale: 0.6, opacity: 0, duration: 0.35, ease: "back.out(2.5)", clearProps: "all" });
    }
    buscar.placeholder = elegidos.size ? "" : vacio;
  }

  function pintarLista() {
    const t = plano(buscar.value.trim());
    visibles = opciones.filter((o) => plano(`${o.texto} ${o.detalle || ""}`).includes(t));
    activo = Math.min(activo, Math.max(visibles.length - 1, 0));
    lista.replaceChildren(...visibles.map((o, i) => {
      const li = crear("li", "selector-opcion", { id: `${id}-${i}`, role: "option", "aria-selected": String(elegidos.has(o.valor)) });
      const nombre = crear("span", "min-w-0 break-words");
      nombre.textContent = o.texto;
      li.append(nombre);
      if (o.detalle) { const d = crear("span", "ml-2 text-[0.95rem] opacity-75"); d.textContent = o.detalle; nombre.append(d); }
      li.addEventListener("mousemove", () => { if (activo !== i) { activo = i; marcar(false); } });
      li.addEventListener("click", () => alternar(o));
      return li;
    }));
    if (!visibles.length) {
      const li = crear("li", "px-4 py-2.5 text-tenue");
      li.textContent = "Nadie con ese nombre";
      lista.append(li);
    }
    marcar();
  }

  function marcar(mover = true) {
    [...lista.children].forEach((li, i) => li.classList.toggle("activa", i === activo && visibles.length > 0));
    const li = visibles.length ? lista.children[activo] : null;
    li ? buscar.setAttribute("aria-activedescendant", li.id) : buscar.removeAttribute("aria-activedescendant");
    // Mueve solo la lista, no la pagina.
    if (li && mover) {
      if (li.offsetTop < lista.scrollTop) lista.scrollTop = li.offsetTop;
      else if (li.offsetTop + li.offsetHeight > lista.scrollTop + lista.clientHeight) lista.scrollTop = li.offsetTop + li.offsetHeight - lista.clientHeight;
    }
  }

  function alternar(o) {
    const agrega = !elegidos.has(o.valor);
    agrega ? elegidos.add(o.valor) : elegidos.delete(o.valor);
    if (buscar.value) { buscar.value = ""; activo = opciones.indexOf(o); }
    pintarFichas(agrega ? o : null);
    if (!lista.hidden) pintarLista();
    alCambiar?.();
  }

  function abrir() {
    if (!lista.hidden) return;
    activo = 0;
    lista.hidden = false;
    pintarLista();
    buscar.setAttribute("aria-expanded", "true");
    const r = caja.getBoundingClientRect(), alto = lista.offsetHeight + 12;
    const panel = caja.closest(".hoja"), tope = Math.max(panel.getBoundingClientRect().top, 80);
    const arriba = innerHeight - r.bottom < alto && r.top - tope > alto;
    // En movil la tarjeta sube al enfocar: espera a que termine.
    if (!arriba) setTimeout(() => { if (!lista.hidden) lista.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, 380);
    lista.classList.toggle("hacia-arriba", arriba);
    if (!reducido) gsap.fromTo(lista, { opacity: 0, y: arriba ? 8 : -8 }, { opacity: 1, y: 0, duration: 0.2, ease: "power2.out", overwrite: true });
  }
  function cerrar() {
    lista.hidden = true;
    buscar.value = "";
    buscar.setAttribute("aria-expanded", "false");
    buscar.removeAttribute("aria-activedescendant");
  }

  // Pulsar dentro no le quita el foco al buscador.
  raiz.addEventListener("mousedown", (e) => { if (e.target !== buscar) e.preventDefault(); });
  caja.addEventListener("click", () => { buscar.focus(); abrir(); });
  buscar.addEventListener("input", () => { activo = 0; lista.hidden ? abrir() : pintarLista(); });
  buscar.addEventListener("blur", cerrar);
  buscar.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (lista.hidden) return abrir();
      if (visibles.length) activo = (activo + (e.key === "ArrowDown" ? 1 : -1) + visibles.length) % visibles.length;
      marcar();
    } else if (e.key === "Enter") {
      e.preventDefault(); // no envia el formulario
      if (lista.hidden) abrir(); else if (visibles[activo]) alternar(visibles[activo]);
    } else if (e.key === "Escape" && !lista.hidden) { e.stopPropagation(); cerrar(); }
    else if (e.key === "Backspace" && !buscar.value && elegidos.size) {
      alternar(opciones.filter((o) => elegidos.has(o.valor)).at(-1));
    }
  });
  pintarFichas();
  return raiz;
}
