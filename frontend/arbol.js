import {
  ACESFilmicToneMapping, CanvasTexture, CatmullRomCurve3, Color, CylinderGeometry,
  BoxGeometry, DirectionalLight, DynamicDrawUsage, ExtrudeGeometry, BufferGeometry, Float32BufferAttribute,
  Group, InstancedMesh, LatheGeometry, Mesh, MeshBasicMaterial, MeshPhysicalMaterial,
  MeshStandardMaterial, Object3D, PCFShadowMap, PerspectiveCamera, PlaneGeometry,
  PMREMGenerator, Points, PointsMaterial, Raycaster, Scene, Shape, SphereGeometry,
  SRGBColorSpace, TorusGeometry, TubeGeometry, Vector2, Vector3, WebGLRenderer,
} from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import gsap from "gsap";
import { alLado } from "./pantalla.js";
import { crearPendulo, enReposo, oscilar } from "./pendulo.js";

const NIVELES = 8;
const AUX = new Object3D();
const TAU = Math.PI * 2;
const COLORES = [0xb3202e, 0xd9a441, 0xf1ece2, 0xd98a80, 0x7d9a6b];
// Sin papel blanco: se pierde contra la base clara.
const COLORES_REGALO = [
  [0xb3202e, 0xf1ece2], [0xd98a80, 0xb3202e], [0x17544d, 0xd9a441],
  [0xd9a441, 0xb3202e], [0x7d9a6b, 0xf1ece2],
];
// 60 lugares: tres anillos y una segunda capa sobre el de afuera.
const LUGARES = [];
for (const [cuantos, r, escala, corre, capa] of [
  [17, 3.12, 0.86, -0.5, 0], [13, 2.35, 0.68, -0.25, 0], [13, 3.12, 0.62, 0, 1], [10, 1.6, 0.5, 0, 0], [7, 1.0, 0.45, 0.2, 0],
]) {
  for (let k = 0; k < cuantos; k++) {
    if (capa) { LUGARES.push({ ...LUGARES[k], escala, sobre: k }); continue; }
    LUGARES.push({ a: Math.PI / 2 + corre + (k % 2 ? -1 : 1) * Math.ceil(k / 2) * (TAU / cuantos), r, escala });
  }
}
const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;

const nivel = (i) => {
  const t = i / (NIVELES - 1);
  return { y: 0.72 + i * 0.52 - t * t * 0.35, radio: 2.05 - 1.5 * t ** 0.92, alto: 0.6 - t * 0.12 };
};

function brillo(color, extra = {}) {
  return new MeshPhysicalMaterial({
    color, roughness: 0.32, clearcoat: 1, clearcoatRoughness: 0.12, ...extra,
  });
}

function geometriaNivel({ radio, alto }) {
  const arriba = radio * 0.68;
  const perfil = [
    [radio * 0.72, 0.05], [radio * 0.93, 0], [radio, 0.07], [radio * 0.985, 0.15],
    [(radio + arriba) / 2 + 0.03, alto * 0.62], [arriba + 0.03, alto * 0.95],
    [arriba - 0.05, alto + 0.02], [arriba * 0.6, alto + 0.03], [0.001, alto + 0.03],
  ].map(([x, y]) => new Vector3(x, y, 0));
  const curva = new CatmullRomCurve3(perfil, false, "centripetal");
  return new LatheGeometry(
    curva.getPoints(44).map((p) => new Vector2(Math.max(p.x, 0), p.y)), 96);
}

// Tres formas de adorno: esfera, calabaza con gajos y gota.
function geometriasAdorno() {
  const esfera = new SphereGeometry(0.17, 32, 24);
  const gajos = new SphereGeometry(0.18, 64, 24);
  const p = gajos.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const f = 1 - 0.1 * Math.abs(Math.sin(Math.atan2(p.getZ(i), p.getX(i)) * 5)) ** 0.6;
    p.setX(i, p.getX(i) * f); p.setZ(i, p.getZ(i) * f); p.setY(i, p.getY(i) * 0.9);
  }
  gajos.computeVertexNormals();
  const gota = new LatheGeometry(new CatmullRomCurve3(
    [[0.001, -0.27], [0.05, -0.17], [0.13, -0.03], [0.155, 0.07], [0.1, 0.155], [0.001, 0.18]]
      .map(([x, y]) => new Vector3(x, y, 0))).getPoints(28).map((v) => new Vector2(Math.max(v.x, 0), v.y)), 32);
  return [esfera, gajos, gota];
}

