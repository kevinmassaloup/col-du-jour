"use strict";
/* Page d'un col : choix du versant, carte et profil liés, trace GPX.
   Chaque versant est une section .v de la page ; son tracé est chargé à l'affichage (/data/versants/<id>.json). */
const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const fmt = v => String(v).replace(".", ",");
const sp = n => String(n).replace(/\B(?=(\d{3})+$)/g, " ");
const col = g => g < 4 ? "#4aa3e0" : g < 6 ? "#f2c200" : g < 8 ? "#f07a1a" : g < 10 ? "#d8261c" : "var(--g10)";
const km = (a, b) => { const r = Math.PI / 180, dl = (b[1] - a[1]) * r, dn = (b[0] - a[0]) * r; const h = Math.sin(dl / 2) ** 2 + Math.cos(a[1] * r) * Math.cos(b[1] * r) * Math.sin(dn / 2) ** 2; return 2 * 6371 * Math.asin(Math.sqrt(h)); };
const track = (name, data) => window.umami?.track(name, data);
const main = $("main"), N = main.dataset.n, A = +main.dataset.a, tabs = [...document.querySelectorAll(".tabs a")], secs = [...document.querySelectorAll(".v")];
const cache = {};
let V = null;

/* Point du tracé à la distance v (m) : [lon, lat, altitude] */
const at = (F, v) => {
  const {trace, d} = F, f = d.findIndex(x => x >= v), m = f < 0 ? d.length - 1 : Math.max(1, f), r = Math.min(1, (v - d[m - 1]) / ((d[m] - d[m - 1]) || 1));
  return [0, 1, 2].map(c => trace[m - 1][c] + (trace[m][c] - trace[m - 1][c]) * r);
};

