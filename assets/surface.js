// Surface 3D interactive du prix et des grecques d'une option (Black-Scholes-Merton).
// Tout est calculé dans le navigateur : aucune requête au serveur pendant l'exploration.
// Mêmes formules et mêmes conventions que pricer/greeks.py (testé dans tests/test_surface.py).

const phi = (x) => Math.exp((-x * x) / 2) / Math.sqrt(2 * Math.PI);

// Fonction de répartition normale (Hart, 1968 ; précision ~1e-14).
export function N(x) {
  const a = Math.abs(x);
  let p = 0;
  if (a < 37) {
    const e = Math.exp((-a * a) / 2);
    if (a < 7.07106781186547) {
      let n = 3.52624965998911e-2 * a + 0.700383064443688;
      for (const c of [6.37396220353165, 33.912866078383, 112.079291497871, 221.213596169931, 220.206867912376]) n = n * a + c;
      let d = 8.83883476483184e-2 * a + 1.75566716318264;
      for (const c of [16.064177579207, 86.7807322029461, 296.564248779674, 637.333633378831, 793.826512519948, 440.413735824752]) d = d * a + c;
      p = (e * n) / d;
    } else {
      const f = a + 1 / (a + 2 / (a + 3 / (a + 4 / (a + 0.65))));
      p = e / f / 2.506628274631;
    }
  }
  return x > 0 ? 1 - p : p;
}

export function grandeurs({ S, K, r, q, vol, T, call }) {
  const w = call ? 1 : -1, rt = Math.sqrt(T), v = vol * rt;
  const d1 = (Math.log(S / K) + (r - q + (vol * vol) / 2) * T) / v, d2 = d1 - v;
  const sq = S * Math.exp(-q * T), kr = K * Math.exp(-r * T), n1 = N(w * d1), n2 = N(w * d2);
  return {
    prix: w * (sq * n1 - kr * n2),
    delta: w * Math.exp(-q * T) * n1,
    gamma: (Math.exp(-q * T) * phi(d1)) / (S * v),
    vega: (sq * phi(d1) * rt) / 100,
    theta: ((-sq * phi(d1) * vol) / (2 * rt) - w * r * kr * n2 + w * q * sq * n1) / 365,
  };
}

const NX = 30, NY = 18;
const NOMS = { prix: "Prix", delta: "Delta", gamma: "Gamma", vega: "Vega", theta: "Theta" };
const fmt = (x, d) => x.toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });

function demarrer(racine) {
  const cv = racine.querySelector("canvas"), ctx = cv.getContext("2d");
  const lecture = racine.querySelector(".lecture"), curseur = racine.querySelector("input");
  const sigma = racine.querySelector("output");
  const reduit = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const etat = { grecque: "prix", call: true, lacet: 0.8, elev: 0.5, t: 0, libre: false, survol: null, visible: true };
  let p = null, noeuds = [], cible = [], z = [], ecran = [], image = 0, prise = null;

  const point = (i, j) => ({ S: p.K * (0.6 + (0.8 * i) / (NX - 1)), T: p.Tmax * (0.03 + (0.97 * j) / (NY - 1)) });

  function calculer() {
    const vals = [];
    noeuds = [];
    for (let i = 0; i < NX; i++) for (let j = 0; j < NY; j++) {
      const { S, T } = point(i, j);
      const x = grandeurs({ ...p, S, T, call: etat.call })[etat.grecque];
      noeuds.push({ S, T, x });
      vals.push(x);
    }
    const lo = Math.min(...vals), hi = Math.max(...vals);
    cible = vals.map((x) => (hi - lo < 1e-14 ? 0 : (x - lo) / (hi - lo)));
    if (z.length !== cible.length || reduit) z = cible.slice();
    lire();
    demander();
  }

  function lire() {
    const n = etat.survol === null ? { S: p.S, T: p.T, x: grandeurs({ ...p, call: etat.call })[etat.grecque] } : noeuds[etat.survol];
    const d = etat.grecque === "prix" ? 2 : 4;
    lecture.textContent = `S ${fmt(n.S, 1)}   T ${fmt(n.T, 2)}   ${NOMS[etat.grecque]} ${fmt(n.x, d)}`;
  }

  function dessiner() {
    const w = cv.clientWidth, h = cv.clientHeight, dpr = devicePixelRatio || 1;
    if (!w || !h) return;
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
      cv.width = Math.round(w * dpr);
      cv.height = Math.round(h * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    const a = etat.lacet + (etat.libre || reduit ? 0 : 0.28 * Math.sin(etat.t));
    const ca = Math.cos(a), sa = Math.sin(a), ce = Math.cos(etat.elev), se = Math.sin(etat.elev);
    const k = Math.min(w * 0.7, h * 0.92);
    const projeter = (x, y, zz) => {
      const X = x * ca - y * sa, Y = x * sa + y * ca, Z = 0.72 * zz - 0.36;
      const f = 2.6 / (2.6 + Y * ce + Z * se);
      return [w / 2 + k * X * f, h / 2 + k * (Y * se - Z * ce) * f, Y];
    };
    const sx = (i) => i / (NX - 1) - 0.5, sy = (j) => j / (NY - 1) - 0.5;
    ecran = z.map((zz, n) => projeter(sx(Math.floor(n / NY)), sy(n % NY), zz));
    const faces = [];
    for (let i = 0; i < NX - 1; i++) for (let j = 0; j < NY - 1; j++) {
      const n = i * NY + j, c = [n, n + 1, n + NY + 1, n + NY];
      faces.push([c, c.reduce((s, m) => s + ecran[m][2], 0), c.reduce((s, m) => s + z[m], 0) / 4]);
    }
    faces.sort((u, v) => v[1] - u[1]); // les plus lointaines d'abord
    ctx.lineWidth = 0.8;
    for (const [c, , m] of faces) {
      ctx.beginPath();
      c.forEach((n, i) => (i ? ctx.lineTo(ecran[n][0], ecran[n][1]) : ctx.moveTo(ecran[n][0], ecran[n][1])));
      ctx.closePath();
      ctx.fillStyle = `rgb(${12 + 70 * m}, ${15 + 86 * m}, ${13 + 14 * m})`;
      ctx.fill();
      ctx.strokeStyle = `rgba(200, 241, 53, ${0.2 + 0.65 * m})`;
      ctx.stroke();
    }
    // Repère : position de l'option choisie, ou point survolé.
    let marque = null;
    if (etat.survol !== null) marque = ecran[etat.survol];
    else {
      const i = ((p.S / p.K - 0.6) / 0.8) * (NX - 1), j = ((p.T / p.Tmax - 0.03) / 0.97) * (NY - 1);
      if (i >= 0 && i <= NX - 1 && j >= 0 && j <= NY - 1) marque = ecran[Math.round(i) * NY + Math.round(j)];
    }
    if (marque) {
      ctx.beginPath();
      ctx.arc(marque[0], marque[1], 5, 0, 2 * Math.PI);
      ctx.fillStyle = "#EDEDEF";
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#08090A";
      ctx.stroke();
    }
  }

  function boucle() {
    image = 0;
    let bouge = false;
    z = z.map((x, n) => {
      const e = cible[n] - x;
      if (Math.abs(e) < 1e-3) return cible[n];
      bouge = true;
      return x + 0.16 * e;
    });
    if (!etat.libre && !reduit) {
      etat.t += 0.006;
      bouge = true;
    }
    dessiner();
    if (bouge) demander();
  }
  function demander() {
    if (!image && etat.visible) image = requestAnimationFrame(boucle);
  }

  cv.addEventListener("pointerdown", (e) => {
    if (!etat.libre) etat.lacet += reduit ? 0 : 0.28 * Math.sin(etat.t);
    etat.libre = true;
    prise = [e.clientX, e.clientY];
    cv.setPointerCapture(e.pointerId);
  });
  cv.addEventListener("pointermove", (e) => {
    if (prise) {
      etat.lacet -= (e.clientX - prise[0]) * 0.008;
      etat.elev = Math.min(1.3, Math.max(0.1, etat.elev + (e.clientY - prise[1]) * 0.006));
      prise = [e.clientX, e.clientY];
    } else {
      const c = cv.getBoundingClientRect(), x = e.clientX - c.left, y = e.clientY - c.top;
      let mieux = 400;
      etat.survol = null;
      ecran.forEach(([u, v], n) => {
        const d = (u - x) ** 2 + (v - y) ** 2;
        if (d < mieux) [mieux, etat.survol] = [d, n];
      });
      lire();
    }
    demander();
  });
  for (const nom of ["pointerup", "pointercancel"]) cv.addEventListener(nom, () => (prise = null));
  cv.addEventListener("pointerleave", () => {
    etat.survol = null;
    lire();
    demander();
  });
  racine.querySelectorAll("button").forEach((b) =>
    b.addEventListener("click", () => {
      if (b.dataset.g) etat.grecque = b.dataset.g;
      else etat.call = b.dataset.o === "call";
      marquer();
      calculer();
    })
  );
  curseur.addEventListener("input", () => {
    p.vol = curseur.value / 100;
    sigma.textContent = `${curseur.value} %`;
    calculer();
  });
  function marquer() {
    racine.querySelectorAll("button").forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.g ? b.dataset.g === etat.grecque : (b.dataset.o === "call") === etat.call))
    );
  }

  const vue = new IntersectionObserver(([e]) => {
    etat.visible = e.isIntersecting;
    demander();
  });
  vue.observe(cv);
  const taille = new ResizeObserver(demander);
  taille.observe(cv);

  return {
    recevoir(d) {
      p = { ...d, vol: Math.min(1, Math.max(0.05, d.vol)), Tmax: d.T };
      curseur.value = Math.round(p.vol * 100);
      sigma.textContent = `${curseur.value} %`;
      marquer();
      calculer();
    },
    arreter() {
      cancelAnimationFrame(image);
      vue.disconnect();
      taille.disconnect();
    },
  };
}

const instances = new WeakMap();

export default function ({ data, parentElement }) {
  let inst = instances.get(parentElement);
  if (!inst) {
    inst = { ...demarrer(parentElement), dernier: "" };
    instances.set(parentElement, inst);
  }
  const cle = JSON.stringify(data);
  if (cle !== inst.dernier) {
    inst.dernier = cle;
    inst.recevoir(data);
  }
  return () => {
    inst.arreter();
    instances.delete(parentElement);
  };
}
