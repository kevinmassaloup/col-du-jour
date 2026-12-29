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
const cache = {}, ctx = document.createElement("canvas").getContext("2d");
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
  const step = L > 20000 ? 5 : L > 8000 ? 2 : 1, H = (bb[3] - bb[1]) * s, taken = [];
  const box = (x, y, r) => taken.push([x - r, y - r, x + r, y + r]);
  const a = P(trace[0]).split(" ").map(Number), b = P(trace[trace.length - 1]).split(" ").map(Number);
  box(...a, 11 * u); box(...b, 11 * u); cols.forEach(c => box(c[0], c[1], 6 * u));
  const hit = r => taken.some(q => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1]);
  let kms = "";
  for (let n = step; n * 1000 < L - 400; n += step) {
    const q = P(at(F, n * 1000)).split(" ").map(Number), r = 11 * u;
    if (hit([q[0] - r, q[1] - r, q[0] + r, q[1] + r])) continue;
    box(q[0], q[1], r);
    kms += `<circle cx="${q[0]}" cy="${q[1]}" r="${8 * u}" fill="var(--card)" stroke="var(--ink)" stroke-width="${1.2 * u}"/><text x="${q[0]}" y="${q[1] + 3.8 * u}" font-size="${10 * u}" font-weight="700" text-anchor="middle" font-family="Barlow" fill="var(--ink)">${n}</text>`;
  }
  /* Le tracé lui-même : les noms évitent de le recouvrir */
  const road = [];
  for (let v = 0; v <= L; v += 8 * u / s * 111000) { const q = P(at(F, v)).split(" ").map(Number); road.push([q[0] - 3 * u, q[1] - 3 * u, q[0] + 3 * u, q[1] + 3 * u]); }
  const pin = (q, fill, ink, t) => `<circle cx="${q[0]}" cy="${q[1]}" r="${10 * u}" fill="${fill}" stroke="var(--card)" stroke-width="${2 * u}"/><text x="${q[0]}" y="${q[1] + 4.5 * u}" font-size="${12 * u}" text-anchor="middle" font-weight="700" font-family="Barlow" fill="${ink}">${t}</text>`;
  /* Étiquettes posées une à une : chacune prend la première place libre (ni borne, ni repère, ni autre nom, ni bord de carte) */
  const place = (t, spots, o = {}, keep) => {
    const z = (o.size || 12) * u;
    ctx.font = `${o.bold ? 700 : 400} ${o.size || 12}px Barlow`;
    const w = (ctx.measureText(t).width + 3) * u;
    const rect = ([x, y, end]) => [end ? x - w : x, y - .95 * z, end ? x : x + w, y + .3 * z];
    const free = r => r[0] >= 2 * u && r[2] <= W - 2 * u && r[1] >= 2 * u && r[3] <= H - 2 * u && !hit(r) && !road.some(q => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1]);
    let c = spots.find(p => free(rect(p)));
    if (!c && keep) { /* Faute de place libre : la position, ramenée dans le cadre, qui recouvre le moins les autres */
      const inside = p => { const r = rect(p); return [p[0] + Math.max(0, 2 * u - r[0]) - Math.max(0, r[2] - W + 2 * u), p[1] + Math.max(0, 2 * u - r[1]) - Math.max(0, r[3] - H + 2 * u), p[2]]; };
      const cost = r => taken.reduce((m, q) => m + Math.max(0, Math.min(r[2], q[2]) - Math.max(r[0], q[0])) * Math.max(0, Math.min(r[3], q[3]) - Math.max(r[1], q[1])), 0);
      c = spots.map(inside).reduce((m, p) => cost(rect(p)) < cost(rect(m)) ? p : m);
    }
    if (!c) return "";
    taken.push(rect(c));
    return label(c[0], c[1], t, Object.assign({end: c[2]}, o));
  };
  /* Départ et sommet : d'abord dans le prolongement de la route, sinon de l'autre côté, au-dessus ou en dessous */
  const ends = (q, from, t) => {
    const f = P(from).split(" "), dx = q[0] - f[0], dy = q[1] - f[1], e = dx < 0, dn = dy > Math.abs(dx), x = 14 * u;
    const ys = dn ? [24, 4, -14] : -dy > Math.abs(dx) ? [-14, 4, 24] : [4, -14, 24];
    const spots = [];
    ys.forEach(y => [e, !e].forEach(m => spots.push([q[0] + (m ? -x : x), q[1] + y * u, m])));
    const o = {bold: true, ink: "var(--ink)", size: 13};
    return t.slice(0, -1).reduce((r, x) => r || place(x, spots, o), "") || place(t[t.length - 1], spots, o, true);
  };
  /* Nom du sommet avec son altitude ; s'il ne tient nulle part, le nom seul, puis sans « Col de » */
  const court = N.replace(/^(Col|Port|Cime|Pas|Côte) (de la |de l'|du |des |de |d')/, "");
  const names = ends(b, at(F, L - Math.min(800, L / 4)), [`${N} · ${sp(A)} m`, N, court]) + ends(a, at(F, Math.min(800, L / 4)), [S]) +
    cols.map(c => place(c[2], [[c[0] + 8 * u, c[1] + 3 * u, false], [c[0] - 8 * u, c[1] + 3 * u, true], [c[0] - 8 * u, c[1] - 9 * u, true], [c[0] + 8 * u, c[1] - 9 * u, false], [c[0] - 8 * u, c[1] + 15 * u, true], [c[0] + 8 * u, c[1] + 15 * u, false]], {ink: "var(--ink)"})).join("") +
    lieux.map(l => {
      const t = place(l[2], [[l[0] + 5 * u, l[1] - 4 * u, false], [l[0] - 5 * u, l[1] - 4 * u, true], [l[0] + 5 * u, l[1] + 12 * u, false], [l[0] - 5 * u, l[1] + 12 * u, true]]);
      if (t) box(l[0], l[1], 3 * u);
      return t && `<circle cx="${l[0]}" cy="${l[1]}" r="${2.5 * u}" fill="var(--soft)"/>` + t;
    }).join("");
  map.innerHTML = [3, 2, 1, 0].map(c => line(routes[c].map(flat).join(""), `var(--r${c})`, [3, 2.2, 1.6, 1][c])).join("") +
    line("M" + trace.map(P).join("L"), "var(--card)", 8) + seg + kms +
    cols.map(c => `<path d="M${c[0]} ${c[1] - 6 * u}l${5 * u} ${9 * u}h${-10 * u}z" fill="var(--ink)"/>`).join("") + names +
    pin(a, "var(--ink)", "var(--bg)", "D") + pin(b, "var(--sign)", "#1a1a12", "A") +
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
/* Météo « Radio Tour » : Open-Meteo au sommet et au pied de chaque versant, chargée à l'approche du bloc */
const met = $("#meteo"), mbody = $(".mbody", met);
let W = null;
const CLOUD = "M7 14h10a4 4 0 0 0 0-8a6 6 0 0 0-11.5 1.5A3.3 3.3 0 0 0 7 14z";
const ICON = {
  sun: "M12 7a5 5 0 1 0 0 10a5 5 0 1 0 0-10M12 1v2M12 21v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M1 12h2M21 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4",
  cloud: "M7 18h10a4 4 0 0 0 0-8a6 6 0 0 0-11.5 1.5A3.3 3.3 0 0 0 7 18z",
  fog: "M4 9h16M6 13h12M4 17h16",
  rain: CLOUD + "M8 17l-1 3M12 17l-1 3M16 17l-1 3",
  snow: CLOUD + "M8 18v.01M12 18v.01M16 18v.01M10 21v.01M14 21v.01",
  storm: CLOUD + "M12 15l-2 4h4l-2 3"
};
/* Codes météo de l'OMS utilisés par Open-Meteo */
const sky = c => c === 0 ? ["Ciel dégagé", "sun"] : c === 1 ? ["Plutôt dégagé", "sun"] : c === 2 ? ["Nuageux", "cloud"] : c === 3 ? ["Couvert", "cloud"] : c < 50 ? ["Brouillard", "fog"] : c < 60 ? ["Bruine", "rain"] : c < 70 ? ["Pluie", "rain"] : c < 80 ? ["Neige", "snow"] : c < 85 ? ["Averses", "rain"] : c < 90 ? ["Averses de neige", "snow"] : ["Orage", "storm"];
const icon = (k, n, label) => `<svg ${label ? `role="img" aria-label="${label}"` : 'aria-hidden="true"'} width="${n}" height="${n}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${ICON[k]}"/></svg>`;
const deg = t => String(Math.round(t)).replace("-", "\u2212") + "°";
const FROM = ["du nord", "du nord-est", "d'est", "du sud-est", "du sud", "du sud-ouest", "d'ouest", "du nord-ouest"];
const from = d => FROM[Math.round(d / 45) % 8];
const meteo = () => {
  if (!W || !V) return;
  const i = secs.indexOf(V.el), som = W[0], pied = W[i + 1], cap = +V.el.dataset.cap;
  /* Vent rapporté à l'axe général de la montée : il souffle de wd, le coureur va vers cap */
  const x = Math.abs(((som.current.wind_direction_10m - cap) % 360 + 540) % 360 - 180);
  const feel = som.current.wind_speed_10m < 2 ? "Pas un souffle" : x <= 45 ? "Vent de face" : x >= 135 ? "Vent dans le dos" : "Vent de côté";
  const card = (where, m) => { const k = sky(m.current.weather_code); return `<div><small>${where}</small><span>${icon(k[1], 30)}<b class="big">${deg(m.current.temperature_2m)}</b></span><em>${k[0]}</em><small>${m.current.wind_speed_10m < 2 ? "Pas de vent" : `${Math.round(m.current.wind_speed_10m)} km/h, vent ${from(m.current.wind_direction_10m)}`}</small></div>`; };
  const d = som.daily, q = pied.daily;
  mbody.innerHTML = `<div class="now">${card(`Au pied, ${esc(V.s)}, ${sp(V.el.dataset.z0)} m`, pied)}${card(`Au sommet, ${sp(A)} m`, som)}</div>
<p class="feel"><b>${feel}</b> <span>au sommet en ce moment, sur l'axe général de la montée depuis ${esc(V.s)}.</span></p>
<ol class="fc">${d.time.map((t, j) => { const k = sky(d.weather_code[j]), day = new Date(t + "T12:00"); return `<li><b>${j ? day.toLocaleDateString("fr-FR", {weekday: "short", day: "numeric"}).replace(/^./, c => c.toUpperCase()) : "Auj."}</b>${icon(k[1], 24, k[0])}<span><span><i>Pied</i> ${deg(q.temperature_2m_min[j])} / ${deg(q.temperature_2m_max[j])}</span><span><i>Sommet</i> <b>${deg(d.temperature_2m_min[j])} / ${deg(d.temperature_2m_max[j])}</b></span></span><span><span>${d.precipitation_sum[j] >= .1 ? fmt(d.precipitation_sum[j].toFixed(1)) + " mm" : "Sec"}</span><i>${Math.round(d.wind_speed_10m_max[j])} km/h (${Math.round(d.wind_gusts_10m_max[j])})</i></span></li>`; }).join("")}</ol>`;
};
new IntersectionObserver((es, o) => {
  if (!es[0].isIntersecting) return;
  o.disconnect();
  const P = JSON.parse(met.dataset.pts), list = k => P.map(p => p[k]).join(",");
  fetch(`https://api.open-meteo.com/v1/forecast?latitude=${list(0)}&longitude=${list(1)}&elevation=${list(2)}&current=temperature_2m,weather_code,wind_speed_10m,wind_direction_10m&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max,wind_gusts_10m_max&timezone=Europe%2FParis&forecast_days=7`)
    .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(j => { W = j; meteo(); })
    .catch(() => { mbody.classList.add("err"); mbody.innerHTML = "<p>Radio Tour ne répond pas pour le moment. Réessaie un peu plus tard.</p>"; });
}, {rootMargin: "400px"}).observe(met);

