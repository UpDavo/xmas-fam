// Todos los modales salen de aqui, con SweetAlert2 vestido como la pagina.
const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;

let cargado;
// Se descarga al abrir el primero, no al entrar.
const cargar = () => cargado ??= import("sweetalert2/dist/sweetalert2.esm.js").then(({ default: Swal }) => Swal.mixin({
  animation: !reducido, buttonsStyling: false, heightAuto: false, reverseButtons: true,
  showCancelButton: true, cancelButtonText: "Cancelar",
  customClass: {
    popup: "modal", title: "modal-titulo", htmlContainer: "modal-cuerpo", input: "campo campo-largo",
    inputLabel: "etiqueta", validationMessage: "modal-falla", actions: "modal-botones",
    confirmButton: "btn btn-principal", cancelButton: "btn btn-borde",
  },
})).catch((e) => { cargado = null; throw e; });

// `title` y `html` interpretan etiquetas: los nombres y mensajes que escribe la
// gente van siempre por `titleText` y `textContent`.
function parrafos(detalle, cita) {
  const caja = document.createElement("div"), p = document.createElement("p");
  p.textContent = detalle;
  caja.append(p);
  if (cita) {
    const q = document.createElement("blockquote");
    q.className = "globo mt-4 max-h-48 overflow-y-auto whitespace-pre-line bg-escarcha";
    q.tabIndex = 0;
    q.textContent = cita;
    caja.append(q);
  }
  return caja;
}

// Pregunta antes de hacer algo que ya no se puede recuperar.
export async function confirmar({ titulo, detalle, texto = "", boton, ...mas }, alCerrar) {
  const Swal = await cargar();
  const r = await Swal.fire({ titleText: titulo, html: parrafos(detalle, texto), confirmButtonText: boton, focusCancel: true, ...mas });
  alCerrar?.(r);
  return r.isConfirmed;
}

// Lista de quien regala a quien.
export async function mostrarParejas(parejas) {
  const Swal = await cargar();
  const lista = document.createElement("ul");
  lista.className = "max-h-[50svh] divide-y divide-escarcha overflow-y-auto";
  lista.tabIndex = 0;
  for (const { regala, recibe } of parejas) {
    const li = document.createElement("li"), a = document.createElement("strong"), b = document.createElement("strong");
    li.className = "break-words py-3";
    a.textContent = regala;
    b.textContent = recibe;
    b.className = "text-baya";
    li.append(a, " le regala a ", b);
    lista.append(li);
  }
  await Swal.fire({ titleText: "Quién regala a quién", html: lista, confirmButtonText: "Cerrar", showCancelButton: false });
}

// Escribir y confirmar. Cancelar la confirmacion vuelve al texto, y lo escrito
// sigue ahi al abrirlo otra vez. Devuelve el texto o null.
const borradores = {};
export async function escribir({ clave, titulo, etiqueta, ejemplo, boton, pregunta }) {
  const Swal = await cargar();
  for (;;) {
    const { isConfirmed, value } = await Swal.fire({
      titleText: titulo, input: "textarea", inputLabel: etiqueta, inputPlaceholder: ejemplo,
      inputValue: borradores[clave] ?? "", inputAttributes: { maxlength: "1000", rows: "5" }, confirmButtonText: boton,
      inputValidator: (v) => v.trim() ? undefined : "Escribe un mensaje",
      willClose: () => { borradores[clave] = Swal.getInput().value; },
    });
    if (!isConfirmed) return null;
    const texto = value.trim();
    if (await confirmar({ ...pregunta, texto })) { delete borradores[clave]; return texto; }
  }
}

// Muestra el formulario de un <template> y lo envia si es valido.
export async function formulario({ plantilla, titulo, boton, preparar }) {
  const Swal = await cargar();
  const form = plantilla.content.firstElementChild.cloneNode(true);
  await Swal.fire({
    titleText: titulo, html: form, confirmButtonText: boton, focusConfirm: false,
    didOpen: () => { preparar(form); form.querySelector("label:not([hidden]) > input, input:not([type=hidden], [type=checkbox])")?.focus(); },
    // El envio cambia de pagina: el modal se queda hasta entonces.
    preConfirm: () => { form.requestSubmit(); return false; },
  });
}
