// Pendulo colgado de un arbol que gira. Se calcula en el sistema que rota con
// el arbol, asi que aparecen la fuerza centrifuga, la de Coriolis y la inercia
// tangencial al acelerar o frenar.
const GRAVEDAD = 10.5;
const PASOS = 4;
const TOPE = 1.45;

export const crearPendulo = ({ radio, largo, apoyo = 0, roce = 1.6, rebote = 0.45, fase = 0 }) => ({
  radio, largo, apoyo, roce, rebote, fase,
  fuera: apoyo, vFuera: 0, // angulo hacia afuera; `apoyo` es donde toca el arbol
  lado: 0, vLado: 0, // angulo en el sentido del giro
});

export function oscilar(p, giro, aceleracion, dt, brisa = 0) {
  const h = dt / PASOS;
  for (let i = 0; i < PASOS; i++) {
    const alcance = p.radio + p.largo * Math.sin(p.fuera);
    const aFuera = (-GRAVEDAD * Math.sin(p.fuera) + giro * giro * alcance * Math.cos(p.fuera)) / p.largo
      - 2 * giro * p.vLado - p.roce * p.vFuera;
    const aLado = (-GRAVEDAD * Math.sin(p.lado) + aceleracion * alcance + brisa) / p.largo
      + 2 * giro * p.vFuera - p.roce * p.vLado;
    p.vFuera += aFuera * h;
    p.vLado += aLado * h;
    p.fuera += p.vFuera * h;
    p.lado += p.vLado * h;
    if (p.fuera < p.apoyo) {
      p.fuera = p.apoyo;
      // Golpe contra el arbol; los toques minimos se apagan.
      p.vFuera = p.vFuera < -0.25 ? -p.vFuera * p.rebote : 0;
    } else if (p.fuera > TOPE) { p.fuera = TOPE; p.vFuera = Math.min(p.vFuera, 0); }
    if (Math.abs(p.lado) > TOPE) { p.lado = Math.sign(p.lado) * TOPE; p.vLado *= -0.2; }
  }
}

export const enReposo = (p) => p.fuera - p.apoyo < 0.002 && Math.abs(p.lado) < 0.002
  && Math.abs(p.vFuera) < 0.02 && Math.abs(p.vLado) < 0.02;
