// Borrador del evento en este dispositivo. Lleva telefonos de otras personas,
// por eso caduca y se borra al crear el evento.
const CLAVE = "bajo-el-arbol:borrador";
const VERSION = 1;
const DIAS = 7;

export function leerBorrador() {
  try {
    const b = JSON.parse(localStorage.getItem(CLAVE));
    if (b?.version === VERSION && Array.isArray(b.personas) && b.personas.length
      && Date.now() - b.guardado < DIAS * 864e5) return b;
  } catch { /* ilegible o sin permiso de almacenamiento */ }
  borrarBorrador();
  return null;
}

export function guardarBorrador(datos) {
  try { localStorage.setItem(CLAVE, JSON.stringify({ ...datos, version: VERSION, guardado: Date.now() })); }
  catch { /* modo privado o sin espacio: se sigue sin borrador */ }
}

export function borrarBorrador() {
  try { localStorage.removeItem(CLAVE); } catch { /* nada que borrar */ }
}
