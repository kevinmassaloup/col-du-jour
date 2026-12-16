"use strict";

const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const norm = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
/* Mots significatifs d'un nom, sans accents ni articles ; clé = ces mots sans « col », pour reconnaître un même col écrit autrement */
const STOP = new Set(["l", "le", "la", "les", "d", "de", "du", "des"]);
const words = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().split(/[^a-z0-9]+/).filter(w => w && !STOP.has(w));
const key = s => words(s).filter(w => w !== "col").join("");
const rng = seed => () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
const fmt = v => String(v).replace(".", ",");
const RM = matchMedia("(prefers-reduced-motion: reduce)");
/* Mesure d'audience Umami (sans cookie) : un événement nommé, avec ses données ; sans effet si le script n'est pas chargé */
const track = (name, data) => window.umami?.track(name, data);

/* Données : data/cols.json, converties vers le modèle compact du jeu.
   n nom, a altitude, m massif, x secteur, d département, la/lo coordonnées, t/h textes, src lien Wikipédia.
   Versant : id fichier de sa fiche, s départ, l longueur (km), p pente moyenne (%), dp D+ (m), z0 altitude de départ, k pentes kilomètre par kilomètre. */
const toGame = data => data.cols.map(c => ({
  n: c.nom, a: c.altitude, m: c.massif, x: c.secteur, d: c.departement, la: c.lat, lo: c.lon,
  t: c.resume, h: c.anecdote, src: c.source,
  v: c.versants.map(v => ({id: v.id, s: v.depart, l: v.longueur, p: v.pente, dp: v.denivele, z0: v.altitudeDepart, k: v.pentesKm}))
}));

fetch("data/cols.json")
  .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then(data => start(toGame(data)))
  .catch(() => { $("msg").textContent = "Les cols n'ont pas pu être chargés. Recharge la page."; });

