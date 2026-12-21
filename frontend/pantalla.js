// Mismo corte que en app.css: panel al lado del arbol en pantallas anchas y en
// telefonos acostados; en el resto, tarjeta debajo del arbol.
const lado = matchMedia("(width >= 64rem), (width >= 40rem) and (height <= 30rem)");
export const alLado = () => lado.matches;
