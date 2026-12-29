"use strict";
/* Liste des cols : recherche, filtres (difficulté, Tour, cols grimpés), tri et carte, sur les cartes déjà dans la page */
/* Recherche par débuts de mots, sans accents, tirets ni articles, « st » lu « saint » (« petit st bernard », « croix fer ») ;
   ou d'un seul tenant quand les espaces manquent (« alpe dhuez ») */
const STOP = new Set(["l", "le", "la", "les", "d", "de", "du", "des"]);
const words = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/œ/g, "oe").split(/[^a-z0-9]+/).filter(Boolean);
const sens = s => words(s).filter(w => !STOP.has(w)).map(w => w === "st" ? "saint" : w === "ste" ? "sainte" : w);
const q = document.getElementById("q"), sort = document.getElementById("tri"), dif = document.getElementById("dif"), count = document.getElementById("nb"), empty = document.getElementById("vide");
const list = document.getElementById("cols"), cards = [...list.children], chips = [...document.querySelectorAll("button[data-f]")];
const pins = new Map([...document.querySelectorAll(".pins a")].map(a => [a.dataset.i, a])), pop = document.getElementById("pop");
let cur = null;
cards.forEach(c => { c.ok = true; c.mots = sens(c.dataset.q); c.colle = words(c.dataset.q).join(""); });
/* Cols grimpés (carnet.js) : étiquette sur la carte du col, point vert, pastille cerclée de vert, filtre « À grimper » et encart de la liste générale */
const grimpes = () => {
  const {c} = CARNET.lire(), la = new Set(c), tc = document.getElementById("tc");
  document.documentElement.classList.toggle("cg", c.length > 0);
  cards.forEach(x => {
    const on = la.has(x.dataset.i), tete = x.querySelector(".cb>span");
    tete.querySelector(".ok")?.remove();
    if (on) tete.insertAdjacentHTML("beforeend", '<span class="ok">Grimpé</span>');
    pins.get(x.dataset.i).classList.toggle("fait", on);
    x.dataset.f = x.dataset.f.replace(" ag", "") + (on ? "" : " ag");
  });
  if (!tc || !c.length) return;
  const b = CARNET.bilan(cards.map(x => ({id: x.dataset.i, m: x.dataset.m})));
  document.getElementById("tcN").textContent = b.n; document.getElementById("tcT").textContent = "sur " + b.total;
  document.getElementById("tcC").innerHTML = CARNET.titres(b);
};
grimpes();
/* Retour depuis une fiche : le navigateur peut réafficher la liste sans la recharger */
addEventListener("pageshow", e => { if (e.persisted) { grimpes(); run(); } });
/* Un point touché sur la carte : on montre la carte du col sous la carte de France, le lien mène à sa page */
const show = a => {
  cur = a;
  pins.forEach(p => p.classList.toggle("sel", p === a));
  pop.hidden = !a;
  pop.replaceChildren(...(a ? [cards.find(c => c.dataset.i === a.dataset.i).cloneNode(true)] : []));
};
/* Sur ordinateur, liste et carte sont côte à côte : un point touché met en évidence la carte du col dans la liste */
const wide = matchMedia("(min-width:960px)");
const mark = a => {
  cur = a;
  pins.forEach(p => p.classList.toggle("sel", p === a));
  cards.forEach(c => c.classList.toggle("hl", c.dataset.i === a.dataset.i));
  const c = cards.find(c => c.dataset.i === a.dataset.i);
  c.scrollIntoView({block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth"});
};
pins.forEach(a => a.addEventListener("click", ev => {
  if (a === cur) return;
  ev.preventDefault();
  (wide.matches ? mark : show)(a);
}));
const res = document.querySelector(".res"), views = [...document.querySelectorAll("[data-v]")];
const voir = b => {
  res.classList.toggle("vc", b.dataset.v === "carte");
  views.forEach(x => x.setAttribute("aria-pressed", x === b));
};
views.forEach(b => b.addEventListener("click", () => voir(b)));
/* Carte : zoom (boutons, pastilles, glisser pour se déplacer) et regroupement des points proches en pastilles chiffrées */
const svg = document.querySelector(".fr"), ns = "http://www.w3.org/2000/svg", cl = svg.querySelector(".cl"), [zIn, zOut] = document.querySelectorAll("[data-z]");
const B = svg.viewBox.baseVal, V0 = {x: B.x, y: B.y, w: B.width, h: B.height}, ZMAX = 12;
const xy = a => { const c = a.lastChild; return [+c.getAttribute("cx"), +c.getAttribute("cy")]; };
let V = {...V0}, anim = 0;
const clamp = v => {
  const w = Math.min(V0.w, Math.max(V0.w / ZMAX, v.w)), h = w * V0.h / V0.w;
  return {w, h, x: Math.min(V0.x + V0.w - w, Math.max(V0.x, v.x)), y: Math.min(V0.y + V0.h - h, Math.max(V0.y, v.y))};
};
const set = v => {
  V = clamp(v);
  svg.setAttribute("viewBox", `${V.x} ${V.y} ${V.w} ${V.h}`);
  svg.style.setProperty("--k", V.w / (svg.clientWidth || 1));
  svg.classList.toggle("zoom", V.w < V0.w);
  zIn.disabled = V.w <= V0.w / ZMAX + 1e-6;
  zOut.disabled = V.w >= V0.w - 1e-6;
};
const go = v => {
  const a = {...V}, b = clamp(v), t0 = performance.now(), d = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 280;
  cancelAnimationFrame(anim);
  const step = t => {
    const u = d ? Math.min(1, (t - t0) / d) : 1, e = 1 - (1 - u) ** 3;
    set({x: a.x + (b.x - a.x) * e, y: a.y + (b.y - a.y) * e, w: a.w + (b.w - a.w) * e});
    if (u < 1) anim = requestAnimationFrame(step); else group();
  };
  anim = requestAnimationFrame(step);
};
const zoom = (f, cx = V.x + V.w / 2, cy = V.y + V.h / 2) => { const w = V.w / f, h = w * V0.h / V0.w; go({x: cx - (cx - V.x) * w / V.w, y: cy - (cy - V.y) * h / V.h, w}); };
/* Regroupement : deux points à moins de 30 px à l'écran partagent une pastille ; --k = unités de la carte par pixel, pour des tailles fixes à l'écran */
const group = () => {
  const u = V.w / (svg.clientWidth || 1), D = 30 * u, vis = [...pins.values()].filter(a => !a.hasAttribute("hidden"));
  const left = new Set(vis), out = [];
  vis.forEach(a => {
    if (!left.has(a)) return;
    const [x, y] = xy(a), g = vis.filter(b => left.has(b) && Math.hypot(xy(b)[0] - x, xy(b)[1] - y) < D);
    g.forEach(b => left.delete(b));
    out.push(g);
  });
  /* Deux pastilles dont les centres se touchent fusionnent, jusqu'à ce qu'aucune ne chevauche */
  const mid = g => g.map(xy).reduce((s, p) => [s[0] + p[0] / g.length, s[1] + p[1] / g.length], [0, 0]);
  for (let i = 0; i < out.length; i++) for (let j = i + 1; j < out.length; j++) {
    const a = mid(out[i]), b = mid(out[j]);
    if (Math.hypot(a[0] - b[0], a[1] - b[1]) < D) { out[i] = out[i].concat(out.splice(j, 1)[0]); i = -1; break; }
  }
  svg.style.setProperty("--k", u);
  apply();
  cl.replaceChildren();
  pins.forEach(a => a.classList.remove("in"));
  out.filter(g => g.length > 1).forEach(g => {
    g.forEach(a => a.classList.add("in"));
    const P = g.map(xy), [cx, cy] = mid(g);
    const el = document.createElementNS(ns, "g"), c = document.createElementNS(ns, "circle"), t = document.createElementNS(ns, "text");
    c.setAttribute("cx", cx); c.setAttribute("cy", cy); c.setAttribute("r", (g.length < 10 ? 14 : 16) * u);
    t.setAttribute("x", cx); t.setAttribute("y", cy); t.textContent = g.length;
    el.setAttribute("tabindex", 0); el.setAttribute("role", "button");
    el.setAttribute("aria-label", `${g.length} cols : ${g.map(a => a.getAttribute("aria-label").split(",")[0]).join(", ")}. Zoomer`);
    el.classList.toggle("fait", g.some(a => a.classList.contains("fait")));
    el.append(c, t);
    const open = () => {
      const xs = P.map(p => p[0]), ys = P.map(p => p[1]), m = 60 * u;
      const w = Math.max(Math.max(...xs) - Math.min(...xs), (Math.max(...ys) - Math.min(...ys)) * V0.w / V0.h) + 2 * m;
      if (V.w <= V0.w / ZMAX + 1e-6) return show(g[0]);
      go({x: cx - w / 2, y: cy - w * V0.h / V0.w / 2, w});
    };
    el.addEventListener("click", open);
    el.addEventListener("keydown", ev => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); open(); } });
    cl.append(el);
  });
};
/* Sur ordinateur, une carte zoomée ne garde dans la liste que les cols visibles ; « Voir tous les cols » revient à la France entière */
const zone = document.getElementById("zone");
const apply = () => {
  const on = wide.matches && V.w < V0.w - 1e-6;
  let n = 0;
  cards.forEach(c => {
    const [x, y] = xy(pins.get(c.dataset.i)), vis = !on || (x >= V.x && x <= V.x + V.w && y >= V.y && y <= V.y + V.h);
    c.hidden = !c.ok || !vis;
    if (on && c.ok && vis) n++;
  });
  zone.hidden = !on;
  zone.firstChild.textContent = `${n} col${n > 1 ? "s" : ""} dans cette zone`;
};
zone.lastChild.addEventListener("click", () => go(V0));
wide.addEventListener("change", apply);
zIn.addEventListener("click", () => zoom(2));
zOut.addEventListener("click", () => zoom(.5));
/* Glisser pour se déplacer quand la carte est zoomée ; un glissement n'ouvre pas le point sous le doigt */
let drag = null, moved = false;
svg.addEventListener("pointerdown", ev => { if (V.w < V0.w) { drag = {x: ev.clientX, y: ev.clientY, v: {...V}}; moved = false; } });
svg.addEventListener("pointermove", ev => {
  if (!drag) return;
  const u = V.w / svg.clientWidth, dx = ev.clientX - drag.x, dy = ev.clientY - drag.y;
  if (!moved && Math.hypot(dx, dy) < 6) return;
  if (!moved) svg.setPointerCapture(ev.pointerId);
  moved = true;
  set({x: drag.v.x - dx * u, y: drag.v.y - dy * u, w: drag.v.w});
});
const stop = () => { if (drag && moved) apply(); drag = null; };
svg.addEventListener("pointerup", stop);
svg.addEventListener("pointercancel", stop);
svg.addEventListener("click", ev => { if (moved) { ev.preventDefault(); ev.stopPropagation(); moved = false; } }, true);
new ResizeObserver(group).observe(svg);
const plus = document.getElementById("plus"), mis = b => b.getAttribute("aria-pressed") === "true";
const run = () => {
  const t = sens(q.value), colle = words(q.value).join("");
  /* Les filtres se cumulent : difficulté, Tour, cols pas encore grimpés */
  const F = [dif.value, ...chips.filter(mis).map(b => b.dataset.f)].filter(Boolean);
  let n = 0, v = 0;
  cards.forEach(c => {
    const ok = (t.every(x => c.mots.some(w => w.startsWith(x))) || colle.length > 3 && c.colle.includes(colle)) && F.every(f => c.dataset.f.split(" ").includes(f));
    c.ok = ok;
    pins.get(c.dataset.i).toggleAttribute("hidden", !ok);
    if (ok) { n++; v += +c.dataset.nv; }
  });
  count.textContent = `${n} col${n > 1 ? "s" : ""}, ${v} versant${v > 1 ? "s" : ""}`;
  empty.hidden = n > 0;
  if (plus) plus.hidden = F.length > 0 || t.length > 0;
  if (cur && cur.hasAttribute("hidden")) { show(null); cards.forEach(c => c.classList.remove("hl")); }
  group();
};
/* Un filtre changé en plein défilement ramène au début des résultats, sous la ligne fixe */
const filtrer = () => {
  run();
  if (count.getBoundingClientRect().top < 60) count.scrollIntoView();
};
chips.forEach(b => b.addEventListener("click", () => {
  b.setAttribute("aria-pressed", !mis(b));
  filtrer();
}));
dif.addEventListener("change", filtrer);
q.addEventListener("input", run);
const trier = () => {
  const k = sort.value;
  cards.sort((a, b) => k === "nom" ? a.dataset.nom.localeCompare(b.dataset.nom, "fr") : b.dataset[k] - a.dataset[k] || a.dataset.nom.localeCompare(b.dataset.nom, "fr"));
  list.append(...cards);
};
sort.addEventListener("change", trier);
document.getElementById("raz").addEventListener("click", () => { q.value = dif.value = ""; chips.forEach(c => c.setAttribute("aria-pressed", false)); run(); q.focus(); });
/* Changer de massif ou de département garde les filtres, le tri et la vue : rangés au clic, repris puis effacés par la page suivante */
document.querySelector(".fil").addEventListener("click", ev => {
  if (!ev.target.closest("nav a") || ev.ctrlKey || ev.metaKey || ev.shiftKey) return;
  const choix = {dif: dif.value, f: chips.filter(mis).map(b => b.dataset.f), tri: sort.value, v: views.find(mis).dataset.v};
  try { sessionStorage.setItem("cdj-liste", JSON.stringify(choix)); } catch (e) { /* stockage indisponible */ }
});
try {
  const choix = JSON.parse(sessionStorage.getItem("cdj-liste"));
  sessionStorage.removeItem("cdj-liste");
  if (choix) {
    dif.value = choix.dif;
    sort.value = choix.tri;
    chips.forEach(b => b.setAttribute("aria-pressed", choix.f.includes(b.dataset.f)));
    voir(views.find(b => b.dataset.v === choix.v));
    trier();
    run();
  }
} catch (e) { /* stockage indisponible */ }
/* Safari iOS n'applique :active (retour visuel au toucher des cartes) que si la page écoute le toucher */
document.addEventListener("touchstart", () => {}, {passive: true});