function start(C) {
  const V = [];
  C.forEach((c, i) => c.v.forEach((_, j) => V.push([i, j])));

  /* Jour et col du jour */
  const t0 = new Date(), today = new Date(t0.getFullYear(), t0.getMonth(), t0.getDate());
  const N = Math.max(1, Math.round((today - new Date(2026, 11, 15)) / 864e5) + 1);
  const order = V.map((_, i) => i);
  { const r = rng(7); for (let i = order.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [order[i], order[j]] = [order[j], order[i]]; } }
  const [ti, tv] = V[order[(N - 1) % V.length]];
  const T = Object.assign({}, C[ti], C[ti].v[tv], {i: ti, j: tv});
  const FD = today.toLocaleDateString("fr-FR", {weekday: "long", day: "numeric", month: "long"});
  const DAY = `Col n°${N} · ${FD}`, SUBD = "Un profil, six essais, zéro oreillette.", SUBI = "Deux cols, une question. Tiens la roue le plus longtemps possible.";
  $("sub").textContent = SUBD; $("day").textContent = DAY;
  const mon = new Date(today); mon.setDate(today.getDate() - ((today.getDay() + 6) % 7));
  const WK = `${mon.getFullYear()}-${mon.getMonth() + 1}-${mon.getDate()}`;

  /* Stockage local */
  let S = {days: {}, streak: 0, best: 0, played: 0, won: 0, last: 0, iBest: 0, iCur: 0, iWk: "", iWkBest: 0};
  try { const r = localStorage.getItem("cdj-v4"); if (r) S = Object.assign(S, JSON.parse(r)); } catch (e) { /* stockage indisponible */ }
  if (S.iWk !== WK) { S.iWk = WK; S.iWkBest = 0; }
  const save = () => { try { localStorage.setItem("cdj-v4", JSON.stringify(S)); } catch (e) { /* stockage indisponible */ } };
  const D = S.days[N] || (S.days[N] = {g: [], done: false, win: false});

  /* Profil : une bande par kilomètre, colorée selon la pente */
  const segs = c => c.k.map((g, i) => ({g, w: i < c.k.length - 1 ? 1 : c.l - (c.k.length - 1)}));
  const col = g => g < 4 ? "#4aa3e0" : g < 6 ? "#f2c200" : g < 8 ? "#f07a1a" : g < 10 ? "#d8261c" : "var(--g10)";
  const draw = (svg, mini) => {
    const W = svg.clientWidth || 600, H = svg.clientHeight || 240, pl = mini ? 2 : 6, pr = mini ? 2 : 6, pt = mini ? 6 : 48, pb = mini ? 4 : 26;
    const sg = segs(T); let alt = T.z0, x = 0; const pts = [[0, alt]];
    sg.forEach(s => { x += s.w; alt += s.g * s.w * 10; pts.push([x, alt]); });
    const lo = T.z0 - 60, hi = Math.max(T.a, alt) + 40;
    const X = v => pl + v / T.l * (W - pl - pr), Y = v => pt + (hi - v) / (hi - lo) * (H - pt - pb);
    let o = "";
    sg.forEach((s, i) => {
      const a = pts[i], b = pts[i + 1];
      o += `<path d="M${X(a[0])},${H - pb} L${X(a[0])},${Y(a[1])} L${X(b[0])},${Y(b[1])} L${X(b[0])},${H - pb}Z" fill="${col(s.g)}" stroke="var(--card)" stroke-width="1"/>`;
      if (!mini && i < sg.length - 1 && X(b[0]) - X(a[0]) > 24) o += `<text x="${(X(a[0]) + X(b[0])) / 2}" y="${Math.min(Y(a[1]), Y(b[1])) - 7}" text-anchor="middle" font-size="12" font-weight="600" font-family="Barlow" fill="var(--soft)">${fmt(s.g.toFixed(1))}</text>`;
    });
    o += `<polyline points="${pts.map(p => X(p[0]) + "," + Y(p[1])).join(" ")}" fill="none" stroke="var(--ink)" stroke-width="${mini ? 1.5 : 2.5}" stroke-linejoin="round"/>`;
    if (!mini) {
      const step = W < 520 ? (T.l > 12 ? 5 : T.l > 6 ? 2 : 1) : (T.l > 20 ? 5 : T.l > 10 ? 2 : 1);
      for (let k = 0; k <= T.l; k += step) o += `<text x="${X(k)}" y="${H - 7}" text-anchor="${k === 0 ? "start" : "middle"}" font-size="12" font-family="Barlow" fill="var(--soft)">${k} km</text>`;
      /* Pastille d'altitude au-dessus des pentes des derniers kilomètres (marge haute pt) */
      const top = pts[pts.length - 1], tx = X(top[0]), ty = Y(top[1]), lab = D.done ? T.a + " m" : "? m", pw = lab.length * 8 + 16;
      o += `<g transform="translate(${tx - pw},${ty - 44})"><rect width="${pw}" height="24" rx="12" fill="${D.done ? "var(--sign)" : "var(--ink)"}"/><text x="${pw / 2}" y="17" text-anchor="middle" font-size="15" font-weight="800" font-style="italic" font-family="Barlow Condensed" fill="${D.done ? "#1a1a12" : "var(--bg)"}">${esc(lab)}</text></g>`;
    }
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.innerHTML = o;
  };
  const svg = $("svg"), mini = $("mini");
  const ro = new ResizeObserver(() => { draw(svg); if (D.done) draw(mini, 1); });
  ro.observe(svg); ro.observe(mini);

  /* Comparaison d'un essai avec le col à trouver */
  const km = (a, b) => { const r = Math.PI / 180, dl = (b.la - a.la) * r, dn = (b.lo - a.lo) * r; const h = Math.sin(dl / 2) ** 2 + Math.cos(a.la * r) * Math.cos(b.la * r) * Math.sin(dn / 2) ** 2; return 2 * 6371 * Math.asin(Math.sqrt(h)); };
  /* Cap initial (orthodromie) du col proposé vers le col à trouver, en degrés depuis le nord */
  const bear = (a, b) => { const r = Math.PI / 180, y = Math.sin((b.lo - a.lo) * r) * Math.cos(b.la * r), x = Math.cos(a.la * r) * Math.sin(b.la * r) - Math.sin(a.la * r) * Math.cos(b.la * r) * Math.cos((b.lo - a.lo) * r); return (Math.atan2(y, x) / r + 360) % 360; };
  const CARDW = ["au nord", "au nord-est", "à l'est", "au sud-est", "au sud", "au sud-ouest", "à l'ouest", "au nord-ouest"];
  const card = b => ["N", "NE", "E", "SE", "S", "SO", "O", "NO"][Math.round(b / 45) % 8];
  const alpes = m => m?.startsWith("Alpes");
  const tri = (t, c) => t > c ? '<span class="tri" aria-label="plus">▲</span>' : t < c ? '<span class="tri" aria-label="moins">▼</span>' : "";
  const compass = b => `<svg class="dir" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="8.5" fill="none" stroke="currentColor" stroke-width="1.5" opacity=".5"/><path d="M10 3.5 L13 11 L10 9.6 L7 11Z" fill="currentColor" transform="rotate(${b.toFixed(0)} 10 10)"/></svg>`;
  /* Cols hors jeu : cols routiers goudronnés de France (data/noms-cols.json, chargé au premier focus), mêlés aux cols du jeu
     dans l'autocomplétion pour ne pas les dévoiler. Seules leur altitude OpenStreetMap (non vérifiée) et leur position sont comparées. */
  const OUT = new Map();
  let names = null;
  const loadNames = () => names || (names = fetch("data/noms-cols.json")
    .then(r => r.ok ? r.json() : []).catch(() => [])
    .then(list => {
      const mine = new Set(C.map(c => key(c.n)));
      list.forEach(([n, a, la, lo]) => { if (!mine.has(key(n))) OUT.set(key(n), {n, a, la, lo, out: 1}); });
      return C.map(c => c.n).concat([...OUT.values()].map(o => o.n))
        .sort((a, b) => a.localeCompare(b, "fr")).map(n => ({n, w: words(n)}));
    }));
  /* Un col du jeu est comparé sur son premier versant, sauf si c'est le col du jour ; un col hors jeu est stocké par son nom */
  const guess = i => typeof i === "string" ? OUT.get(key(i)) || {n: i, out: 1} : i === T.i ? T : Object.assign({}, C[i], C[i].v[0]);
  const UNK = {v: "?", x: "", k: ""};
  const cmp = c => {
    const dk = c.la == null ? null : Math.round(km(c, T)), b = dk ? bear(c, T) : 0;
    const mk = c.m === T.m ? "ok" : alpes(c.m) && alpes(T.m) ? "near" : "";
    return [
      c.a == null ? UNK : {v: c.a + " m", x: tri(T.a, c.a), k: Math.abs(T.a - c.a) <= 50 ? "ok" : Math.abs(T.a - c.a) <= 250 ? "near" : ""},
      c.out ? UNK : {v: c.m, x: mk === "near" ? "voisin" : "", k: mk, t: 1},
      c.out ? UNK : {v: fmt(c.l) + " km", x: tri(T.l, c.l), k: Math.abs(T.l - c.l) <= 1 ? "ok" : Math.abs(T.l - c.l) <= 4 ? "near" : ""},
      c.out ? UNK : {v: fmt(c.p.toFixed(1)) + " %", x: tri(T.p, c.p), k: Math.abs(T.p - c.p) <= 0.3 ? "ok" : Math.abs(T.p - c.p) <= 1 ? "near" : ""},
      dk == null ? UNK : {v: dk === 0 ? "Ici !" : dk + " km", x: dk === 0 ? "" : compass(b) + " " + card(b), k: dk === 0 ? "ok" : dk <= 100 ? "near" : ""}];
  };

  const VERD = [["Maillot jaune !", "Du premier coup. Le peloton n'a rien vu venir."], ["Maillot à pois !", "Deux essais. Le roi de la montagne, c'est toi."], ["Grimpeur !", "Trois essais, la pédale est souple."], ["Baroudeur !", "Quatre essais, à l'attaque jusqu'au bout."], ["Rouleur", "Cinq essais, au train, sans jamais lâcher."], ["Gruppetto", "Sixième essai, sous la flamme rouge. Dans les délais, c'est l'essentiel."]];
  const LOSE = ["Voiture-balai", "Six essais et toujours pas de sommet. Monte, on te dépose au col :"];
  let fresh = false;
  /* « le col du Galibier », « l'Alpe d'Huez », « la Cime de la Bonette » */
  const art = n => n.startsWith("La ") ? "la " + n.slice(3) : /^[AEIOUÉ]/.test(n) ? "l'" + n : /^(Col|Mont|Cime)\b/.test(n) ? (n.startsWith("Cime") ? "la " : "le ") + n[0].toLowerCase() + n.slice(1) : "le " + n;
  /* Phrase sous le dernier essai */
  const say = c => {
    const w = [];
    if (c.a != null) w.push(T.a > c.a ? "plus <b>haut</b>" : T.a < c.a ? "plus <b>bas</b>" : "à la <b>même altitude</b>");
    if (!c.out && T.l !== c.l) w.push(T.l > c.l ? "plus <b>long</b>" : "plus <b>court</b>");
    if (!c.out && T.p !== c.p) w.push(T.p > c.p ? "plus <b>raide</b>" : "<b>moins raide</b>");
    const list = w.length > 1 ? w.slice(0, -1).join(", ") + " et " + w[w.length - 1] : w[0];
    const where = c.la == null ? "" : `à ${Math.round(km(c, T))} km <b>${CARDW[Math.round(bear(c, T) / 45) % 8]}</b>`, n = esc(art(c.n));
    const s = list ? `Le col mystère est ${list} que ${n}${where && ", " + where}.` : where ? `Depuis ${n}, le col mystère est ${where}.` : "";
    const mz = c.out ? "Ce col n'est pas (encore) dans le jeu : seules son altitude (OpenStreetMap, non vérifiée) et sa position comptent." : c.m === T.m ? "Même massif !" : alpes(c.m) && alpes(T.m) ? "Massif voisin." : "Autre massif.";
    return s ? s + " " + mz : mz;
  };
  /* « Ce que tu sais » : fourchettes déduites des flèches */
  const know = () => {
    const g = D.g.map(guess);
    const range = (k, mn, mx, u, dec) => {
      let lo = -Infinity, hi = Infinity, eq = null;
      g.forEach(c => { if (c[k] == null) return; if (T[k] > c[k]) lo = Math.max(lo, c[k]); else if (T[k] < c[k]) hi = Math.min(hi, c[k]); else eq = c[k]; });
      const f = v => fmt(dec ? v.toFixed(1) : v) + " " + u;
      if (eq != null) return {t: f(eq) + " ✓", hit: 1};
      if (lo === -Infinity && hi === Infinity) return {t: "aucun indice"};
      const t = lo > -Infinity && hi < Infinity ? `entre ${f(lo)} et ${f(hi)}` : lo > -Infinity ? `plus de ${f(lo)}` : `moins de ${f(hi)}`;
      const a = Math.max(mn, lo), b = Math.min(mx, hi);
      return {t, L: (a - mn) / (mx - mn) * 100, W: Math.max(2, (b - a) / (mx - mn) * 100), mn: fmt(mn) + " " + u, mx: fmt(mx) + " " + u};
    };
    /* Valeur trouvée : en vert, sans barre. Sinon la fourchette en clair, et l'intervalle restant sur une échelle bornée (zone éliminée hachurée) */
    const row = (lbl, o) => o.hit ? `<div class="kl"><span>${lbl}</span><b class="hit">${o.t}</b></div>`
      : o.mn == null ? `<div class="kl"><span>${lbl}</span><b>${o.t}</b></div>`
      : `<div><div class="kl"><span>${lbl}</span><b class="rg">${o.t}</b></div><div class="ga"><i style="left:${o.L.toFixed(1)}%;width:${o.W.toFixed(1)}%"></i></div><div class="gs"><span>${o.mn}</span><span>${o.mx}</span></div></div>`;
    /* Négation avec la préposition du massif, un massif par ligne : « pas en Provence, / ni dans le Jura » */
    const IN = {"Alpes du Nord": "dans les Alpes du Nord", "Alpes du Sud": "dans les Alpes du Sud", Jura: "dans le Jura", "Massif central": "dans le Massif central", Provence: "en Provence", "Pyrénées": "dans les Pyrénées", Vosges: "dans les Vosges"};
    const gm = g.filter(c => !c.out), ok = gm.find(c => c.m === T.m), nr = gm.find(c => alpes(c.m) && alpes(T.m));
    const out = [...new Set(gm.filter(c => c.m !== T.m && !(alpes(c.m) && alpes(T.m))).map(c => c.m))];
    /* Indices débloqués (massif après 2 essais, département après 3, départ après 5) : affichés comme acquis */
    const miss = D.g.length;
    const mz = miss >= 2 ? `<b class="hit">${esc(T.x)} ✓</b>` : ok ? `<b class="hit">${esc(T.m)} ✓</b>` : nr ? "<b>dans les Alpes</b>" : out.length ? `<b>pas ${out.map(m => esc(IN[m] || "dans le massif " + m)).join(",<br>ni ")}</b>` : "<b>aucun indice</b>";
    const near = g.filter(c => c.la != null).map(c => [c, Math.round(km(c, T))]).sort((x, y) => x[1] - y[1])[0];
    return `<h3>Ce que tu sais</h3>${row("Altitude", range("a", 900, 2900, "m"))}${row("Longueur", range("l", 4, 32, "km", 1))}${row("Pente moyenne", range("p", 3, 11, "%", 1))}
 <div class="kl"><span>Massif</span>${mz}</div>
 ${miss >= 3 ? `<div class="kl"><span>Département</span><b class="hit">${esc(T.d)} ✓</b></div>` : ""}
 ${miss >= 5 ? `<div class="kl"><span>Départ</span><b class="hit">${esc(T.s)} ✓</b></div>` : ""}
 ${near ? `<div class="kl"><span>Où ?</span><b>à ~${near[1]} km ${CARDW[Math.round(bear(near[0], T) / 45) % 8]} ${esc(art(near[0].n).replace(/^le /, "du ").replace(/^la /, "de la ").replace(/^l'/, "de l'"))}</b></div>` : ""}`;
  };

  const render = () => {
    const miss = D.g.length, on = D.qa != null, lice = on ? D.qo.filter(i => !D.g.includes(i)).length : 0;
    $("grid").innerHTML = (miss ? `<div class="head"><div>Altitude</div><div>Massif</div><div>Longueur</div><div>Pente</div><div>Distance</div></div>` : "") +
      D.g.map((i, n) => {
        const c = guess(i);
        return `<div class="try${i === T.i ? " win" : ""}${fresh && n === miss - 1 ? " new" : ""}"><h3>${esc(c.n)} <em>essai ${n + 1}${c.out ? " · hors jeu" : ""}</em></h3><div class="cells">${cmp(c).map((z, k) => `<div class="cell ${z.k}" style="--i:${k}">${esc(z.v)}${z.x ? `<small>${z.t ? esc(z.x) : z.x}</small>` : ""}</div>`).join("")}</div>${n === miss - 1 && i !== T.i ? `<p class="say">${say(c)}</p>` : ""}</div>`;
      }).reverse().join("");
    $("key").hidden = !miss;
    $("know").hidden = !miss || D.done;
    if (miss && !D.done) $("know").innerHTML = know();
    /* Indice : libellé, valeur, essais ratés pour le débloquer, phrase de ravito affichée une fois */
    const hints = [["Massif", T.x, 2, "Ravito ! Le massif est débloqué."], ["Département", T.d, 3, "Musette servie : voici le département."], ["Départ", T.s, 5, "Dernier bidon : le lieu de départ."]];
    $("hints").innerHTML = hints.map(h => {
      const on = miss >= h[2] || D.done;
      return `<span class="hint${on ? " on" : ""}"><small>${h[0]}</small><b>${on ? esc(h[1]) : "après " + h[2] + " essais"}</b></span>`;
    }).join("");
    const up = fresh && !D.done && hints.find(h => h[2] === miss);
    const rav = $("rav");
    rav.textContent = up ? up[3] : "";
    rav.classList.remove("in"); if (up) { void rav.offsetWidth; rav.classList.add("in"); }
    fresh = false;
    $("pips").innerHTML = [0, 1, 2, 3, 4, 5].map(k => `<i class="${k < miss ? "used" : ""}"></i>`).join("");
    $("left").textContent = D.done ? "" : 6 - miss === 1 ? "Flamme rouge : dernier essai !" : !on ? `${6 - miss} essais restants` : lice > 6 - miss ? `${6 - miss} essais pour ${lice} cols en lice` : lice > 1 ? `${lice} cols en lice` : "Plus qu'un col en lice";
    $("play").hidden = D.done;
    /* Oreillette : les 4 cols proposés remplacent la saisie ; un col déjà tenté est barré */
    $("f").hidden = on; $("qcm").hidden = !on;
    /* Interrupteur : débrancher reste possible tant qu'aucun col proposé n'a été choisi */
    const lock = on && D.g.length > D.qa;
    $("ore").setAttribute("aria-checked", on); $("ore").disabled = lock;
    $("oreS").textContent = lock ? "Branchée jusqu'à l'arrivée" : "Choisis parmi 4 cols";
    if (on) $("qOpts").innerHTML = D.qo.map(i => `<button type="button" data-i="${i}"${D.g.includes(i) ? " disabled" : ""}>${esc(C[i].n)}</button>`).join("");
    $("num").textContent = D.done ? T.a + " m" : "? m";
    draw(svg);
    if (D.done) end();
  };

  /* Résumé partagé, une case par essai : ok = col trouvé, near = à moins de 100 km, vide = plus loin */
  const trail = () => D.g.map(i => i === T.i ? "ok" : cmp(guess(i))[4].k ? "near" : "");
  const end = () => {
    $("end").style.display = "block";
    const n = D.g.length;
    $("verdict").textContent = D.win ? VERD[n - 1][0] : LOSE[0];
    $("vsub").textContent = (D.win ? VERD[n - 1][1] : LOSE[1]) + (D.qa != null ? " Avec l'oreillette." : "");
    $("eName").textContent = T.n;
    $("eFrom").textContent = `Versant depuis ${T.s} · ${T.m} · ${T.d}`;
    $("eFigs").innerHTML = [[T.a + " m", "altitude"], [fmt(T.l) + " km", "longueur"], [fmt(T.p.toFixed(1)) + " %", "pente moy."], [T.dp + " m", "D+"]].map(f => `<div><b class="big">${esc(f[0])}</b><span>${f[1]}</span></div>`).join("");
    $("eNote").textContent = T.t + " " + T.h;
    $("eSrc").href = T.src;
    const vs = C[T.i].v;
    $("bonus").hidden = !(vs.length > 1 && D.win);
    if (vs.length > 1 && D.win) {
      $("bQ").textContent = D.vb == null ? `Bonus : ce col a ${vs.length} versants. D'où partait le profil du jour ?` : D.vb ? "Bonus réussi : versant trouvé, une étoile en plus." : `Bonus manqué : le profil partait de ${T.s}.`;
      $("bOpts").innerHTML = D.vb == null ? vs.map((v, k) => `<button type="button" data-k="${k}">${esc(v.s)}</button>`).join("") : "";
    }
    $("mgrid").innerHTML = trail().map(k => `<i class="${k}"></i>`).join("");
    $("stats").innerHTML = [[S.played, "parties"], [S.played ? Math.round(S.won / S.played * 100) + "%" : "–", "réussite"], [S.streak, "série"], [S.best, "record"]].map(f => `<div><b class="big">${f[0]}</b><span>${f[1]}</span></div>`).join("");
    draw(mini, 1);
    tick();
  };
  /* Fiche du col : tracé et carte chargés au clic (data/versants/<id>.json) */
  let F = null;
  const fiche = $("fiche"), fmap = $("map"), fprof = $("fProf");
  const sp = n => String(n).replace(/\B(?=(\d{3})+$)/g, " ");
  /* Point du tracé à la distance v (m) : [lon, lat, altitude] */
  const at = v => {
    const {trace, d} = F, f = d.findIndex(x => x >= v), m = f < 0 ? d.length - 1 : Math.max(1, f), r = Math.min(1, (v - d[m - 1]) / ((d[m] - d[m - 1]) || 1));
    return [0, 1, 2].map(c => trace[m - 1][c] + (trace[m][c] - trace[m - 1][c]) * r);
  };
  const mapDraw = () => {
    const {trace, d, carte: {bb, routes, lieux, cols = []}} = F, k = Math.cos((bb[1] + bb[3]) / 2 * Math.PI / 180), L = d[d.length - 1];
    const s = 1000 / Math.max((bb[2] - bb[0]) * k, bb[3] - bb[1]), W = (bb[2] - bb[0]) * k * s, H = (bb[3] - bb[1]) * s;
    const u = W / (fmap.clientWidth || 340), P = p => ((p[0] - bb[0]) * k * s).toFixed(1) + " " + ((bb[3] - p[1]) * s).toFixed(1);
    F.P = P;
    const flat = a => { let o = ""; for (let i = 0; i < a.length; i += 2) o += (i ? "L" : "M") + a[i] + " " + a[i + 1]; return o; };
    const line = (p, c, w) => `<path d="${p}" fill="none" stroke="${c}" stroke-width="${w}" vector-effect="non-scaling-stroke" stroke-linecap="round" stroke-linejoin="round"/>`;
    const label = (x, y, t, o = {}) => `<text x="${x}" y="${y}" font-size="${(o.size || 12) * u}" font-weight="${o.bold ? 700 : 400}" text-anchor="${o.end ? "end" : "start"}" font-family="Barlow" fill="${o.ink || "var(--soft)"}" stroke="var(--panel)" stroke-width="${3 * u}" paint-order="stroke">${esc(t)}</text>`;
    /* Tracé coloré kilomètre par kilomètre, avec le code couleur du profil */
    let i = 0, seg = "";
    T.k.forEach((g, n) => {
      const a = n * 1000, b = n === T.k.length - 1 ? L : (n + 1) * 1000, pts = [at(a)];
      while (i < d.length - 1 && d[i] <= a) i++;
      for (let j = i; j < d.length && d[j] < b; j++) pts.push(trace[j]);
      pts.push(at(b));
      seg += line("M" + pts.map(P).join("L"), col(g), 4.5);
    });
    /* Bornes kilométriques le long du tracé */
    const step = L > 20000 ? 5 : L > 8000 ? 2 : 1;
    let km = "";
    for (let n = step; n * 1000 < L - 400; n += step) {
      const q = P(at(n * 1000)).split(" ");
      km += `<circle cx="${q[0]}" cy="${q[1]}" r="${8 * u}" fill="var(--card)" stroke="var(--ink)" stroke-width="${1.2 * u}"/><text x="${q[0]}" y="${+q[1] + 3.8 * u}" font-size="${10 * u}" font-weight="700" text-anchor="middle" font-family="Barlow" fill="var(--ink)">${n}</text>`;
    }
    const a = P(trace[0]).split(" "), b = P(trace[trace.length - 1]).split(" ");
    const pin = (q, fill, ink, t) => `<circle cx="${q[0]}" cy="${q[1]}" r="${10 * u}" fill="${fill}" stroke="var(--card)" stroke-width="${2 * u}"/><text x="${q[0]}" y="${+q[1] + 4.5 * u}" font-size="${12 * u}" text-anchor="middle" font-weight="700" font-family="Barlow" fill="${ink}">${t}</text>`;
    /* Nom d'un repère posé dans le prolongement de la route (au-delà de l'arrivée, avant le départ), sans sortir de la carte */
    const side = (q, from, t, o) => {
      const f = P(from).split(" "), dx = q[0] - f[0], dy = q[1] - f[1], w = t.length * 6.8 * (o.size || 12) / 12 * u;
      let e = dx < 0, up = -dy > Math.abs(dx);
      /* Pas la place de ce côté : le nom passe de l'autre, au-dessus du repère pour ne pas couvrir la route */
      if ((!e && +q[0] + 14 * u + w > W) || (e && q[0] - 14 * u - w < 0)) { e = !e; up = true; }
      const y = +q[1] + (up ? -14 : dy > Math.abs(dx) ? 24 : 4) * u;
      return label(+q[0] + (e ? -14 : 14) * u, y, t, Object.assign({end: e}, o));
    };
    fmap.setAttribute("viewBox", `0 0 ${W.toFixed(0)} ${H.toFixed(0)}`);
    fmap.innerHTML = [3, 2, 1, 0].map(c => line(routes[c].map(flat).join(""), `var(--r${c})`, [3, 2.2, 1.6, 1][c])).join("") +
      line("M" + trace.map(P).join("L"), "var(--card)", 8) + seg + km +
      lieux.map(l => `<circle cx="${l[0]}" cy="${l[1]}" r="${2.5 * u}" fill="var(--soft)"/>` + label(l[0] + 5 * u, l[1] - 4 * u, l[2])).join("") +
      cols.map(c => `<path d="M${c[0]} ${c[1] - 6 * u}l${5 * u} ${9 * u}h${-10 * u}z" fill="var(--ink)"/>` + (c[0] > W * .65 ? label(c[0] - 8 * u, c[1] + 3 * u, c[2], {ink: "var(--ink)", end: true}) : label(c[0] + 8 * u, c[1] + 3 * u, c[2], {ink: "var(--ink)"}))).join("") +
      pin(a, "var(--ink)", "var(--bg)", "D") + pin(b, "var(--sign)", "#1a1a12", "A") +
      side(a, at(Math.min(800, L / 4)), T.s, {bold: true, ink: "var(--ink)", size: 13}) + side(b, at(L - Math.min(800, L / 4)), `${T.n} · ${T.a} m`, {bold: true, ink: "var(--ink)", size: 13}) +
      `<circle id="mDot" r="${7 * u}" fill="var(--sign)" stroke="var(--ink)" stroke-width="${2.5 * u}" visibility="hidden"/>`;
  };
  const profDraw = () => {
    const {trace, d} = F, W = fprof.clientWidth || 340, H = 170, pl = 40, pr = 8, pt = 18, pb = 22, L = d[d.length - 1];
    const zs = trace.map(p => p[2]), lo = Math.floor(Math.min(...zs) / 100) * 100, hi = Math.ceil(Math.max(...zs) / 100) * 100;
    const X = v => pl + v / L * (W - pl - pr), Y = z => pt + (hi - z) / (hi - lo) * (H - pt - pb);
    F.X = X; F.Y = Y; F.pl = pl; F.pr = pr; F.W = W;
    /* Aire colorée kilomètre par kilomètre, selon la pente du jeu */
    let o = "", i = 0;
    T.k.forEach((g, n) => {
      const a = n * 1000, b = n === T.k.length - 1 ? L : (n + 1) * 1000, pts = [];
      while (i < d.length - 1 && d[i + 1] <= a) i++;
      for (let j = i; j < d.length && d[j] <= b; j++) pts.push([d[j], zs[j]]);
      const at = v => { const m = d.findIndex(x => x >= v); return m <= 0 ? zs[0] : zs[m - 1] + (zs[m] - zs[m - 1]) * (v - d[m - 1]) / (d[m] - d[m - 1]); };
      if (!pts.length || pts[0][0] > a) pts.unshift([a, at(a)]);
      if (pts[pts.length - 1][0] < b) pts.push([b, at(b)]);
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
    o += `<g id="pCur" visibility="hidden"><line y1="${pt}" y2="${H - pb}" stroke="var(--ink)" stroke-width="1.5"/><circle r="5" fill="var(--sign)" stroke="var(--ink)" stroke-width="2"/></g>`;
    fprof.setAttribute("viewBox", `0 0 ${W} ${H}`); fprof.innerHTML = o;
    fprof.setAttribute("aria-valuemax", Math.round(L / 100) / 10);
  };
  /* Curseur commun au profil et à la carte, à la distance v (m) */
  const seek = v => {
    const L = F.d[F.d.length - 1];
    v = Math.max(0, Math.min(L, v)); F.v = v;
    const p = at(v);
    const g = T.k[Math.min(T.k.length - 1, Math.floor(v / 1000))], kk = Math.round(v / 100) / 10;
    const c = $("pCur"), dot = $("mDot"), q = F.P(p).split(" ");
    c.setAttribute("transform", `translate(${F.X(v)},0)`); c.lastChild.setAttribute("cy", F.Y(p[2])); c.setAttribute("visibility", "visible");
    dot.setAttribute("cx", q[0]); dot.setAttribute("cy", q[1]); dot.setAttribute("visibility", "visible");
    $("fRead").innerHTML = `km ${fmt(kk.toFixed(1))} · ${sp(Math.round(p[2]))} m · ${fmt(g.toFixed(1))} % <span>sur ce kilomètre</span>`;
    fprof.setAttribute("aria-valuenow", kk); fprof.setAttribute("aria-valuetext", `kilomètre ${fmt(kk)}, ${Math.round(p[2])} mètres`);
  };
  const idle = () => { $("fRead").innerHTML = `<span>${matchMedia("(pointer: coarse)").matches ? "Fais glisser ton doigt sur le profil" : "Passe la souris sur le profil"} pour suivre la montée sur la carte.</span>`; };
  const ficheShow = () => {
    $("fName").textContent = T.n;
    $("fFrom").textContent = `Depuis ${T.s} · ${T.d}`;
    const hard = Math.max(...T.k), at = T.k.indexOf(hard) + 1, steep = T.k.filter(g => g >= 8).length;
    $("fFigs").innerHTML = [[sp(T.z0) + " m", "au départ"], [fmt(hard.toFixed(1)) + " %", `au pire, ${at === 1 ? "1er" : at + "e"} km`], [steep, "km à 8 % et plus"]].map(f => `<div><b class="big">${esc(f[0])}</b><span>${f[1]}</span></div>`).join("");
    /* Le col dans le Tour de France, relevé sur Wikipédia ; une donnée absente n'est pas affichée */
    const tr = F.tour, fe = tr && tr.femmes, who = w => `${esc(w[1])} <span>(${w[0]})</span>`;
    const src = (u, t) => `<a href="${esc(u)}" target="_blank" rel="noopener">${t}</a>`;
    /* Passage annoncé au prochain Tour, affiché jusqu'au soir de l'étape */
    const prog = (pg, nom) => pg && new Date(pg.date + "T23:59:59") >= new Date() ? `<p class="prog"><span>Au programme du ${nom} ${pg.annee}</span><b>${pg.etape}<sup>e</sup> étape, ${new Date(pg.date).toLocaleDateString("fr-FR", {weekday: "long", day: "numeric", month: "long", timeZone: "UTC"})}</b><small>${esc(pg.parcours)}${pg.arrivee ? " · arrivée au sommet" : ""} · ${src(pg.source, "Source")}</small></p>` : "";
    const fp = fe && fe.passages || [];
    $("fTour").hidden = !tr;
    /* Un col peut n'avoir que le Tour Femmes, ou qu'un passage annoncé sans historique sur Wikipédia */
    if (tr) $("fTour").innerHTML = (tr.source || tr.programme ? "<h3>Dans le Tour de France</h3>" + prog(tr.programme, "Tour") + [
      ["Premier passage", tr.premier],
      ["Passages", tr.passages],
      ["Dernier en tête au sommet", tr.dernier && who(tr.dernier)],
      ["Dernier Français en tête", tr.francais === false ? "aucun à ce jour" : tr.francais && who(tr.francais)]
    ].filter(r => r[1]).map(r => `<p><span>${r[0]}</span><b>${r[1]}</b></p>`).join("") +
      (tr.source ? src(tr.source, "Source : Wikipédia, relevé en décembre 2026") : "") : "") +
      (fe ? "<h3>Au Tour de France Femmes</h3>" + prog(fe.programme, "Tour Femmes") +
        fp.map(p => `<p><span>${p[2] ? "Victoire au sommet" : "En tête au sommet"} en ${p[0]}</span><b>${esc(p[1])}</b></p>`).join("") +
        (fp.length ? src(fp[fp.length - 1][3], "Source : Wikipédia, relevé en décembre 2026") : "") : "");
    const vs = C[T.i].v.filter((_, j) => j !== T.j);
    $("fOther").className = vs.length ? "vers" : "";
    $("fOther").innerHTML = vs.length ? `<h3>${vs.length > 1 ? "Les autres versants" : "L'autre versant"}</h3>` + vs.map(v => `<p><b>Depuis ${esc(v.s)}</b><span>${fmt(v.l)} km · ${fmt(v.p.toFixed(1))} % · ${sp(v.dp)} m D+</span></p>`).join("") : "";
    fiche.hidden = false;
    mapDraw(); profDraw(); idle();
    new ResizeObserver(() => { mapDraw(); profDraw(); if (F.v != null) seek(F.v); }).observe(fprof);
    fiche.scrollIntoView({behavior: RM.matches ? "auto" : "smooth", block: "start"});
  };
  $("fOpen").addEventListener("click", () => {
    const b = $("fOpen");
    if (F) { const open = fiche.hidden; fiche.hidden = !open; b.setAttribute("aria-expanded", open); b.textContent = open ? "Masquer la fiche du col" : "Voir la fiche du col"; if (open) fiche.scrollIntoView({behavior: RM.matches ? "auto" : "smooth", block: "start"}); return; }
    b.disabled = true; b.textContent = "Chargement de la fiche…";
    fetch(`data/versants/${T.id}.json`)
      .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(j => {
        /* Distances cumulées, recalées sur la longueur officielle du versant */
        const d = [0];
        for (let i = 1; i < j.trace.length; i++) d.push(d[i - 1] + km({la: j.trace[i - 1][1], lo: j.trace[i - 1][0]}, {la: j.trace[i][1], lo: j.trace[i][0]}) * 1000);
        const f = T.l * 1000 / d[d.length - 1];
        F = Object.assign(j, {d: d.map(x => x * f)});
        track("fiche-ouverte", {col: N, versant: T.s, gagne: D.win});
        b.disabled = false; b.setAttribute("aria-expanded", true); b.textContent = "Masquer la fiche du col";
        ficheShow();
      })
      .catch(() => { b.disabled = false; b.textContent = "Fiche indisponible, réessaie"; });
  });
  const scrub = e => { const r = fprof.getBoundingClientRect(), x = (e.clientX - r.left) / r.width * F.W; seek((x - F.pl) / (F.W - F.pl - F.pr) * F.d[F.d.length - 1]); };
  fprof.addEventListener("pointerdown", scrub);
  fprof.addEventListener("pointermove", e => { if (e.pointerType === "mouse" || e.buttons) scrub(e); });
  fprof.addEventListener("keydown", e => {
    const s = {ArrowRight: 500, ArrowUp: 500, ArrowLeft: -500, ArrowDown: -500}[e.key];
    if (e.key === "Home" || e.key === "End") { e.preventDefault(); seek(e.key === "Home" ? 0 : Infinity); }
    else if (s) { e.preventDefault(); seek((F.v || 0) + s); }
  });
  /* GPX 1.1 du versant, généré à partir du tracé de la fiche */
  $("gpx").addEventListener("click", () => {
    const name = `${T.n} depuis ${T.s}`, x = s => esc(s);
    const gpx = `<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="Le Col du jour (lecoldujour.fr)" xmlns="http://www.topografix.com/GPX/1/1">
<metadata><name>${x(name)}</name><desc>${x(`${fmt(T.l)} km à ${fmt(T.p.toFixed(1))} %, ${T.dp} m D+. Tracé dérivé des données © contributeurs OpenStreetMap, sous licence ODbL (https://www.openstreetmap.org/copyright). Altitudes : IGN, RGE ALTI (Licence Ouverte 2.0).`)}</desc><copyright author="contributeurs OpenStreetMap"><license>https://opendatacommons.org/licenses/odbl/1-0/</license></copyright><link href="https://lecoldujour.fr/"><text>Le Col du jour</text></link></metadata>
<trk><name>${x(name)}</name><trkseg>
${F.trace.map(p => `<trkpt lat="${p[1]}" lon="${p[0]}"><ele>${p[2]}</ele></trkpt>`).join("\n")}
</trkseg></trk>
</gpx>
`;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([gpx], {type: "application/gpx+xml"}));
    a.download = `lecoldujour-${T.id}.gpx`;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    track("gpx-telecharge", {col: N, versant: T.s});
  });

  const tick = () => {
    const n = new Date(), m = new Date(n.getFullYear(), n.getMonth(), n.getDate() + 1), s = Math.max(0, Math.floor((m - n) / 1000));
    $("count").textContent = `Prochain col dans ${Math.floor(s / 3600)} h ${String(Math.floor(s % 3600 / 60)).padStart(2, "0")}. D'ici là, récupère.`;
  };
  setInterval(() => { if (D.done) tick(); }, 30000);

  const confetti = () => {
    if (RM.matches) return;
    const box = $("confetti"), cs = ["#ffd100", "#1d9a57", "#ff9b1a", "#4aa3e0", "#d8261c", "#ffffff"];
    box.innerHTML = Array.from({length: 60}, (_, k) => `<i style="left:${Math.random() * 100}%;background:${cs[k % cs.length]};--dx:${(Math.random() - .5) * 160}px;--r:${Math.random() * 720 - 360}deg;animation-delay:${Math.random() * .5}s"></i>`).join("");
    setTimeout(() => { box.innerHTML = ""; }, 3200);
  };

  /* Autocomplétion : accents, articles et « col » sont ignorés (« croix fer » trouve la Croix de Fer) */
  const q = $("q"), sug = $("sug");
  let opts = [], act = -1;
  const close = () => { opts = []; act = -1; sug.hidden = true; sug.innerHTML = ""; q.setAttribute("aria-expanded", "false"); q.removeAttribute("aria-activedescendant"); };
  const mark = k => {
    act = k;
    sug.querySelectorAll("li").forEach((li, j) => li.setAttribute("aria-selected", j === k));
    if (k < 0) q.removeAttribute("aria-activedescendant"); else q.setAttribute("aria-activedescendant", "s" + k);
  };
  const choose = k => { q.value = opts[k]; close(); };
  const suggest = async () => {
    const v = q.value, t = words(v).filter(w => w !== "col");
    if (norm(v).length < 2 || !t.length) return close();
    const all = await loadNames();
    if (q.value !== v) return;
    const hit = all.filter(o => t.every(x => o.w.some(w => w.startsWith(x))));
    /* d'abord les noms dont le premier mot significatif commence comme la saisie, puis l'ordre alphabétique */
    const first = o => o.w.find(w => w !== "col")?.startsWith(t[0]) ? 0 : 1;
    opts = hit.sort((a, b) => first(a) - first(b)).slice(0, 6).map(o => o.n);
    if (!opts.length) return close();
    sug.innerHTML = opts.map((n, k) => `<li id="s${k}" role="option" aria-selected="false">${esc(n)}</li>`).join("");
    sug.hidden = false; q.setAttribute("aria-expanded", "true"); act = -1;
  };
  q.addEventListener("focus", loadNames, {once: true});
  q.addEventListener("input", suggest);
  q.addEventListener("blur", close);
  q.addEventListener("keydown", e => {
    if (!opts.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); mark((act + (e.key === "ArrowDown" ? 1 : opts.length)) % opts.length); }
    else if (e.key === "Enter" && act >= 0) { e.preventDefault(); choose(act); }
    else if (e.key === "Escape") close();
  });
  sug.addEventListener("mousedown", e => e.preventDefault());
  sug.addEventListener("click", e => { const li = e.target.closest("li"); if (li) choose(+li.id.slice(1)); });

  const nope = t => { $("msg").textContent = t; const f = $("f"); f.classList.remove("shake"); void f.offsetWidth; f.classList.add("shake"); };
  $("f").addEventListener("submit", async e => {
    e.preventDefault();
    close();
    const v = norm(q.value);
    if (!v || D.done) return;
    let i = C.findIndex(c => key(c.n) === key(q.value));
    if (i < 0) { const h = C.map((c, k) => [c, k]).filter(([c]) => norm(c.n).includes(v)); if (h.length === 1) i = h[0][1]; }
    if (i < 0) { await loadNames(); i = OUT.get(key(q.value))?.n ?? -1; }
    if (i === -1) { nope("Ce col n'est pas dans notre liste. Choisis-en un parmi les suggestions."); return; }
    if (D.g.includes(i)) { nope("Déjà tenté ! Même en danseuse, ça ne passera pas mieux."); return; }
    q.value = ""; play(i);
  });
  /* Essai, saisi ou choisi parmi les cols de l'oreillette */
  const play = i => {
    $("msg").textContent = ""; D.g.push(i);
    const fin = i === T.i || D.g.length >= 6;
    if (fin) {
      D.done = true; D.win = i === T.i; S.played++;
      if (D.win) { S.streak = S.last === N - 1 ? S.streak + 1 : 1; S.won++; } else S.streak = 0;
      S.best = Math.max(S.best, S.streak); S.last = D.win ? N : S.last;
    }
    save(); fresh = true; render();
    if (D.g.length === 1) track("partie-commencee", {col: N});
    if (fin) {
      /* indices débloqués avant la fin : massif après 2 essais ratés, département après 3, départ après 5 */
      const miss = D.g.length - (D.win ? 1 : 0);
      track(D.win ? "partie-gagnee" : "partie-perdue", {col: N, essais: D.g.length, indices: [2, 3, 5].filter(h => miss >= h).length, horsJeu: D.g.filter(g => typeof g === "string").length, oreillette: D.qa != null});
      setTimeout(() => {
        $("end").scrollIntoView({behavior: RM.matches ? "auto" : "smooth", block: "start"});
        const c = $("carte"); c.classList.remove("reveal"); void c.offsetWidth; c.classList.add("reveal");
        if (D.win) confetti();
      }, 750);
    }
  };

  /* Oreillette : le col du jour et 3 leurres non tentés, pris d'abord dans son massif, puis dans un massif voisin, puis ailleurs.
     Tirage fait une fois par partie (D.qo) : le même au rechargement, et rebrancher ne révèle pas d'autres leurres.
     D.qa : nombre d'essais au branchement, absent quand l'oreillette est débranchée. */
  const plug = () => {
    const near = i => C[i].m === T.m ? 0 : alpes(C[i].m) && alpes(T.m) ? 1 : 2;
    const pool = C.map((_, i) => i).filter(i => i !== T.i && !D.g.includes(i)).map(i => [near(i), Math.random(), i]).sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    D.qo ||= pool.slice(0, 3).map(p => p[2]).concat(T.i).map(i => [Math.random(), i]).sort((a, b) => a[0] - b[0]).map(p => p[1]);
    D.qa = D.g.length;
    save(); close(); $("msg").textContent = ""; render();
    track("oreillette", {col: N, essais: D.g.length});
  };
  $("ore").addEventListener("click", () => {
    if (D.qa == null) return plug();
    delete D.qa; save(); render();
    track("oreillette-debranchee", {col: N});
  });
  $("qOpts").addEventListener("click", e => {
    const b = e.target.closest("button");
    if (b && !b.disabled && !D.done) play(+b.dataset.i);
  });

  $("copy").addEventListener("click", async () => {
    const em = {ok: "🟩", near: "🟧", "": "⬜"}, n = D.g.length, row = trail().map(k => em[k]).join("");
    const verdict = (D.win ? `${VERD[n - 1][0].replace(" !", "")} en ${n}/6${D.vb ? " ⭐" : ""}` : "Voiture-balai, col non trouvé") + (D.qa != null ? " · avec oreillette" : "");
    const legend = [D.win && "🟩 trouvé", row.includes("🟧") && "🟧 à moins de 100 km"].filter(Boolean).join(", ");
    const txt = `Le Col du jour n°${N} · ${verdict}\nMes essais : ${row}${legend && ` (${legend})`}\n` +
      (D.win ? "À toi de grimper : " : "Fais mieux que moi : ") + "https://lecoldujour.fr";
    try { await navigator.clipboard.writeText(txt); $("copy").textContent = "Copié ! Va narguer tes amis."; track("partage", {col: N, gagne: D.win}); } catch (e) { $("copy").textContent = "Copie impossible ici"; }
    setTimeout(() => { $("copy").textContent = "Copier mon résultat"; }, 2200);
  });
  $("bOpts").addEventListener("click", e => {
    const b = e.target.closest("button");
    if (!b || D.vb != null) return;
    D.vb = +b.dataset.k === T.j; save(); end();
    if (D.vb) confetti();
  });

  /* Mode illimité : duels entre versants */
  const VV = V.map(([i, j]) => Object.assign({}, C[i], C[i].v[j], {i}));
  /* k : clé comparée ; s : 1 = le plus grand gagne, -1 = le plus petit ; vs : la question porte sur le versant */
  const Q = [
    {k: "a", s: 1, q: "Lequel est le plus haut ?", f: v => v + " m"},
    {k: "a", s: -1, q: "Lequel est le moins haut ?", f: v => v + " m"},
    {k: "p", s: 1, vs: 1, q: "Quelle montée est la plus raide ?", f: v => fmt(v.toFixed(1)) + " %"},
    {k: "p", s: -1, vs: 1, q: "Quelle montée est la plus douce ?", f: v => fmt(v.toFixed(1)) + " %"},
    {k: "l", s: 1, vs: 1, q: "Quelle montée est la plus longue ?", f: v => fmt(v) + " km"},
    {k: "l", s: -1, vs: 1, q: "Quelle montée est la plus courte ?", f: v => fmt(v) + " km"},
    {k: "dp", s: 1, vs: 1, q: "Quelle montée a le plus de D+ ?", f: v => v + " m D+"},
    {k: "la", s: 1, q: "Lequel est le plus au nord ?", f: v => fmt(v.toFixed(2)) + "° N"},
    {k: "la", s: -1, q: "Lequel est le plus au sud ?", f: v => fmt(v.toFixed(2)) + "° N"}];
  let cur = null;
  const bars = () => { $("iS").textContent = S.iCur || 0; $("iW").textContent = S.iWkBest || 0; $("iB").textContent = S.iBest || 0; };
  bars();
  const pick = a => a[Math.floor(Math.random() * a.length)];
  const duel = () => {
    let a, b, q, n = 0;
    do { q = pick(Q); a = pick(VV); b = pick(VV); n++; }
    while (n < 500 && (a === b || (!q.vs && a.i === b.i) || (q.k === "la" && Math.abs(a.la - b.la) > 1) || Math.abs(a[q.k] - b[q.k]) < (q.k === "la" ? 0.05 : q.k === "p" ? 0.2 : 0.001)));
    cur = {a, b, q, done: false};
    $("iQ").textContent = q.q; $("iN").hidden = true; $("iRec").hidden = true;
    $("duel").innerHTML = [a, b].map((c, k) => `<button type="button" class="card" data-k="${k}"><span class="bc"></span><span class="in"><h3>${esc(c.n)}</h3>${q.vs ? `<span class="fr">depuis ${esc(c.s)}</span>` : ""}${q.k === "la" ? "" : `<span class="mz">${esc(c.m)} · ${esc(c.d)}</span>`}<span class="v big">?</span></span></button>`).join('<span class="vs">ou</span>');
  };
  $("duel").addEventListener("click", e => {
    const btn = e.target.closest(".card");
    if (!btn || cur.done) return;
    cur.done = true;
    const {a, b, q} = cur, win = (a[q.k] - b[q.k]) * q.s > 0 ? 0 : 1, ok = +btn.dataset.k === win;
    $("duel").querySelectorAll(".card").forEach(el => {
      const k = +el.dataset.k;
      el.querySelector(".v").textContent = q.f([a, b][k][q.k]);
      el.classList.add(k === win ? "win" : "lose");
      if (k === +btn.dataset.k) el.classList.add("picked");
    });
    const prevB = S.iBest || 0, prevW = S.iWkBest || 0, prevC = S.iCur || 0;
    S.iCur = ok ? prevC + 1 : 0; S.iBest = Math.max(prevB, S.iCur); S.iWkBest = Math.max(prevW, S.iCur);
    save(); bars();
    $("iRec").classList.toggle("out", !ok);
    if (!ok) {
      track("illimite-serie", {serie: prevC});
      $("iRec").textContent = prevC >= 5 ? `Lâché après ${prevC} relais. Belle échappée quand même.` : prevC > 1 ? `Lâché après ${prevC} relais. Change de braquet et repars.` : prevC === 1 ? "Lâché au deuxième duel. Coup de fringale ?" : "Lâché d'entrée. On remonte sur le vélo et on y retourne.";
      $("iRec").hidden = false;
    } else if (S.iCur > prevB && prevB > 0) {
      /* La phrase monte d'un cran avec la série : 2 à 4, 5 à 9, 10 à 14, 15 et plus */
      $("iRec").textContent = `Nouveau record absolu : ${S.iCur} ! ${S.iCur >= 15 ? "Même la moto de la télé ne te suit plus." : S.iCur >= 10 ? "Échappée royale, le peloton a renoncé." : S.iCur >= 5 ? "Tu as des jambes de feu !" : "Le maillot jaune est pour toi."}`; $("iRec").hidden = false; confetti();
    } else if (S.iCur > prevW && prevW > 0) {
      $("iRec").textContent = `Record de la semaine : ${S.iCur}. Ça roule !`; $("iRec").hidden = false;
    }
    $("iN").textContent = ok ? "Relance !" : "Remonter en selle";
    $("iN").hidden = false;
  });
  $("iN").addEventListener("click", duel);

  const mode = m => {
    $("tDaily").setAttribute("aria-pressed", m === "d"); $("tInf").setAttribute("aria-pressed", m === "i");
    $("daily").style.display = m === "d" ? "" : "none";
    $("end").style.display = m === "d" && D.done ? "block" : "none";
    $("inf").style.display = m === "i" ? "block" : "none";
    $("sub").textContent = m === "d" ? SUBD : SUBI; $("day").textContent = m === "d" ? DAY : "Mode illimité";
    if (m === "i" && !cur) { duel(); track("mode-illimite"); }
    if (m === "d") { draw(svg); if (D.done) draw(mini, 1); }
  };
  $("tDaily").addEventListener("click", () => mode("d"));
  $("tInf").addEventListener("click", () => mode("i"));

  /* Une partie en cours avec des cols hors jeu attend leurs données avant d'être affichée */
  if (D.g.some(i => typeof i === "string")) loadNames().then(render); else render();
}

/* Thème : système par défaut, le bouton force clair ou sombre */
{
  const MQ = matchMedia("(prefers-color-scheme: dark)");
  const SUN = '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="10" cy="10" r="3.6" fill="currentColor"/><path d="M10 1.8v2.2M10 16v2.2M1.8 10H4M16 10h2.2M4.2 4.2l1.6 1.6M14.2 14.2l1.6 1.6M4.2 15.8l1.6-1.6M14.2 5.8l1.6-1.6"/></svg>';
  const MOON = '<svg viewBox="0 0 20 20"><path d="M15.5 12.6A6.5 6.5 0 0 1 7.4 4.5a6.5 6.5 0 1 0 8.1 8.1Z" fill="currentColor"/></svg>';
  const isDark = () => { const f = document.documentElement.dataset.cdj; return f ? f === "dark" : MQ.matches; };
  const icon = () => { const d = isDark(); $("th").innerHTML = d ? SUN : MOON; $("th").title = d ? "Passer en clair" : "Passer en sombre"; };
  $("th").addEventListener("click", () => {
    const t = isDark() ? "light" : "dark";
    document.documentElement.dataset.cdj = t;
    try { localStorage.setItem("cdj-theme", t); } catch (e) { /* stockage indisponible */ }
    icon();
  });
  MQ.addEventListener("change", icon);
  icon();
}