const mapDraw = V => {
  const {F, k: K, s: S, map} = V, {trace, d, carte: {bb, routes, lieux, cols = []}} = F, k = Math.cos((bb[1] + bb[3]) / 2 * Math.PI / 180), L = d[d.length - 1];
  const s = 1000 / Math.max((bb[2] - bb[0]) * k, bb[3] - bb[1]), W = (bb[2] - bb[0]) * k * s;
  const u = W / (map.clientWidth || 340), P = p => ((p[0] - bb[0]) * k * s).toFixed(1) + " " + ((bb[3] - p[1]) * s).toFixed(1);
  V.P = P;
  const flat = a => { let o = ""; for (let i = 0; i < a.length; i += 2) o += (i ? "L" : "M") + a[i] + " " + a[i + 1]; return o; };
  const line = (p, c, w) => `<path d="${p}" fill="none" stroke="${c}" stroke-width="${w}" vector-effect="non-scaling-stroke" stroke-linecap="round" stroke-linejoin="round"/>`;
  const label = (x, y, t, o = {}) => `<text x="${x}" y="${y}" font-size="${(o.size || 12) * u}" font-weight="${o.bold ? 700 : 400}" text-anchor="${o.end ? "end" : "start"}" font-family="Barlow" fill="${o.ink || "var(--soft)"}" stroke="var(--panel)" stroke-width="${3 * u}" paint-order="stroke">${esc(t)}</text>`;
  /* Tracé coloré kilomètre par kilomètre, avec le code couleur du profil */
  let i = 0, seg = "";
  K.forEach((g, n) => {
    const a = n * 1000, b = n === K.length - 1 ? L : (n + 1) * 1000, pts = [at(F, a)];
    while (i < d.length - 1 && d[i] <= a) i++;
    for (let j = i; j < d.length && d[j] < b; j++) pts.push(trace[j]);
    pts.push(at(F, b));
    seg += line("M" + pts.map(P).join("L"), col(g), 4.5);
  });
  /* Bornes kilométriques le long du tracé */
  const step = L > 20000 ? 5 : L > 8000 ? 2 : 1;
  let kms = "";
  for (let n = step; n * 1000 < L - 400; n += step) {
    const q = P(at(F, n * 1000)).split(" ");
    kms += `<circle cx="${q[0]}" cy="${q[1]}" r="${8 * u}" fill="var(--card)" stroke="var(--ink)" stroke-width="${1.2 * u}"/><text x="${q[0]}" y="${+q[1] + 3.8 * u}" font-size="${10 * u}" font-weight="700" text-anchor="middle" font-family="Barlow" fill="var(--ink)">${n}</text>`;
  }
  const a = P(trace[0]).split(" "), b = P(trace[trace.length - 1]).split(" ");
  const pin = (q, fill, ink, t) => `<circle cx="${q[0]}" cy="${q[1]}" r="${10 * u}" fill="${fill}" stroke="var(--card)" stroke-width="${2 * u}"/><text x="${q[0]}" y="${+q[1] + 4.5 * u}" font-size="${12 * u}" text-anchor="middle" font-weight="700" font-family="Barlow" fill="${ink}">${t}</text>`;
  /* Nom d'un repère posé dans le prolongement de la route, sans sortir de la carte */
  const side = (q, from, t, o) => {
    const f = P(from).split(" "), dx = q[0] - f[0], dy = q[1] - f[1], w = t.length * 6.8 * (o.size || 12) / 12 * u;
    let e = dx < 0, up = -dy > Math.abs(dx);
    if ((!e && +q[0] + 14 * u + w > W) || (e && q[0] - 14 * u - w < 0)) { e = !e; up = true; }
    const y = +q[1] + (up ? -14 : dy > Math.abs(dx) ? 24 : 4) * u;
    return label(+q[0] + (e ? -14 : 14) * u, y, t, Object.assign({end: e}, o));
  };
  map.innerHTML = [3, 2, 1, 0].map(c => line(routes[c].map(flat).join(""), `var(--r${c})`, [3, 2.2, 1.6, 1][c])).join("") +
    line("M" + trace.map(P).join("L"), "var(--card)", 8) + seg + kms +
    lieux.map(l => `<circle cx="${l[0]}" cy="${l[1]}" r="${2.5 * u}" fill="var(--soft)"/>` + label(l[0] + 5 * u, l[1] - 4 * u, l[2])).join("") +
    cols.map(c => `<path d="M${c[0]} ${c[1] - 6 * u}l${5 * u} ${9 * u}h${-10 * u}z" fill="var(--ink)"/>` + (c[0] > W * .65 ? label(c[0] - 8 * u, c[1] + 3 * u, c[2], {ink: "var(--ink)", end: true}) : label(c[0] + 8 * u, c[1] + 3 * u, c[2], {ink: "var(--ink)"}))).join("") +
    pin(a, "var(--ink)", "var(--bg)", "D") + pin(b, "var(--sign)", "#1a1a12", "A") +
    side(a, at(F, Math.min(800, L / 4)), S, {bold: true, ink: "var(--ink)", size: 13}) + side(b, at(F, L - Math.min(800, L / 4)), `${N} · ${sp(A)} m`, {bold: true, ink: "var(--ink)", size: 13}) +
    `<circle class="dot" r="${7 * u}" fill="var(--sign)" stroke="var(--ink)" stroke-width="${2.5 * u}" visibility="hidden"/>`;
};