const draw = V => { mapDraw(V); profDraw(V); if (V.v != null) seek(V, V.v); };

/* Versant affiché : tracé chargé une fois, recalé sur la longueur officielle du versant */
const show = (id, push) => {
  const el = secs.find(s => s.id === id) || secs[0];
  secs.forEach(s => s.classList.toggle("on", s === el));
  tabs.forEach(t => t.setAttribute("aria-current", t.hash === "#" + el.id ? "true" : "false"));
  if (push) history.replaceState(null, "", "#" + el.id);
  if (cache[el.id]) { V = cache[el.id]; draw(V); meteo(); return; }
  const v = {el, id: el.dataset.id, s: el.dataset.s, l: +el.dataset.l, k: JSON.parse(el.dataset.k), map: $(".map", el), prof: $(".fprof", el), read: $(".read", el)};
  fetch(`/data/versants/${v.id}.json`)
    .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(j => {
      const d = [0];
      for (let i = 1; i < j.trace.length; i++) d.push(d[i - 1] + km(j.trace[i - 1], j.trace[i]) * 1000);
      const f = v.l * 1000 / d[d.length - 1];
      v.F = Object.assign(j, {d: d.map(x => x * f)});
      cache[el.id] = v;
      if (el.classList.contains("on")) { V = v; draw(v); meteo(); }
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
    track("gpx-telecharge", {versant: V.s});
    /* Première trace téléchargée : date gardée pour le badge « Dans la musette » du jeu (app.js) */
    try { if (!localStorage.getItem("cdj-gpx")) { const d = new Date(); localStorage.setItem("cdj-gpx", `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`); } } catch (e) { /* stockage indisponible */ }
  });
});
tabs.forEach(t => t.addEventListener("click", e => { e.preventDefault(); show(t.hash.slice(1), true); }));
/* Tableau « face à face », sous les versants : on affiche le versant choisi et on remonte jusqu'à lui */
document.querySelectorAll(".t a").forEach(t => t.addEventListener("click", e => { e.preventDefault(); show(t.hash.slice(1), true); $(".v.on").scrollIntoView(); }));
new ResizeObserver(() => { if (V) draw(V); }).observe(main);
show(location.hash.slice(1));