function lienzo(tamano, pintar) {
  const c = document.createElement("canvas");
  c.width = c.height = tamano;
  pintar(c.getContext("2d"), tamano);
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

const terrazo = () => lienzo(1024, (x, n) => {
  x.fillStyle = "#e9efea"; x.fillRect(0, 0, n, n);
  const tonos = ["#c4d0ca", "#a9bbb4", "#d8a79f", "#d9c08a", "#8aa39b"];
  for (let i = 0; i < 850; i++) {
    x.fillStyle = tonos[Math.floor(Math.random() ** 2 * tonos.length)];
    const [cx, cy, r] = [Math.random() * n, Math.random() * n, 1.5 + Math.random() * 5];
    x.beginPath();
    for (let k = 0; k < 5; k++) {
      const a = (k / 5) * TAU, q = r * (0.5 + Math.random() * 0.6);
      x.lineTo(cx + Math.cos(a) * q, cy + Math.sin(a) * q);
    }
    x.fill();
  }
});

// El borde usa el mismo color sin opacidad: hacia negro ensucia el degradado.
const degradado = (rgb, alfa = 1) => lienzo(256, (x, n) => {
  const g = x.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
  g.addColorStop(0, `rgba(${rgb},${alfa})`); g.addColorStop(1, `rgba(${rgb},0)`);
  x.fillStyle = g; x.fillRect(0, 0, n, n);
});

export class Arbol {
  constructor(canvas, panel, rotulo) {
    this.panel = panel;
    this.rotulo = rotulo;
    this.tarjeta = document.getElementById("tarjeta");
    this.tarjeta.querySelector("#tarjeta-cerrar").addEventListener("click", () => this.soltarRegalo());
    this.canvas = canvas;
    this.render = new WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.render.toneMapping = ACESFilmicToneMapping;
    this.render.shadowMap.enabled = true;
    this.render.shadowMap.type = PCFShadowMap;

    this.escena = new Scene();
    const pmrem = new PMREMGenerator(this.render);
    this.escena.environment = pmrem.fromScene(new RoomEnvironment(), 0.03).texture;
    this.escena.environmentIntensity = 0.62;
    pmrem.dispose();
    this.camara = new PerspectiveCamera(26, 1, 0.1, 80);
    this.zoom = 1;
    this.foco = new Vector3(0, 2.05, 0);

    const sol = new DirectionalLight(0xfff1dc, 2.3);
    sol.position.set(-4.5, 9, 6);
    sol.castShadow = true;
    sol.shadow.mapSize.set(2048, 2048);
    sol.shadow.radius = 6;
    sol.shadow.normalBias = 0.03;
    Object.assign(sol.shadow.camera, { left: -5, right: 5, top: 6, bottom: -5 });
    this.escena.add(sol);
    this.sol = sol;
    this.luz = 1;

    this.giro = new Group();
    this.escena.add(this.giro);
    this.adornos = [];
    this.apuntado = null;
    this.elegido = null;
    this.regalos = [];
    this.luces = [];
    this.vel = 0;
    this.omega = 0;
    this.formas = geometriasAdorno();
    this.laton = new MeshStandardMaterial({ color: 0xb98a2f, metalness: 0.9, roughness: 0.3 });

    this.#base();
    this.#niveles();
    this.#guirnalda();
    this.#estrella();
    this.#nieve();
    this.#puestos();
    this.#eventos();
    this.ajustar();
    this.tiempo = 0;
    gsap.ticker.add((t, delta) => this.#cuadro(delta / 1000));
  }

  #base() {
    const mapa = terrazo();
    const disco = new Mesh(new CylinderGeometry(3.75, 3.75, 0.5, 128), [
      new MeshStandardMaterial({ color: 0xb9cac5, roughness: 0.7 }),
      new MeshStandardMaterial({ map: mapa, roughness: 0.55 }),
      new MeshStandardMaterial({ color: 0x9db0ab }),
    ]);
    disco.position.y = -0.25;
    disco.receiveShadow = true;
    const sombra = new Mesh(new PlaneGeometry(13, 13), new MeshBasicMaterial({
      map: degradado("18,45,42", 0.55), transparent: true, depthWrite: false }));
    sombra.rotation.x = -Math.PI / 2;
    sombra.position.y = -0.85;
    const tronco = new Mesh(new CylinderGeometry(0.27, 0.32, 0.95, 32),
      brillo(0x3b2417, { roughness: 0.6, clearcoat: 0.3 }));
    tronco.position.y = 0.47;
    tronco.castShadow = true;
    this.giro.add(disco, tronco);
    this.escena.add(sombra);
  }

  #niveles() {
    const esmalte = brillo(0x1b655f, {
      roughness: 0.62, clearcoat: 0.18, clearcoatRoughness: 0.55, envMapIntensity: 0.7 });
    this.niveles = Array.from({ length: NIVELES }, (_, i) => {
      const n = nivel(i);
      const m = new Mesh(geometriaNivel(n), esmalte);
      m.position.y = n.y;
      m.castShadow = m.receiveShadow = true;
      this.giro.add(m);
      return m;
    });
  }

  #guirnalda() {
    // Espiral apoyada en la falda de cada nivel.
    const puntos = [];
    const vueltas = 5.5;
    for (let k = 0; k <= 420; k++) {
      const t = k / 420;
      const f = t * (NIVELES - 1.2) + 0.25;
      const i = Math.min(Math.floor(f), NIVELES - 1);
      const n = nivel(i), s = f - i;
      const y = n.y + 0.12 + s * (n.alto - 0.12);
      const r = n.radio * (1.02 - 0.32 * Math.min(s * 1.05, 1)) + 0.05;
      puntos.push(new Vector3(Math.cos(t * vueltas * TAU) * r, y, Math.sin(t * vueltas * TAU) * r));
    }
    // Suaviza los saltos entre niveles.
    const suaves = puntos.map((p, k) => {
      const m = new Vector3(); let c = 0;
      for (let j = Math.max(0, k - 9); j <= Math.min(420, k + 9); j++) { m.add(puntos[j]); c++; }
      m.divideScalar(c);
      const r = Math.hypot(p.x, p.z), a = Math.hypot(m.x, m.z) || 1;
      const radio = Math.max(r, a) + 0.03;
      return new Vector3((m.x / a) * radio, m.y, (m.z / a) * radio);
    });
    const curva = new CatmullRomCurve3(suaves);
    this.giro.add(new Mesh(new TubeGeometry(curva, 700, 0.013, 6),
      new MeshStandardMaterial({ color: 0x16211e, roughness: 0.8 })));
    const total = 120, geo = new SphereGeometry(0.052, 14, 10);
    geo.scale(1, 1.3, 1).translate(0, -0.05, 0); // cuelga del cable
    this.focos = [];
    for (let g = 0; g < 2; g++) {
      const mat = new MeshStandardMaterial({ color: 0xffc862, emissive: 0xff9a1f, emissiveIntensity: 1.4, roughness: 0.4 });
      const malla = new InstancedMesh(geo, mat, total / 2);
      malla.instanceMatrix.setUsage(DynamicDrawUsage);
      malla.frustumCulled = false;
      for (let i = 0; i < total / 2; i++) {
        const punto = curva.getPointAt((i * 2 + g + 0.5) / total);
        const foco = {
          malla, i, punto, angulo: Math.atan2(punto.z, punto.x),
          pendulo: crearPendulo({ radio: Math.hypot(punto.x, punto.z), largo: 0.13 + (i % 4) * 0.015, roce: 2.6, rebote: 0.3 }),
        };
        this.focos.push(foco);
        this.#ponerFoco(foco);
      }
      this.giro.add(malla);
      this.luces.push(mat);
    }
  }

  #ponerFoco({ malla, i, punto, angulo, pendulo }) {
    AUX.position.copy(punto);
    AUX.rotation.set(-pendulo.lado, -angulo, pendulo.fuera, "YXZ");
    AUX.updateMatrix();
    malla.setMatrixAt(i, AUX.matrix);
    malla.instanceMatrix.needsUpdate = true;
  }

  #estrella() {
    const forma = new Shape();
    for (let i = 0; i < 10; i++) {
      const a = (i / 10) * TAU + Math.PI / 2, r = i % 2 ? 0.2 : 0.44;
      forma[i ? "lineTo" : "moveTo"](Math.cos(a) * r, Math.sin(a) * r);
    }
    forma.closePath();
    const geo = new ExtrudeGeometry(forma, { depth: 0.08, bevelSize: 0.03, bevelThickness: 0.05, bevelSegments: 4 });
    geo.translate(0, 0, -0.04);
    this.estrella = new Mesh(geo, new MeshStandardMaterial({ color: 0xd3a03c, metalness: 0.75, roughness: 0.28 }));
    this.estrella.castShadow = true;
    const n = nivel(NIVELES - 1);
    this.estrella.position.y = n.y + n.alto + 0.5;
    this.giro.add(this.estrella);
  }

  #nieve() {
    const total = innerWidth < 700 ? 90 : 190;
    const pos = new Float32Array(total * 3);
    for (let i = 0; i < total; i++) {
      pos[i * 3] = (Math.random() - 0.5) * 22;
      pos[i * 3 + 1] = Math.random() * 12 - 3;
      pos[i * 3 + 2] = (Math.random() - 0.5) * 12;
    }
    const geo = new BufferGeometry().setAttribute("position", new Float32BufferAttribute(pos, 3));
    this.nieve = new Points(geo, new PointsMaterial({
      map: degradado("255,255,255"), size: 0.17, transparent: true, depthWrite: false, opacity: 0.95 }));
    this.escena.add(this.nieve);
  }

  // 60 ganchos repartidos; se llenan alternando alturas para que se vea parejo.
  #puestos() {
    const cupos = [12, 11, 10, 9, 8, 6, 4];
    const lista = [];
    cupos.forEach((c, i) => {
      for (let k = 0; k < c; k++) {
        // Empieza por el frente (z positivo).
        const a = Math.PI / 2 + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * (TAU / c) + (((i * 3) % 7) - 3) * 0.24;
        lista.push({ i, a, orden: k + ((i * 3) % 7) / 7 });
      }
    });
    this.puestos = lista.sort((x, y) => x.orden - y.orden);
  }

  ponerAdorno(nombre = "", animar = true) {
    const n = this.adornos.length;
    if (n >= this.puestos.length) return;
    const { i, a } = this.puestos[n];
    const { y, radio } = nivel(i);
    const color = COLORES[(n * 3) % COLORES.length];
    const pivote = new Group();
    pivote.position.set(Math.cos(a) * (radio + 0.02), y + 0.06, Math.sin(a) * (radio + 0.02));
    pivote.rotation.y = -a;
    const hilo = new Mesh(new CylinderGeometry(0.008, 0.008, 0.16, 6), this.laton);
    hilo.position.y = -0.08;
    const tapa = new Mesh(new CylinderGeometry(0.04, 0.045, 0.06, 16), this.laton);
    tapa.position.y = -0.17;
    const bola = new Mesh(this.formas[(n + (n >> 1)) % 3], brillo(color, { roughness: 0.25 }));
    bola.position.y = -0.35;
    bola.castShadow = true;
    bola.userData.texto = nombre;
    const cuerpo = new Group();
    cuerpo.add(hilo, tapa, bola);
    cuerpo.scale.setScalar(0.72 + (radio / 2.05) * 0.4);
    pivote.add(cuerpo);
    this.giro.add(pivote);
    // Apoyado se separa un poco de la falda del nivel.
    const pendulo = crearPendulo({ radio, largo: 0.35 * cuerpo.scale.x, apoyo: 0.28, fase: n * 1.7 });
    cuerpo.rotation.z = pendulo.fuera;
    const adorno = { pivote, cuerpo, bola, pendulo };
    this.adornos.push(adorno);
    if (animar && !reducido) {
      const s = cuerpo.scale.x;
      cuerpo.scale.setScalar(0.001);
      gsap.to(cuerpo.scale, { x: s, y: s, z: s, duration: 1, ease: "elastic.out(1,.5)" });
      pendulo.vLado = 3;
    }
  }

  quitarAdorno() {
    const a = this.adornos.pop();
    if (!a) return;
    gsap.killTweensOf(a.cuerpo.scale);
    gsap.to(a.cuerpo.scale, { x: 0.001, y: 0.001, z: 0.001, duration: 0.3, ease: "back.in(2)",
      onComplete: () => this.giro.remove(a.pivote) });
  }

  // Empujon suave hacia un lado: 1 derecha, -1 izquierda.
  impulsar(sentido) {
    if (!reducido) this.vel = 16 * sentido;
  }

  // Deja en el arbol exactamente estos nombres.
  adornar(nombres, animar = true) {
    while (this.adornos.length > nombres.length) this.quitarAdorno();
    this.adornos.forEach((a, i) => { a.bola.userData.texto = nombres[i]; });
    for (let i = this.adornos.length; i < nombres.length; i++) this.ponerAdorno(nombres[i], animar);
  }

  #crearRegalo(n, texto = "") {
    const [papel, cinta] = COLORES_REGALO[n % COLORES_REGALO.length];
    const redondo = n % 3 === 1;
    const ancho = 0.72 + ((n * 7) % 5) * 0.06, alto = 0.5 + ((n * 3) % 4) * 0.1;
    const mPapel = brillo(papel, { roughness: 0.45, clearcoat: 0.5 });
    const mCinta = brillo(cinta, { roughness: 0.35 });
    const forma = (w, h) => redondo
      ? new CylinderGeometry(w / 2, w / 2, h, 48) : new BoxGeometry(w, h, w);
    const regalo = new Group(), tapa = new Group();
    const pieza = (padre, geo, mat, y) => {
      const m = new Mesh(geo, mat);
      m.position.y = y; m.castShadow = m.receiveShadow = true; m.userData.texto = texto;
      padre.add(m);
      return m;
    };
    pieza(regalo, forma(ancho, alto), mPapel, alto / 2);
    // Hueco de la caja: solo se ve cuando sale la tapa.
    const hueco = pieza(regalo, forma(ancho * 0.88, 0.01),
      new MeshStandardMaterial({ color: 0x3a0d10, emissive: 0xffa02e, emissiveIntensity: 0.35 }), alto + 0.004);
    hueco.castShadow = false;
    const bajo = 0.16;
    pieza(tapa, forma(ancho * 1.08, bajo), mPapel, bajo / 2);
    for (const giro of [0, Math.PI / 2]) {
      pieza(regalo, new BoxGeometry(ancho * 1.015, alto, 0.13), mCinta, alto / 2).rotation.y = giro;
      pieza(tapa, new BoxGeometry(ancho * 1.095, bajo + 0.015, 0.13), mCinta, bajo / 2).rotation.y = giro;
    }
    for (const lado of [-1, 1]) {
      const lazo = pieza(tapa, new TorusGeometry(0.12, 0.034, 12, 32), mCinta, bajo + 0.1);
      lazo.position.x = lado * 0.11;
      lazo.rotation.set(0.35, lado * 0.5, lado * -0.5);
      lazo.scale.set(1.15, 0.8, 1);
    }
    pieza(tapa, new SphereGeometry(0.055, 16, 12), mCinta, bajo + 0.04);
    tapa.position.y = alto - 0.02;
    regalo.add(tapa);
    regalo.userData = { tapa, alto };
    return regalo;
  }

  // Deja bajo el arbol estos regalos: agrega los nuevos y retira los que faltan.
  ponerRegalos(items, animar = true) {
    const vigentes = new Set(items.map((r) => r.id));
    for (const regalo of [...this.regalos]) {
      if (!vigentes.has(regalo.userData.datos.id)) this.#retirarRegalo(regalo);
    }
    let nuevos = 0;
    for (const datos of items) {
      const existente = this.regalos.find((r) => r.userData.datos.id === datos.id);
      if (existente) {
        existente.userData.datos = datos;
        if (this.elegido === existente) this.#llenarTarjeta(datos);
        continue;
      }
      const usados = new Set(this.regalos.map((r) => r.userData.lugar));
      const n = LUGARES.findIndex((_, k) => !usados.has(k));
      if (n < 0) return; // no caben mas; siguen en la lista
      this.#colocarRegalo(datos, n, animar && !reducido ? 0.3 + nuevos++ * 0.13 : -1);
    }
  }

  #colocarRegalo(datos, n, espera) {
    const { a, r, escala, sobre } = LUGARES[n];
    const regalo = this.#crearRegalo(n);
    const base = sobre === undefined ? null : this.regalos.find((x) => x.userData.lugar === sobre);
    const y = base ? (base.userData.alto + 0.15) * base.scale.x : 0;
    regalo.position.set(Math.cos(a) * r, y, Math.sin(a) * r);
    regalo.rotation.y = -a + ((n * 13) % 7) * 0.12;
    regalo.scale.setScalar(escala);
    Object.assign(regalo.userData, { datos, lugar: n, a, y });
    regalo.traverse((m) => { m.userData.regalo = regalo; });
    this.giro.add(regalo);
    this.regalos.push(regalo);
    if (espera < 0) return;
    gsap.from(regalo.position, { y: y + 5, duration: 0.95, delay: espera, ease: "bounce.out" });
    gsap.from(regalo.scale, { x: 0.001, y: 0.001, z: 0.001, duration: 0.3, delay: espera });
  }

  #retirarRegalo(regalo) {
    if (this.elegido === regalo) this.soltarRegalo();
    this.regalos = this.regalos.filter((r) => r !== regalo);
    gsap.killTweensOf([regalo.position, regalo.scale]);
    gsap.to(regalo.scale, { x: 0.001, y: 0.001, z: 0.001, duration: 0.35, ease: "back.in(2)",
      onComplete: () => this.giro.remove(regalo) });
  }

  // Gira el arbol hasta traer el regalo al frente, lo levanta y muestra su tarjeta.
  elegirRegalo(id) {
    const regalo = this.regalos.find((r) => r.userData.datos.id === id);
    if (!regalo || !regalo.userData.datos.titulo || this.elegido === regalo) return;
    this.soltarRegalo(false);
    this.elegido = regalo;
    this.quieto = true;
    this.vel = 0;
    const { a, y, tapa, alto, datos } = regalo.userData;
    const actual = this.giro.rotation.y;
    const falta = a - Math.PI / 2 - actual;
    const meta = actual + Math.atan2(Math.sin(falta), Math.cos(falta));
    const d = reducido ? 0.01 : 1;
    gsap.killTweensOf([regalo.position, regalo.scale, tapa.position, tapa.rotation]);
    const e = LUGARES[regalo.userData.lugar].escala;
    regalo.scale.setScalar(e);
    this.apertura = gsap.timeline()
      .to(this.giro.rotation, { y: meta, duration: 0.9 * d, ease: "power3.inOut" }, 0)
      .to(this, { zoom: 1.22, duration: 0.9 * d, ease: "power3.inOut", onUpdate: () => this.ajustar() }, 0)
      .to(regalo.position, { y: y + 0.45, duration: 0.6 * d, ease: "back.out(2)" }, 0.45 * d)
      .to(regalo.scale, { x: e * 1.25, y: e * 1.25, z: e * 1.25, duration: 0.6 * d, ease: "back.out(2)" }, 0.45 * d)
      .to(tapa.position, { y: alto + 0.28, duration: 0.5 * d, ease: "back.out(2.5)" }, 0.8 * d)
      .to(tapa.rotation, { z: -0.35, duration: 0.5 * d, ease: "back.out(2.5)" }, 0.8 * d)
      .add(() => {
        this.#llenarTarjeta(datos);
        this.tarjeta.hidden = false;
        gsap.fromTo(this.tarjeta, { opacity: 0, scale: 0.7 }, { opacity: 1, scale: 1, transformOrigin: "50% 100%", duration: 0.45 * d, ease: "back.out(1.8)" });
      }, 0.85 * d);
  }

  soltarRegalo(alejar = true) {
    const regalo = this.elegido;
    if (!regalo) return;
    this.elegido = null;
    this.apertura?.kill();
    gsap.killTweensOf(this.tarjeta);
    this.tarjeta.hidden = true;
    const { y, tapa, alto, lugar } = regalo.userData, e = LUGARES[lugar].escala, d = reducido ? 0.01 : 0.45;
    gsap.to(tapa.position, { y: alto - 0.02, duration: d, ease: "power2.inOut" });
    gsap.to(tapa.rotation, { z: 0, duration: d, ease: "power2.inOut" });
    gsap.to(regalo.position, { y, duration: d, ease: "bounce.out", delay: d * 0.4 });
    gsap.to(regalo.scale, { x: e, y: e, z: e, duration: d });
    if (alejar) {
      this.quieto = false;
      gsap.to(this, { zoom: 1, duration: d * 1.8, ease: "power2.inOut", onUpdate: () => this.ajustar() });
    }
  }

  #llenarTarjeta({ titulo, detalle }) {
    this.tarjeta.querySelector("#tarjeta-titulo").textContent = titulo;
    this.tarjeta.querySelector("#tarjeta-detalle").textContent = detalle;
  }

  // La tarjeta sigue al regalo elegido.
  #seguirTarjeta() {
    if (!this.elegido || this.tarjeta.hidden) return;
    const { alto } = this.elegido.userData;
    const p = this.elegido.localToWorld(new Vector3(0, alto + 0.75, 0)).project(this.camara);
    const w = this.tarjeta.offsetWidth, h = this.tarjeta.offsetHeight;
    const x = ((p.x + 1) / 2) * this.w - w / 2, y = ((1 - p.y) / 2) * this.h - h;
    gsap.set(this.tarjeta, {
      x: Math.min(Math.max(x, 12), innerWidth - w - 12), y: Math.min(Math.max(y, 64), innerHeight - h - 12) });
  }

  // Regalo protagonista de la pagina del amigo secreto.
  ponerSorpresa() {
    this.sorpresa = this.#crearRegalo(0, "Tu regalo");
    this.sorpresa.scale.setScalar(1.45);
    this.sorpresa.position.set(1.15, 0, 2.95);
    this.escena.add(this.sorpresa);
    this.quieto = true;
    if (!reducido) {
      gsap.from(this.sorpresa.position, { y: 6, duration: 1.2, delay: 0.4, ease: "bounce.out" });
      this.latido = gsap.timeline({ repeat: -1, delay: 3, repeatDelay: 3.2 })
        .to(this.sorpresa.rotation, { z: 0.06, duration: 0.09, yoyo: true, repeat: 5, ease: "sine.inOut" })
        .to(this.sorpresa.rotation, { z: 0, duration: 0.1 });
    }
  }

  // Pagina 404: una caja abierta sin nada, con la tapa apoyada al lado.
  regaloVacio() {
    const caja = this.#crearRegalo(0), { tapa } = caja.userData;
    caja.scale.setScalar(1.5);
    caja.position.set(0.25, 0, 2.7);
    caja.rotation.y = -0.3;
    tapa.position.set(0.72, 0.36, 0.1);
    tapa.rotation.z = -1.15;
    this.escena.add(caja);
    if (reducido) return;
    gsap.from(caja.position, { y: 6, duration: 1.1, delay: 0.5, ease: "bounce.out" });
    gsap.from(tapa.position, { x: 0, y: 0.5, duration: 0.7, delay: 1.5, ease: "bounce.out" });
    gsap.from(tapa.rotation, { z: 0, duration: 0.7, delay: 1.5, ease: "bounce.out" });
  }

  // Pagina 500: las luces parpadean y se apagan.
  apagarLuces() {
    this.luz = 1;
    const color = (v) => this.luces.forEach((m) => m.color.setHex(v));
    if (reducido) {
      this.luz = 0;
      color(0x6b6452);
      this.luces.forEach((m) => { m.emissiveIntensity = 0; });
      return;
    }
    const tl = gsap.timeline({ delay: 1.6 });
    for (const [luz, d] of [[0, 0.06], [1, 0.05], [0, 0.12], [0.8, 0.07], [0.1, 0.2], [0.6, 0.05], [0, 0.1]]) {
      tl.set(this, { luz }).to({}, { duration: d });
    }
    tl.add(() => color(0x6b6452))
      .to(this.escena, { environmentIntensity: 0.34, duration: 1.2, ease: "power2.out" }, "<")
      .to(this.sol, { intensity: 1.1, duration: 1.2, ease: "power2.out" }, "<");
  }

  abrirSorpresa() {
    const s = this.sorpresa;
    if (!s) return gsap.timeline();
    this.latido?.kill();
    const { tapa, alto } = s.userData;
    const luz = new Mesh(new PlaneGeometry(4.6, 4.6), new MeshBasicMaterial({
      map: degradado("255,206,110", 0.95), transparent: true, depthWrite: false, depthTest: false, opacity: 0 }));
    luz.position.set(s.position.x, alto * 1.45 + 0.2, s.position.z + 0.2);
    this.escena.add(luz);
    if (reducido) { tapa.visible = false; return gsap.timeline(); }

    const papeles = Array.from({ length: 70 }, (_, i) => {
      const m = new Mesh(new PlaneGeometry(0.1, 0.15), new MeshStandardMaterial({
        color: new Color(COLORES[i % COLORES.length]), side: 2, roughness: 0.5 }));
      m.position.set(s.position.x, alto * 1.45, s.position.z);
      m.scale.setScalar(0.001);
      this.escena.add(m);
      return m;
    });
    const tl = gsap.timeline();
    tl.to(this, { zoom: 1.75, duration: 1.3, ease: "power3.inOut", onUpdate: () => this.ajustar() }, 0)
      .to(this.foco, { x: 0.95, y: 1.35, duration: 1.3, ease: "power3.inOut" }, 0)
      .to(s.rotation, { z: 0.09, duration: 0.07, yoyo: true, repeat: 13, ease: "sine.inOut" }, 0.55)
      .to(s.scale, { y: 1.2, duration: 0.28, ease: "power2.in" }, 1.35)
      .to(s.scale, { y: 1.45, duration: 0.7, ease: "elastic.out(1.2,.4)" }, 1.63)
      .set(s.rotation, { z: 0 }, 1.6)
      .to(tapa.position, { y: 3.4, x: 1.2, duration: 1, ease: "power3.out" }, 1.63)
      .to(tapa.rotation, { z: -3.4, x: 1.6, duration: 1.3, ease: "power2.out" }, 1.63)
      .to(tapa.scale, { x: 0.001, y: 0.001, z: 0.001, duration: 0.45, ease: "power2.in" }, 2.4)
      .to(luz.material, { opacity: 1, duration: 0.25 }, 1.63);
    papeles.forEach((m) => {
      const a = Math.random() * TAU, r = 0.6 + Math.random() * 2.4, d = 1.65 + Math.random() * 0.15;
      tl.set(m.scale, { x: 1, y: 1, z: 1 }, d)
        .to(m.position, { x: `+=${Math.cos(a) * r}`, z: `+=${Math.sin(a) * r * 0.6}`, duration: 2.4, ease: "power2.out" }, d)
        .to(m.position, { y: `+=${1.4 + Math.random() * 2.2}`, duration: 0.8, ease: "power3.out" }, d)
        .to(m.position, { y: 0.03, duration: 1.7, ease: "sine.in" }, d + 0.8)
        .to(m.rotation, { x: Math.random() * 14, y: Math.random() * 14, duration: 2.5, ease: "power1.out" }, d)
        .to(m.scale, { x: 0.001, y: 0.001, z: 0.001, duration: 0.4 }, d + 2.4);
    });
    tl.addLabel("nombre", 1.85)
      .to(luz.material, { opacity: 0.35, duration: 1.2 }, 2.4)
      .to(this, { zoom: 1, duration: 1.8, ease: "power2.inOut", onUpdate: () => this.ajustar() }, 3.1)
      .to(this.foco, { x: 0, y: 2.05, duration: 1.8, ease: "power2.inOut" }, 3.1)
      .add(() => { this.quieto = false; papeles.forEach((m) => this.escena.remove(m)); }, 4.7);
    return tl;
  }

  // La hoja crece al abrir la sorpresa: el arbol la acompana sin saltar.
  acompanar(desde, hasta, duration) {
    this.corte = desde;
    gsap.to(this, { corte: hasta, duration, ease: "power2.inOut", onUpdate: () => this.ajustar(), onComplete: () => { this.corte = null; } });
  }

  // Centra el arbol en el espacio que deja libre el panel.
  ajustar() {
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
    if (!w || !h) return;
    if (w !== this.w || h !== this.h) {
      this.w = w; this.h = h;
      this.render.setPixelRatio(Math.min(devicePixelRatio, 2));
      this.render.setSize(w, h, false);
    }
    const ancho = alLado();
    const vista = this.panel?.classList.contains("vista-panel");
    const izquierda = ancho && this.panel ? this.panel.getBoundingClientRect().right * (vista && h > 480 ? 0.55 : 1) : 0;
    const libreW = w - izquierda;
    const arriba = ancho ? 0 : 52;
    const simple = vista || this.panel?.matches(".portada-panel, :has(#cerrado:not([hidden]))");
    const corte = this.corte ?? (simple ? this.panel.getBoundingClientRect().top + scrollY : innerHeight * 0.38);
    const libreH = ancho ? h : Math.max(corte - arriba, 220);
    const porPixel = Math.max((ancho ? 8.3 : 7.3) / libreW, (ancho ? 8.2 : simple ? 7.4 : 7.1) / libreH);
    const distancia = (porPixel * h) / (2 * Math.tan((this.camara.fov * Math.PI) / 360)) / this.zoom;
    this.distancia = distancia;
    this.camara.aspect = w / h;
    this.camara.far = distancia + 40;
    this.camara.setViewOffset(w, h,
      w / 2 - (izquierda + libreW / 2), h / 2 - (arriba + libreH / 2), w, h);
  }

  #eventos() {
    const medidas = new ResizeObserver(() => this.ajustar());
    medidas.observe(this.canvas);
    if (this.panel?.matches(".vista-panel, .portada-panel, :has(#cerrado)")) medidas.observe(this.panel);
    let previo = null;
    const rayo = new Raycaster(), punto = new Vector2();
    // El lienzo queda detras: se escucha en la ventana y se ignora el contenido.
    const libre = (e) => !(e.target instanceof Element && e.target.closest(".hoja, .portada-panel, .vista-panel, header, #avisos, #tarjeta"));
    const senalar = (e) => {
      if (!libre(e)) { this.apuntado = null; return this.#ocultarRotulo(); }
      punto.set((e.clientX / this.w) * 2 - 1, -(e.clientY / this.h) * 2 + 1);
      rayo.setFromCamera(punto, this.camara);
      const toque = rayo.intersectObjects([this.giro, this.sorpresa].filter(Boolean), true)
        .find((t) => !t.object.isInstancedMesh);
      const datos = toque?.object.userData.regalo?.userData.datos;
      const texto = datos ? datos.titulo : toque?.object.userData.texto;
      this.apuntado = datos?.titulo ? datos.id : null;
      document.body.style.cursor = this.apuntado === null ? "" : "pointer";
      if (this.elegido && datos === this.elegido.userData.datos) return this.#ocultarRotulo(false);
      if (!texto) return this.#ocultarRotulo();
      const adorno = this.adornos.find((a) => a.bola === toque.object);
      if (adorno && this.senalado !== adorno && !reducido) {
        adorno.pendulo.vLado += 3;
        adorno.pendulo.vFuera += 1.5;
      }
      this.senalado = adorno;
      this.rotulo.textContent = texto;
      const mitad = this.rotulo.offsetWidth / 2 + 8;
      gsap.set(this.rotulo, { x: Math.min(Math.max(e.clientX, mitad), innerWidth - mitad), y: e.clientY - 18, xPercent: -50, yPercent: -100 });
      gsap.to(this.rotulo, { opacity: 1, duration: 0.15, overwrite: "auto" });
    };
    let inicio = null;
    addEventListener("pointerdown", (e) => {
      if (!libre(e)) return;
      previo = e.clientX;
      inicio = [e.clientX, e.clientY];
      senalar(e);
    });
    addEventListener("pointerup", (e) => {
      if (!inicio) return;
      const corto = Math.hypot(e.clientX - inicio[0], e.clientY - inicio[1]) < 8;
      inicio = null;
      if (!corto) return;
      if (this.apuntado === null) return this.soltarRegalo();
      this.#ocultarRotulo();
      this.elegirRegalo(this.apuntado);
    });
    addEventListener("keydown", (e) => { if (e.key === "Escape") this.soltarRegalo(); });
    addEventListener("pointermove", (e) => {
      if (previo === null) { if (e.pointerType === "mouse") senalar(e); return; }
      const dx = e.clientX - previo;
      previo = e.clientX;
      if (this.elegido && inicio && Math.abs(e.clientX - inicio[0]) > 8) this.soltarRegalo();
      if (this.quieto) return;
      this.vel = dx * 0.35;
      this.giro.rotation.y += dx * 0.007;
    });
    const soltar = (e) => { previo = null; if (e.type === "pointercancel") inicio = null; };
    addEventListener("pointerup", soltar);
    addEventListener("pointercancel", soltar);
    addEventListener("scroll", () => this.#ocultarRotulo(), { passive: true });
  }

  #ocultarRotulo(limpiar = true) {
    this.senalado = null;
    if (limpiar && this.apuntado === null) document.body.style.cursor = "";
    gsap.to(this.rotulo, { opacity: 0, duration: 0.15, overwrite: "auto" });
  }

  escribiendo() {
    return !alLado() && this.panel?.classList.contains("hoja") && this.panel.offsetTop < 80;
  }

  #cuadro(dt) {
    if (document.hidden) return;
    // En movil, con la tarjeta arriba para escribir, casi no se ve el arbol.
    if (this.escribiendo()) return;
    dt = Math.min(dt, 0.05);
    this.tiempo += dt;
    const t = this.tiempo;
    if (!reducido) {
      this.vel *= 0.965 ** (dt * 60);
      if (!this.quieto) this.giro.rotation.y += dt * (0.07 + this.vel * 0.25);
      this.estrella.rotation.y = -this.giro.rotation.y + Math.sin(t * 0.8) * 0.35;
      this.luces.forEach((m, i) => { m.emissiveIntensity = this.luz * (0.1 + 1.1 * (0.5 + 0.5 * Math.sin(t * 2.2 + i * Math.PI))); });
      this.#fisica(dt);
      const p = this.nieve.geometry.attributes.position;
      for (let i = 0; i < p.count; i++) {
        let y = p.getY(i) - dt * (0.28 + (i % 5) * 0.07);
        if (y < -3) y = 9;
        p.setY(i, y);
        p.setX(i, p.getX(i) + Math.sin(t * 0.6 + i) * dt * 0.09);
      }
      p.needsUpdate = true;
    }
    const d = this.distancia;
    this.camara.position.set(this.foco.x, this.foco.y + d * 0.24, this.foco.z + d * 0.97);
    this.camara.lookAt(this.foco);
    this.render.render(this.escena, this.camara);
    this.#seguirTarjeta();
  }

  // Mide el giro real, venga del arrastre, de la inercia o de una animacion.
  #fisica(dt) {
    const angulo = this.giro.rotation.y;
    const medido = (angulo - (this.anguloPrevio ?? angulo)) / dt;
    this.anguloPrevio = angulo;
    const antes = this.omega;
    this.omega += (Math.min(Math.max(medido, -9), 9) - antes) * Math.min(1, dt * 14);
    const aceleracion = (this.omega - antes) / dt;
    for (const { cuerpo, pendulo } of this.adornos) {
      oscilar(pendulo, this.omega, aceleracion, dt, Math.sin(this.tiempo * 1.1 + pendulo.fase) * 0.22);
      cuerpo.rotation.set(-pendulo.lado, 0, pendulo.fuera);
    }
    const quieto = Math.abs(this.omega) < 0.12 && Math.abs(aceleracion) < 0.05;
    for (const foco of this.focos) {
      if (quieto && enReposo(foco.pendulo)) continue;
      oscilar(foco.pendulo, this.omega, aceleracion, dt);
      this.#ponerFoco(foco);
    }
  }

  entrar() {
    if (reducido) return;
    this.niveles.forEach((m, i) => {
      gsap.from(m.scale, { x: 0.001, y: 0.001, z: 0.001, duration: 0.9, delay: 0.08 + i * 0.07, ease: "back.out(1.6)" });
    });
    gsap.from(this.estrella.scale, { x: 0.001, y: 0.001, z: 0.001, duration: 1.1, delay: 0.75, ease: "elastic.out(1,.5)" });
  }
}