const profDraw = V => {
  const {F, k: K, prof} = V, {trace, d} = F, W = prof.clientWidth || 340, H = 170, pl = 40, pr = 8, pt = 18, pb = 22, L = d[d.length - 1];
  const zs = trace.map(p => p[2]), lo = Math.floor(Math.min(...zs) / 100) * 100, hi = Math.ceil(Math.max(...zs) / 100) * 100;
  const X = v => pl + v / L * (W - pl - pr), Y = z => pt + (hi - z) / (hi - lo) * (H - pt - pb);
  Object.assign(V, {X, Y, pl, pr, W});
  /* Aire colorée kilomètre par kilomètre */
  const z = v => { const m = d.findIndex(x => x >= v); return m <= 0 ? zs[0] : zs[m - 1] + (zs[m] - zs[m - 1]) * (v - d[m - 1]) / (d[m] - d[m - 1]); };
  let o = "", i = 0;
  K.forEach((g, n) => {
    const a = n * 1000, b = n === K.length - 1 ? L : (n + 1) * 1000, pts = [];
    while (i < d.length - 1 && d[i + 1] <= a) i++;
    for (let j = i; j < d.length && d[j] <= b; j++) pts.push([d[j], zs[j]]);
    if (!pts.length || pts[0][0] > a) pts.unshift([a, z(a)]);
    if (pts[pts.length - 1][0] < b) pts.push([b, z(b)]);
    o += `<path d="M${X(a)},${H - pb}${pts.map(p => `L${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("")}L${X(b)},${H - pb}Z" fill="${col(g)}"/>`;
  });
  o += `<polyline points="${trace.map((p, j) => X(d[j]).toFixed(1) + "," + Y(p[2]).toFixed(1)).join(" ")}" fill="none" stroke="var(--ink)" stroke-width="2" stroke-linejoin="round"/>`;
  [lo, hi].forEach(z => { o += `<line x1="${pl}" x2="${W - pr}" y1="${Y(z)}" y2="${Y(z)}" stroke="var(--line)"/><text x="${pl - 5}" y="${Y(z) - 3}" font-size="12" text-anchor="end" font-family="Barlow" fill="var(--soft)">${sp(z)}</text>`; });
  const step = L > 20000 ? 5 : L > 10000 ? 2 : 1;
  for (let k = 0, last = -99; k * 1000 <= L; k += step) {
    const x = X(k * 1000), right = x > W - 24;
    if ((right ? x - 34 : x - 17) - last < 8) continue;
    o += `<text x="${x}" y="${H - 6}" font-size="12" text-anchor="${right ? "end" : "middle"}" font-family="Barlow" fill="var(--soft)">${k} km</text>`;
    last = right ? x : x + 17;
  }
  o += `<g class="cur" visibility="hidden"><line y1="${pt}" y2="${H - pb}" stroke="var(--ink)" stroke-width="1.5"/><circle r="5" fill="var(--sign)" stroke="var(--ink)" stroke-width="2"/></g>`;
  prof.setAttribute("viewBox", `0 0 ${W} ${H}`); prof.innerHTML = o;
  prof.setAttribute("aria-valuemax", Math.round(L / 100) / 10);
};

/* Curseur commun au profil et à la carte, à la distance v (m) */
const seek = (V, v) => {
  const {F, k: K, prof, map, read} = V, L = F.d[F.d.length - 1];
  v = Math.max(0, Math.min(L, v)); V.v = v;
  const p = at(F, v), g = K[Math.min(K.length - 1, Math.floor(v / 1000))], kk = Math.round(v / 100) / 10;
  const c = $(".cur", prof), dot = $(".dot", map), q = V.P(p).split(" ");
  c.setAttribute("transform", `translate(${V.X(v)},0)`); c.lastChild.setAttribute("cy", V.Y(p[2])); c.setAttribute("visibility", "visible");
  dot.setAttribute("cx", q[0]); dot.setAttribute("cy", q[1]); dot.setAttribute("visibility", "visible");
  read.innerHTML = `km ${fmt(kk.toFixed(1))} · ${sp(Math.round(p[2]))} m · ${fmt(g.toFixed(1))} % <span>sur ce kilomètre</span>`;
  prof.setAttribute("aria-valuenow", kk); prof.setAttribute("aria-valuetext", `kilomètre ${fmt(kk)}, ${Math.round(p[2])} mètres`);
};
const draw = V => { mapDraw(V); profDraw(V); if (V.v != null) seek(V, V.v); };