/* « Je l'ai grimpé » : le col, quel que soit le versant */
CARNET.bouton($(".gr"), main.dataset.id, "fiche");

/* Partage de la fiche, sur le versant affiché : menu de partage du système sur mobile, copie du lien ailleurs */
const share = $(".share"), shareLab = share.lastElementChild;
if (new URLSearchParams(location.search).has("partage")) { track("arrivee-partage-col", {col: N}); history.replaceState(null, "", location.pathname + location.hash); }
share.addEventListener("click", async () => {
  const el = $(".v.on"), url = `https://lecoldujour.fr/cols/${main.dataset.id}/?partage` + (secs.length > 1 ? "#" + el.id : "");
  const text = `${N} depuis ${el.dataset.s} : ${el.dataset.f}. Profil, pentes et trace GPX sur Le Col du jour.`;
  if (navigator.share && matchMedia("(pointer: coarse)").matches) {
    try { await navigator.share({title: N, text, url}); track("partage-col", {col: N}); } catch (e) { /* partage annulé */ }
    return;
  }
  try { await navigator.clipboard.writeText(url); shareLab.textContent = "Lien copié !"; track("partage-col", {col: N}); } catch (e) { shareLab.textContent = "Copie impossible ici"; }
  setTimeout(() => { shareLab.textContent = "Partager ce col"; }, 2200);
});

