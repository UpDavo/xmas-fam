// Mismo corte que en app.css: panel al lado del arbol en pantallas anchas y en
// telefonos acostados; en el resto, tarjeta debajo del arbol.
const lado = matchMedia("(width >= 64rem), (width >= 40rem) and (height <= 30rem)");
export const alLado = () => lado.matches;

// En el telefono la hoja tapa todo: el arbol ni se carga hasta que haya sitio.
export const arbolTapado = (panel) => !lado.matches && panel?.matches(".hoja:not(.con-arbol)");
export const alCambiarLado = (hacer) => lado.addEventListener("change", hacer, { once: true });