/* Versant affiché : tracé chargé une fois, recalé sur la longueur officielle du versant */
const show = (id, push) => {
  const el = secs.find(s => s.id === id) || secs[0];
  secs.forEach(s => s.classList.toggle("on", s === el));
  tabs.forEach(t => t.setAttribute("aria-current", t.hash === "#" + el.id ? "true" : "false"));
  if (push) history.replaceState(null, "", "#" + el.id);
  if (cache[el.id]) { V = cache[el.id]; draw(V); return; }
  const v = {el, id: el.dataset.id, s: el.dataset.s, l: +el.dataset.l, k: JSON.parse(el.dataset.k), map: $(".map", el), prof: $(".fprof", el), read: $(".read", el)};
  fetch(`/data/versants/${v.id}.json`)
    .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(j => {
      const d = [0];
      for (let i = 1; i < j.trace.length; i++) d.push(d[i - 1] + km(j.trace[i - 1], j.trace[i]) * 1000);
      const f = v.l * 1000 / d[d.length - 1];
      v.F = Object.assign(j, {d: d.map(x => x * f)});
      cache[el.id] = v;
      if (el.classList.contains("on")) { V = v; draw(v); }
    })
    .catch(() => { v.read.textContent = "La carte n'a pas pu être chargée. Recharge la page."; });
};

secs.forEach(el => {
  const prof = $(".fprof", el);
  const scrub = e => { if (!V || V.el !== el) return; const r = prof.getBoundingClientRect(), x = (e.clientX - r.left) / r.width * V.W; seek(V, (x - V.pl) / (V.W - V.pl - V.pr) * V.F.d[V.F.d.length - 1]); };
  prof.addEventListener("pointerdown", scrub);
  prof.addEventListener("pointermove", e => { if (e.pointerType === "mouse" || e.buttons) scrub(e); });
  prof.addEventListener("keydown", e => {
    if (!V || V.el !== el) return;
    const s = {ArrowRight: 500, ArrowUp: 500, ArrowLeft: -500, ArrowDown: -500}[e.key];
    if (e.key === "Home" || e.key === "End") { e.preventDefault(); seek(V, e.key === "Home" ? 0 : Infinity); }
    else if (s) { e.preventDefault(); seek(V, (V.v || 0) + s); }
  });
  /* GPX 1.1 du versant, généré à partir du tracé */
  $(".gpx", el).addEventListener("click", () => {
    if (!V || V.el !== el) return;
    const name = `${N} depuis ${V.s}`;
    const gpx = `<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="Le Col du jour (lecoldujour.fr)" xmlns="http://www.topografix.com/GPX/1/1">
<metadata><name>${esc(name)}</name><desc>${esc(`${el.dataset.f}. Tracé dérivé des données © contributeurs OpenStreetMap, sous licence ODbL (https://www.openstreetmap.org/copyright). Altitudes : IGN, RGE ALTI (Licence Ouverte 2.0).`)}</desc><copyright author="contributeurs OpenStreetMap"><license>https://opendatacommons.org/licenses/odbl/1-0/</license></copyright><link href="https://lecoldujour.fr/cols/${main.dataset.id}/"><text>Le Col du jour</text></link></metadata>
<trk><name>${esc(name)}</name><trkseg>
${V.F.trace.map(p => `<trkpt lat="${p[1]}" lon="${p[0]}"><ele>${p[2]}</ele></trkpt>`).join("\n")}
</trkseg></trk>
</gpx>
`;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([gpx], {type: "application/gpx+xml"}));
    a.download = `lecoldujour-${V.id}.gpx`;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    track("gpx-telecharge", {col: N, versant: V.s});
  });
});
tabs.forEach(t => t.addEventListener("click", e => { e.preventDefault(); show(t.hash.slice(1), true); }));
new ResizeObserver(() => { if (V) draw(V); }).observe(main);
show(location.hash.slice(1));

/* Passage annoncé au prochain Tour : affiché jusqu'au soir de l'étape */
document.querySelectorAll("[data-fin]").forEach(p => { if (new Date(p.dataset.fin + "T23:59:59") < new Date()) p.remove(); });