/* Invitation au jeu : profil du jour, chargé quand elle approche de l'écran (les mêmes fichiers servent ensuite au jeu).
   Retirée si la partie du jour est finie, et sur la fiche du col du jour, qui donne déjà la réponse. */
const jeux = [...document.querySelectorAll(".jeu")], json = f => fetch(f).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
const profilDuJour = async () => {
  const [cal, {cols}] = await Promise.all([json("/data/calendrier.json"), json("/data/cols.json")]);
  const n = Math.max(1, Math.round((new Date().setHours(0, 0, 0, 0) - new Date(cal.debut + "T00:00")) / 864e5) + 1), id = cal.versants[(n - 1) % cal.versants.length];
  let fini = false;
  try { fini = JSON.parse(localStorage.getItem("cdj-v5"))?.days?.[n]?.done; } catch (e) { /* stockage indisponible */ }
  if (fini || secs.some(s => s.dataset.id === id)) { jeux.forEach(a => a.remove()); return; }
  const v = cols.flatMap(c => c.versants).find(v => v.id === id), L = v.longueur, alt = [0];
  v.pentesKm.forEach((g, i) => alt.push(alt[i] + g * Math.min(1, L - i)));
  const X = i => (Math.min(i, L) / L * 100).toFixed(2), Y = i => (97 - alt[i] / Math.max(...alt) * 88).toFixed(2);
  const svg = `<svg viewBox="0 0 100 100" preserveAspectRatio="none" role="img" aria-label="Profil du col mystère du jour">${v.pentesKm.map((g, i) => `<path d="M${X(i)} 100V${Y(i)}L${X(i + 1)} ${Y(i + 1)}V100Z" fill="${col(g)}" stroke="var(--card)" vector-effect="non-scaling-stroke"/>`).join("")}<polyline points="${alt.map((a, i) => X(i) + "," + Y(i)).join(" ")}" fill="none" stroke="var(--ink)" stroke-width="2.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg>`;
  jeux.forEach(a => a.lastElementChild.insertAdjacentHTML("beforebegin", svg));
};
const guet = new IntersectionObserver(es => { if (es.some(x => x.isIntersecting)) { guet.disconnect(); profilDuJour().catch(() => { /* l'invitation reste sans profil */ }); } }, {rootMargin: "800px"});
jeux.forEach(a => { guet.observe(a); a.addEventListener("click", () => track("fiche-vers-jeu")); });

/* Passage annoncé au prochain Tour : affiché jusqu'au soir de l'étape */
/* Bandeau « Hors saison » : mois de fermeture hivernale habituelle (Wikipédia), ex. 10,5 = d'octobre à mai */
const hs = $(".hs", met);
if (hs) { const [d, f] = hs.dataset.mois.split(",").map(Number), m = new Date().getMonth() + 1; hs.hidden = !(d <= f ? m >= d && m <= f : m >= d || m <= f); }
document.querySelectorAll("[data-fin]").forEach(p => { if (new Date(p.dataset.fin + "T23:59:59") < new Date()) p.remove(); });
/* Safari iOS n'applique :active (retour visuel au toucher des cartes) que si la page écoute le toucher */
document.addEventListener("touchstart", () => {}, {passive: true});
