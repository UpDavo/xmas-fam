import gsap from "gsap";

const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;
const partes = (caja) => ({
  pais: caja.querySelector("select"), numero: caja.querySelector("input"),
  prefijo: caja.querySelector("[data-prefijo]"), bien: caja.querySelector("[data-bien]"),
  falla: caja.querySelector("[data-falla]"),
});

// Mismas reglas que core/services/sorteo/contacto.py: vienen en cada <option>.
function leer(caja) {
  const { pais, numero } = partes(caja);
  const opcion = pais.selectedOptions[0], { regla, ejemplo, nombre } = opcion.dataset;
  const digitos = numero.value.replace(/\D/g, "");
  if (!digitos) return { completo: "", vacio: true, error: "Escribe el número de WhatsApp" };
  if (!regla) {
    const ok = digitos.length >= 8 && digitos.length <= 15 && !digitos.startsWith("0");
    return { completo: `+${digitos}`, error: ok ? "" : `Escríbelo con el código de país. Ejemplo: ${ejemplo}` };
  }
  if (new RegExp(`^(?:${regla})$`).test(digitos)) return { completo: `+${pais.value}${digitos}`, error: "" };
  const largo = ejemplo.replace(/\D/g, "").length;
  const fijo = pais.value === "593" && !digitos.startsWith("9");
  return {
    completo: `+${pais.value}${digitos}`,
    error: fijo ? "Los celulares de Ecuador empiezan con 9, después del +593. Ejemplo: 99 123 4567"
      : digitos.length < largo ? `Faltan dígitos: lleva ${largo} y pusiste ${digitos.length}`
      : digitos.length > largo ? `Sobran dígitos: lleva ${largo} y pusiste ${digitos.length}`
      : `No parece un celular de ${nombre}. Ejemplo: ${ejemplo}`,
  };
}

// Quita ceros y codigos de pais repetidos, y agrupa los digitos.
function ordenar(caja) {
  const { pais, numero } = partes(caja);
  const crudo = numero.value.trim();
  let digitos = crudo.replace(/\D/g, "");
  if (/^(\+|00)/.test(crudo)) {
    const completo = digitos.replace(/^00/, "");
    const opcion = [...pais.options].filter((o) => o.value && completo.startsWith(o.value))
      .sort((a, b) => b.value.length - a.value.length)[0];
    // Espera a que el codigo y algo del numero esten escritos.
    if (!opcion || completo.length < opcion.value.length + 3) { numero.value = crudo.replace(/[^\d+ ]/g, ""); return; }
    pais.value = opcion.value;
    digitos = completo.slice(opcion.value.length);
  }
  const { regla, ejemplo } = pais.selectedOptions[0].dataset;
  if (!regla) { numero.value = crudo.replace(/[^\d+ ]/g, ""); return; }
  digitos = digitos.replace(/^0+/, "");
  if (digitos.startsWith(pais.value) && new RegExp(`^(?:${regla})$`).test(digitos.slice(pais.value.length).replace(/^0+/, ""))) {
    digitos = digitos.slice(pais.value.length).replace(/^0+/, "");
  }
  let i = 0, texto = "";
  for (const c of ejemplo) {
    if (i >= digitos.length) break;
    texto += c === " " ? " " : digitos[i++];
  }
  numero.value = texto + digitos.slice(i);
}

function pintar(caja, mostrarFalla) {
  const p = partes(caja), r = leer(caja);
  p.prefijo.textContent = p.pais.value ? `+${p.pais.value}` : "Otro";
  p.numero.placeholder = p.pais.selectedOptions[0].dataset.ejemplo;
  p.numero.setCustomValidity(r.error);
  const antes = p.bien.hidden;
  p.bien.toggleAttribute("hidden", Boolean(r.error));
  if (antes && !r.error && !reducido) gsap.fromTo(p.bien, { scale: 0 }, { scale: 1, duration: 0.45, ease: "back.out(3)" });
  if (!r.error || mostrarFalla) {
    const nueva = Boolean(r.error) && p.falla.hidden;
    p.falla.textContent = r.error;
    p.falla.hidden = !r.error;
    r.error ? p.numero.setAttribute("aria-invalid", "true") : p.numero.removeAttribute("aria-invalid");
    if (nueva && !reducido) gsap.fromTo(p.falla, { opacity: 0, y: -6 }, { opacity: 1, y: 0, duration: 0.3 });
  }
  return r;
}

// Al pulsar un boton el campo no pierde el foco antes del clic: si lo perdiera,
// el aviso de error moveria el boton y el clic no llegaria.
document.addEventListener("mousedown", (e) => {
  if (e.target.closest("button") && document.activeElement?.closest("[data-telefono]")) e.preventDefault();
});

export function prepararTelefono(caja) {
  const p = partes(caja);
  p.numero.addEventListener("input", (e) => {
    // Solo se reagrupa al escribir al final, para no mover el cursor.
    if (p.numero.selectionStart === p.numero.value.length && e.inputType !== "deleteContentBackward") ordenar(caja);
    pintar(caja, !p.falla.hidden);
  });
  p.numero.addEventListener("blur", () => { ordenar(caja); pintar(caja, Boolean(p.numero.value)); });
  p.pais.addEventListener("change", () => { ordenar(caja); pintar(caja, Boolean(p.numero.value)); });
  p.numero.addEventListener("invalid", (e) => {
    e.preventDefault();
    pintar(caja, true);
    if (p.numero.form?.querySelector("input:invalid, textarea:invalid") === p.numero) p.numero.focus();
  });
  ordenar(caja);
  pintar(caja, false);
}

export const leerTelefono = leer;
export const revisarTelefono = (caja) => { ordenar(caja); return pintar(caja, true); };
export function ponerTelefono(caja, valor) {
  partes(caja).numero.value = valor;
  ordenar(caja);
  pintar(caja, Boolean(valor));
}
