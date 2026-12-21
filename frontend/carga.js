// Pantalla de carga entre paginas: tapa y bloquea todo hasta que llega la otra.
const caja = document.querySelector("#cargando");
const texto = caja.querySelector("p");
let aviso, rescate;

export function cargando(mensaje = "Cargando") {
  clearTimeout(rescate);
  texto.textContent = mensaje;
  caja.hidden = false;
  document.body.setAttribute("aria-busy", "true");
  // Despues del evento en curso, para no estorbar al formulario que sale.
  aviso ??= setTimeout(() => {
    for (const e of document.body.children) if (e !== caja) e.inert = true;
  });
  // Si la persona detiene la carga, no se queda encerrada.
  rescate = setTimeout(listo, 20000);
}

export function listo() {
  clearTimeout(aviso);
  clearTimeout(rescate);
  aviso = null;
  caja.hidden = true;
  document.body.removeAttribute("aria-busy");
  for (const e of document.body.children) e.inert = false;
}

export function prepararCarga() {
  // iOS no avisa con beforeunload: por eso tambien enlaces y formularios.
  document.addEventListener("click", (e) => {
    const a = e.target.closest?.("a[href]");
    if (!a || e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if ((a.target && a.target !== "_self") || a.hasAttribute("download") || a.origin !== location.origin) return;
    if (a.hash && a.pathname === location.pathname && a.search === location.search) return;
    cargando();
  });
  document.addEventListener("submit", (e) => {
    if (!e.defaultPrevented && e.target.method !== "dialog") cargando();
  });
  addEventListener("beforeunload", (e) => {
    cargando(caja.hidden ? undefined : texto.textContent);
    // Otro aviso pregunta si de verdad quiere salir: puede quedarse.
    setTimeout(() => { if (e.defaultPrevented) listo(); });
  });
  // Al volver con el boton atras, la pagina reaparece tal como quedo.
  addEventListener("pageshow", (e) => { if (e.persisted) listo(); });
}
