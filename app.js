"use strict";

const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const norm = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/œ/g, "oe").replace(/[^a-z0-9]/g, "");
/* Mots significatifs d'un nom, sans accents ni articles, « st » lu « saint » ; clé = ces mots sans « col », pour reconnaître un même col écrit autrement */
const STOP = new Set(["l", "le", "la", "les", "d", "de", "du", "des"]);
const words = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/œ/g, "oe").split(/[^a-z0-9]+/).filter(w => w && !STOP.has(w)).map(w => w === "st" ? "saint" : w === "ste" ? "sainte" : w);
const key = s => words(s).filter(w => w !== "col").join("");
/* Adresse de la page d'un col (« Col du Tourmalet » → /cols/tourmalet/), même règle que outils/pages.py */
const colUrl = n => "/cols/" + n.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/œ/g, "oe").replace(/’/g, "'").replace(/^(col (de la |de l'|du |des |de |d')?|la )/, "").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") + "/";
const fmt = v => String(v).replace(".", ",");
const RM = matchMedia("(prefers-reduced-motion: reduce)");
/* Mesure d'audience Umami (sans cookie) : un événement nommé, avec ses données ; sans effet si le script n'est pas chargé */
const track = (name, data) => window.umami?.track(name, data);
/* Appli sur l'écran d'accueil. Service worker (sw.js) : site lisible hors connexion, et condition de Chrome pour proposer l'installation.
   Invitation en fin de partie, jamais dans l'appli elle-même : bouton quand le navigateur sait installer (Chrome, Edge, Samsung),
   marche à suivre sur iPhone et iPad, où l'ajout passe par le menu Partager. */
const {APPLI, IOS} = CARNET;
let invite = null;
const inviter = () => {
  if (APPLI || !invite && !IOS) return;
  $("instA").hidden = $("instB").hidden = !invite; $("instI").hidden = !!invite;
  $("inst").hidden = false;
};
if ("serviceWorker" in navigator) addEventListener("load", () => navigator.serviceWorker.register("/sw.js"));
addEventListener("beforeinstallprompt", e => { e.preventDefault(); invite = e; inviter(); });
addEventListener("appinstalled", () => { invite = null; $("inst").hidden = true; track("appli-installee"); });
$("instB").addEventListener("click", () => { invite?.prompt(); invite = null; $("inst").hidden = true; });
inviter();
/* Arrivée par un lien partagé, comptée puis retirée de l'adresse : un badge (« ?partage ») ou un défi
   (« ?defi=6o2 », renvoyé par la page defi/<jour>/ : jour, niveau « o » ou « h », nombre d'essais, 0 si le col n'est pas trouvé) */
const ARR = new URLSearchParams(location.search), DEFI = /^(\d+)([oh])([0-6])$/.exec(ARR.get("defi"));
if (ARR.has("defi") || ARR.has("partage")) { track(ARR.has("defi") ? "arrivee-defi" : "arrivee-partage"); history.replaceState(null, "", location.pathname + location.hash); }

/* Données : data/cols.json, converties vers le modèle compact du jeu.
   ci identifiant, n nom, a altitude, m massif, x indice « Massif » (massif précis, sinon secteur), d département, la/lo coordonnées, t/h textes, src lien Wikipédia.
   Versant : id fichier de sa fiche, s départ, l longueur (km), p pente moyenne (%), dp D+ (m), z0 altitude de départ, k pentes kilomètre par kilomètre.
   Un col ou un versant marqué "jeu": false (Bretagne…) a sa page dans « Les cols » mais n'est jamais tiré. */
const toGame = data => data.cols.filter(c => c.jeu !== false).map(c => ({
  ci: c.id, n: c.nom, a: c.altitude, m: c.massif, x: c.massifPrecis || c.secteur, d: c.departement, la: c.lat, lo: c.lon,
  t: c.resume, h: c.anecdote, src: c.source,
  v: c.versants.filter(v => v.jeu !== false).map(v => ({id: v.id, s: v.depart, l: v.longueur, p: v.pente, dp: v.denivele, z0: v.altitudeDepart, k: v.pentesKm}))
}));

/* Calendrier (data/calendrier.json, tenu par outils/calendrier.py) : un identifiant de versant par jour depuis « debut », le col n°1 */
const load = f => fetch(f).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
Promise.all([load("data/cols.json"), load("data/calendrier.json")])
  .then(([data, cal]) => start(toGame(data), cal))
  .catch(() => { $("msg").textContent = "Les cols n'ont pas pu être chargés. Recharge la page."; });

function start(C, cal) {
  /* Jour et col du jour. Un col est désigné par son identifiant (ci) : IX donne sa place dans C */
  const IX = new Map(C.map((c, i) => [c.ci, i]));
  const t0 = new Date(), today = new Date(t0.getFullYear(), t0.getMonth(), t0.getDate());
  /* Appli ou onglet resté ouvert : au retour après minuit, place au col du nouveau jour */
  document.addEventListener("visibilitychange", () => { if (!document.hidden && new Date().toDateString() !== t0.toDateString()) location.reload(); });
  const N = Math.max(1, Math.round((today - new Date(cal.debut + "T00:00")) / 864e5) + 1);
  const vid = cal.versants[(N - 1) % cal.versants.length];
  const ti = C.findIndex(c => c.v.some(v => v.id === vid));
  if (ti < 0) throw new Error(vid);
  const tv = C[ti].v.findIndex(v => v.id === vid);
  const T = Object.assign({}, C[ti], C[ti].v[tv], {i: ti, j: tv});
  const FD = today.toLocaleDateString("fr-FR", {weekday: "short", day: "numeric", month: "long"});
  const DAY = `Col n°${N} · ${FD}`, SUBD = "Quel col se cache derrière ce profil ?", SUBI = "Deux cols, une question. Tiens la roue le plus longtemps possible.";
  $("sub").textContent = SUBD; $("day").textContent = DAY;
  const mon = new Date(today); mon.setDate(today.getDate() - ((today.getDay() + 6) % 7));
  const WK = `${mon.getFullYear()}-${mon.getMonth() + 1}-${mon.getDate()}`;

  /* Stockage local */
  let S = {days: {}, played: 0, iBest: 0, iCur: 0, iWk: "", iWkBest: 0};
  try { const r = localStorage.getItem("cdj-v5"); if (r) S = Object.assign(S, JSON.parse(r)); } catch (e) { /* stockage indisponible */ }
  if (S.iWk !== WK) { S.iWk = WK; S.iWkBest = 0; }
  const save = () => { try { localStorage.setItem("cdj-v5", JSON.stringify(S)); } catch (e) { /* stockage indisponible */ } };
  /* Essais (D.g) et cols de l'oreillette (D.qo) : identifiant d'un col du jeu, ou nom d'un col hors jeu.
     Les parties d'avant le calendrier gardaient la place du col dans la liste : convertie avec la liste actuelle. */
  const D = S.days[N] || (S.days[N] = {g: [], done: false, win: false});
  const cid = g => typeof g === "number" ? C[g]?.ci : g;
  D.g = D.g.map(cid).filter(Boolean); if (D.qo) D.qo = D.qo.map(cid).filter(Boolean);
  /* Niveau : « o » Oreillette (6 cols proposés, 3 essais), « hc » Hors catégorie (saisie libre, 6 essais).
     S.lvl : dernier niveau choisi, Oreillette pour un nouveau joueur, Hors catégorie pour qui a déjà joué.
     D.lv : niveau de la partie, fixé au premier essai ; une partie commencée avant les niveaux est en Hors catégorie. */
  S.lvl ||= (S.played || D.g.length) ? "hc" : "o";
  const LVN = {o: "Oreillette", hc: "Hors catégorie"};
  const lv = () => D.lv || (D.g.length ? "hc" : S.lvl), max = l => l === "o" ? 3 : 6, MAX = () => max(lv());
  /* Défi du jour (D.df) : niveau et nombre d'essais de l'ami, 0 s'il n'a pas trouvé ; le lien d'un autre jour ouvre le jeu normalement */
  if (DEFI && +DEFI[1] === N) {
    const l = DEFI[2] === "o" ? "o" : "hc", n = +DEFI[3];
    if (n <= max(l)) { D.df = {l, n}; save(); }
  }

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
  const guess = g => g === T.ci ? T : IX.has(g) ? Object.assign({}, C[IX.get(g)], C[IX.get(g)].v[0]) : OUT.get(key(g)) || {n: g, out: 1};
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
  const VERDO = [VERD[0], VERD[1], ["Gruppetto", "Troisième essai, sous la flamme rouge. Dans les délais, c'est l'essentiel."]];
  const LOSE = ["Voiture-balai", m => `${m === 3 ? "Trois" : "Six"} essais et toujours pas de sommet. Monte, on te dépose au col :`];
  /* Badges (12) : i icône (tracés SVG 24 × 24, ou nombre), f famille (p premières fois, s séries, h Hors catégorie, m mystère),
     how comment le décrocher, t et s titre et phrase de la vignette partagée (apercus/badges/<id>.jpg).
     Tableau écrit en JSON strict, relu par outils/badges.py qui dessine les vignettes : guillemets doubles, pas de virgule finale. */
  const BDG = [
    {"id": "mj", "n": "Maillot jaune", "i": "<path d='M8 3 4 5.5 2.5 10l3 1.2V21h13v-9.8l3-1.2L20 5.5 16 3c-.6 1.6-2.2 2.6-4 2.6S8.6 4.6 8 3Z' fill='currentColor' stroke='none'/>", "f": "p", "how": "Trouver un col du premier coup.", "t": "J'ai pris le maillot jaune", "s": "Un col trouvé du premier coup."},
    {"id": "grup", "n": "Gruppetto", "i": "<circle cx='12' cy='13' r='8'/><path d='M12 9v4l2.5 2M10 2h4M12 2v3'/>", "f": "p", "how": "Trouver un col au tout dernier essai. Dans les délais !", "t": "Rentré dans les délais", "s": "Un col trouvé au tout dernier essai. Ça compte !"},
    {"id": "balai", "n": "Voiture-balai", "i": "<path d='M2 17V9a1 1 0 0 1 1-1h11v9M14 11h4l3 3.5V17h-2M2 17h1.2M8.8 17h6.4'/><circle cx='6' cy='17.5' r='2'/><circle cx='17' cy='17.5' r='2'/><path d='M4 5.5h9M11 5.5l2-2.5M4 4v3'/>", "f": "p", "how": "Rater un col. Ça arrive aux meilleurs.", "t": "Une place dans la voiture-balai", "s": "Un col raté. Ça arrive aux meilleurs."},
    {"id": "radio", "n": "Radio Tour", "i": "<path d='M12 12v9M8 21h8'/><circle cx='12' cy='10' r='2'/><path d='M8.5 6.5a5 5 0 0 0 0 7M15.5 6.5a5 5 0 0 1 0 7M5.6 3.6a9 9 0 0 0 0 12.8M18.4 3.6a9 9 0 0 1 0 12.8'/>", "f": "p", "how": "Partager son score depuis le jeu.", "t": "En direct de Radio Tour", "s": "Un premier score partagé."},
    {"id": "musette", "n": "Dans la musette", "i": "<path d='M5 9h14l-1.5 11h-11z'/><path d='M8 9c0-6 8-6 8 0'/><path d='M12 12v5M9.8 14.8 12 17l2.2-2.2'/>", "f": "p", "how": "Télécharger la trace GPX d'un col, depuis sa page.", "t": "Une trace dans la musette", "s": "Une première trace GPX téléchargée."},
    {"id": "j3", "n": "Mise en jambes", "i": "3", "f": "s", "how": "Jouer 3 jours de suite.", "t": "Bien mis en jambes", "s": "3 jours de suite à chercher le col du jour."},
    {"id": "j7", "n": "Première semaine", "i": "7", "f": "s", "how": "Jouer 7 jours de suite.", "t": "Première semaine bouclée", "s": "7 jours de suite à chercher le col du jour."},
    {"id": "j21", "n": "Grand Tour", "i": "21", "f": "s", "how": "Jouer 21 jours de suite, comme les 21 étapes du Tour.", "t": "J'ai bouclé le Grand Tour", "s": "21 jours de suite à chercher le col du jour, sans poser pied à terre."},
    {"id": "feu", "n": "Jambes de feu", "i": "<path d='M12 21c4 0 7-2.6 7-6.5 0-3.8-3-5.8-4-9.5-1.6 1.5-2 3.4-2 5-1.4-1-2-2.5-2-4C7.5 8 5 10.6 5 14.5 5 18.4 8 21 12 21Z'/>", "f": "s", "how": "Décrocher 3 Maillots jaunes en 3 jours d'affilée.", "t": "Des jambes de feu", "s": "3 Maillots jaunes en 3 jours d'affilée."},
    {"id": "sans", "n": "Sans oreillette", "i": "<path d='M7 10a5 5 0 0 1 10 0v3a3 3 0 0 1-3 3h-1'/><rect x='4' y='10' width='4' height='6' rx='2'/><path d='M3 3l18 18'/>", "f": "h", "how": "Trouver un col en Hors catégorie, sans brancher l'oreillette.", "t": "Sans oreillette", "s": "Un col trouvé seul, en mode Hors catégorie."},
    {"id": "royale", "n": "Échappée royale", "i": "<path d='M3 8l4.5 4L12 5l4.5 7L21 8l-2 11H5z'/>", "f": "h", "how": "Maillot jaune en Hors catégorie : le nom trouvé seul, du premier coup.", "t": "Échappée royale", "s": "Un col trouvé seul et du premier coup, en mode Hors catégorie."},
    {"id": "myst", "n": "14 Juillet", "i": "<path d='M5 21V4M5 4h13l-3 4 3 4H5'/>", "f": "m", "how": "Jouer un 14 juillet, jour de fête nationale et d'attaques françaises sur le Tour.", "t": "Le col du 14 Juillet", "s": "Joué le jour de la fête nationale, jour d'attaques françaises sur le Tour."}
  ];
  let fresh = false;
  /* « le col du Galibier », « la montée de Bisanne », « l'Alpe d'Huez », « les Deux Alpes » ; sans article pour une station (« Tignes ») */
  const art = n => /^(La|Le|Les) /.test(n) ? n[0].toLowerCase() + n.slice(1) : n.startsWith("Alpe ") ? "l'" + n : /^Grand /.test(n) ? "le " + n
    : /^(Cime|Côte|Croix|Hourquette|Montée|Rampe)\b/.test(n) ? "la " + n[0].toLowerCase() + n.slice(1)
    : /^(Ballon|Col|Collet|Cormet|Golet|Mont|Pas|Pic|Pla|Plateau|Port|Puy|Sommet)\b/.test(n) ? "le " + n[0].toLowerCase() + n.slice(1) : n;
  /* Avec « de » et « que » : « du col du Galibier », « d'Avoriaz », « qu'Avoriaz » */
  const VOY = /^[AEIOUÉ]/;
  const du = n => { const a = art(n); return a.startsWith("le ") ? "du " + a.slice(3) : a.startsWith("les ") ? "des " + a.slice(4) : (VOY.test(a) ? "d'" : "de ") + a; };
  const que = n => (VOY.test(art(n)) ? "qu'" : "que ") + art(n);
  /* Phrase sous le dernier essai */
  const say = c => {
    const w = [];
    if (c.a != null) w.push(T.a > c.a ? "plus <b>haut</b>" : T.a < c.a ? "plus <b>bas</b>" : "à la <b>même altitude</b>");
    if (!c.out && T.l !== c.l) w.push(T.l > c.l ? "plus <b>long</b>" : "plus <b>court</b>");
    if (!c.out && T.p !== c.p) w.push(T.p > c.p ? "plus <b>raide</b>" : "<b>moins raide</b>");
    const list = w.length > 1 ? w.slice(0, -1).join(", ") + " et " + w[w.length - 1] : w[0];
    const where = c.la == null ? "" : `à ${Math.round(km(c, T))} km <b>${CARDW[Math.round(bear(c, T) / 45) % 8]}</b>`;
    const s = list ? `Le col mystère est ${list} ${esc(que(c.n))}${where && ", " + where}.` : where ? `Depuis ${esc(art(c.n))}, le col mystère est ${where}.` : "";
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
    /* Même ordre que l'historique des essais (altitude, massif, pente, distance) et avec les mêmes libellés, puis les indices débloqués. Pas de longueur : l'axe du profil la donne déjà */
    return `<h3>Ce que tu sais</h3>${row("Altitude", range("a", 900, 2900, "m"))}
 <div class="kl"><span>Massif</span>${mz}</div>
 ${row("Pente moyenne", range("p", 3, 11, "%", 1))}
 ${near ? `<div class="kl"><span>Distance</span><b>à ~${near[1]} km ${CARDW[Math.round(bear(near[0], T) / 45) % 8]} ${esc(du(near[0].n))}</b></div>` : ""}
 ${miss >= 3 ? `<div class="kl"><span>Département</span><b class="hit">${esc(T.d)} ✓</b></div>` : ""}
 ${miss >= 5 ? `<div class="kl"><span>Départ</span><b class="hit">${esc(T.s)} ✓</b></div>` : ""}`;
  };

  /* Oreillette : le col du jour et 5 leurres, tirés au sort d'après le numéro du jour pour que tous les joueurs aient les mêmes (D.q6) :
     2 du même massif, 2 parmi les 8 cols les plus proches d'un autre massif, 1 à plus de 300 km ; complété au hasard si un groupe manque */
  const draw6 = () => {
    let s = N;
    const alea = () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t ^= t + Math.imul(t ^ t >>> 7, 61 | t); return ((t ^ t >>> 14) >>> 0) / 2 ** 32; };
    const rnd = a => a.map(c => [alea(), c]).sort((x, y) => x[0] - y[0]).map(p => p[1]);
    const pool = C.filter(c => c.ci !== T.ci), sel = rnd(pool.filter(c => c.m === T.m)).slice(0, 2);
    const add = (list, k) => { for (const c of rnd(list)) if (sel.length < k && !sel.includes(c)) sel.push(c); };
    add(pool.filter(c => c.m !== T.m).sort((a, b) => km(a, T) - km(b, T)).slice(0, 8), 4);
    add(pool.filter(c => km(c, T) > 300), 5);
    add(pool, 5);
    D.q6 = rnd(sel.concat(C[T.i])).map(c => c.ci);
  };
  /* Choix du niveau, ouvert depuis la pastille */
  const pop = on => { $("lvlPop").hidden = !on; $("lvl").setAttribute("aria-expanded", on); };
  $("lvl").addEventListener("click", e => { e.stopPropagation(); pop($("lvlPop").hidden); });
  $("lvlPop").addEventListener("click", e => {
    const b = e.target.closest(".lv");
    if (!b || D.g.length) return;
    if (b.dataset.l !== S.lvl) { S.lvl = b.dataset.l; save(); track("niveau-change", {niveau: S.lvl}); render(); }
    pop(false); $("lvl").focus();
  });
  document.addEventListener("click", e => { if (!$("lvlPop").hidden && !e.target.closest("#lvlPop")) pop(false); });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("lvlPop").hidden) { pop(false); $("lvl").focus(); } });

  /* Stats d'un niveau, recalculées depuis les parties gardées (S.days) : une partie sans niveau est en Hors catégorie.
     Série : jours gagnés d'affilée à ce niveau ; un jour sans partie ou perdu la coupe, un jour joué à l'autre niveau ne compte pas. */
  const stats = L => {
    const V = L === "o" ? VERDO : VERD, dist = V.map(() => 0);
    let played = 0, won = 0, sum = 0, cur = 0, best = 0;
    for (let k = 1; k <= N; k++) {
      const d = S.days[k];
      if (!d?.done) { if (k < N) cur = 0; continue; }
      if ((d.lv || "hc") !== L) continue;
      played++;
      if (d.win) { won++; sum += d.g.length; dist[d.g.length - 1]++; best = Math.max(best, ++cur); } else cur = 0;
    }
    document.querySelectorAll("#sLvl button").forEach(b => b.setAttribute("aria-pressed", b.dataset.l === L));
    $("stats").innerHTML = [[played ? Math.round(won / played * 100) + "%" : "–", "réussite"], [won ? fmt((sum / won).toFixed(1)) : "–", "moyenne"], [cur, "série"], [best, "record"]].map(f => `<div><b class="big">${f[0]}</b><span>${f[1]}</span></div>`).join("");
    const rows = V.map((v, k) => [v[0].replace(" !", ""), dist[k]]).concat([[LOSE[0], played - won, 1]]), top = Math.max(1, ...rows.map(r => r[1]));
    $("dist").innerHTML = `<p>Ton palmarès · ${played} partie${played > 1 ? "s" : ""}</p>` + rows.map(r => `<div><span>${r[0]}</span><i class="${r[2] || !r[1] ? "ko" : ""}" style="width:${(r[1] / top * 100).toFixed(1)}%">${r[1]}</i></div>`).join("");
  };
  $("sLvl").addEventListener("click", e => { const b = e.target.closest("button"); if (b) stats(b.dataset.l); });

  /* Badges, recalculés depuis les parties gardées (S.days) : les parties jouées avant leur arrivée comptent.
     Deux actions hors partie sont notées à part : S.bx.radio, jour du premier score partagé ; « cdj-gpx », date de la première trace
     téléchargée depuis une fiche (cols/col.js). Séries : jours joués d'affilée, gagnés ou non, aux deux niveaux ; un jour sans partie la coupe,
     sauf aujourd'hui tant qu'il reste à jouer. Un badge garde le jour où il a été décroché (got[id]). */
  const D0 = new Date(cal.debut + "T00:00");
  const dayDate = k => new Date(D0.getFullYear(), D0.getMonth(), D0.getDate() + k - 1);
  const VN = new Map(C.flatMap(c => c.v.map(v => [v.id, c.n])));
  const colOf = k => VN.get(cal.versants[(k - 1) % cal.versants.length]);
  const GOAL = {j3: 3, j7: 7, j21: 21, feu: 3};
  const badges = () => {
    const got = {}, set = (id, k) => { got[id] ??= k; };
    let run = 0, mj = 0;
    for (let k = 1; k <= N; k++) {
      const d = S.days[k];
      if (!d?.done) { if (k < N) run = mj = 0; continue; }
      const hc = (d.lv || "hc") === "hc", n = d.g.length, solo = hc && !d.qo;
      if (++run >= 3) set("j3", k);
      if (run >= 7) set("j7", k);
      if (run >= 21) set("j21", k);
      if (d.win && n === 1) { if (++mj >= 3) set("feu", k); set("mj", k); if (solo) set("royale", k); } else mj = 0;
      if (d.win && n === (hc ? 6 : 3)) set("grup", k);
      if (!d.win) set("balai", k);
      if (d.win && solo) set("sans", k);
      const dt = dayDate(k); if (dt.getMonth() === 6 && dt.getDate() === 14) set("myst", k);
    }
    if (S.bx?.radio) set("radio", S.bx.radio);
    let gpx = null; try { gpx = localStorage.getItem("cdj-gpx"); } catch (e) { /* stockage indisponible */ }
    if (gpx) set("musette", Math.min(N, Math.max(1, Math.round((new Date(gpx + "T00:00") - D0) / 864e5) + 1)));
    return {got, now: {j3: run, j7: run, j21: run, feu: mj}};
  };
  /* Un seul badge mis en avant en fin de partie : le plus rare de ceux décrochés aujourd'hui */
  const RARE = ["royale", "j21", "feu", "j7", "myst", "sans", "j3", "mj", "grup", "balai", "radio", "musette"];
  const BX = Object.fromEntries(BDG.map(b => [b.id, b]));
  const medal = (b, on, big) => `<span class="md${on ? " on" : ""}${b.f === "h" ? " hc" : ""}${big ? " big" : ""}" aria-hidden="true">${!on && b.f === "m" ? "<b>?</b>" : b.i.startsWith("<") ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${b.i}</svg>` : `<b>${b.i}</b>`}</span>`;
  const name = (b, on) => !on && b.f === "m" ? "Badge mystère" : b.n;
  const when = k => { const d = dayDate(k); return d.toLocaleDateString("fr-FR", {day: "numeric", month: "long", ...d.getFullYear() !== today.getFullYear() && {year: "numeric"}}); };
  /* Vignette du badge, chargée dès qu'un bouton Partager s'affiche : le menu de partage doit s'ouvrir sans attente après le toucher */
  const IMG = {};
  const SHARE = navigator.share && matchMedia("(pointer: coarse)").matches;
  const SHI = $("share").firstElementChild.outerHTML;
  const pre = id => IMG[id] ||= fetch(`/apercus/badges/${id}.jpg`).then(r => r.ok ? r.blob() : null)
    .then(b => b && new File([b], `lecoldujour-${id}.jpg`, {type: "image/jpeg"})).catch(() => null);
  let sel = null, B = {got: {}, now: {}};
  const detail = () => {
    const b = BX[sel], k = B.got[sel], on = k != null, g = GOAL[sel], c = colOf(k);
    const how = !on && b.f === "m" ? "Il se décroche un jour bien particulier…" : b.how;
    const info = on ? `Décroché le ${when(k)}${c && !["radio", "musette", "j3", "j7", "j21"].includes(sel) ? " · " + esc(c) : ""}` : g ? `Tu en es à ${Math.min(B.now[sel], g)} sur ${g}.` : "";
    $("bDet").innerHTML = `${medal(b, on)}<div><b>${esc(name(b, on))}</b>${esc(how)}${info ? `<small>${info}</small>` : ""}${!on && g ? `<span class="bar"><i style="width:${(Math.min(B.now[sel], g) / g * 100).toFixed(0)}%"></i></span>` : ""}${on ? `<button type="button" class="bsh" data-b="${sel}">${SHI}<span>Partager</span></button>` : ""}</div>`;
    if (on) pre(sel);
    document.querySelectorAll("#bGrid button").forEach(x => x.setAttribute("aria-pressed", x.dataset.b === sel));
  };
  const showBadges = () => {
    B = badges();
    const got = B.got, top = RARE.find(id => got[id] === N);
    const nb = Object.keys(got).length;
    $("bN").textContent = `${nb} sur ${BDG.length}`;
    if (S.nb !== nb) { S.nb = nb; save(); } /* repris par la sauvegarde (cols/grimpes.js) */
    $("bGrid").innerHTML = BDG.map(b => `<button type="button" data-b="${b.id}" aria-label="${esc(name(b, got[b.id] != null))}, ${got[b.id] != null ? "décroché" : "à décrocher"}">${medal(b, got[b.id] != null)}<span>${esc(name(b, got[b.id] != null))}</span></button>`).join("");
    /* Encart ouvert sur le badge du jour, sinon la prochaine série à boucler, sinon le premier à décrocher */
    sel = top || ["j3", "j7", "j21"].find(id => got[id] == null) || BDG.find(b => got[b.id] == null)?.id || "mj";
    detail();
    $("unl").hidden = !top;
    if (!top) return;
    const b = BX[top];
    $("uMd").innerHTML = medal(b, 1, 1); $("uN").textContent = b.n; $("uP").textContent = b.s;
    $("uSh").dataset.b = top; pre(top);
  };
  $("bGrid").addEventListener("click", e => { const b = e.target.closest("button"); if (b) { sel = b.dataset.b; detail(); } });
  /* Partage d'un badge : la vignette et un texte sur mobile ; sur ordinateur, la vignette est enregistrée */
  const shareBadge = async btn => {
    const b = BX[btn.dataset.b], lab = btn.lastElementChild, was = lab.textContent, file = await pre(b.id);
    const text = `Badge « ${b.n} » décroché sur Le Col du jour ! ${b.s}\nÀ toi de grimper : https://lecoldujour.fr/?partage`;
    if (SHARE) {
      try { await navigator.share(file && navigator.canShare?.({files: [file]}) ? {files: [file], text} : {text}); track("partage-badge", {badge: b.id}); } catch (e) { /* partage annulé */ }
      return;
    }
    if (!file) { lab.textContent = "Image indisponible"; } else {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(file); a.download = file.name;
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
      lab.textContent = "Image enregistrée"; track("partage-badge", {badge: b.id});
    }
    setTimeout(() => { lab.textContent = was; }, 2200);
  };
  $("bDet").addEventListener("click", e => { const b = e.target.closest(".bsh"); if (b) shareBadge(b); });
  $("uSh").addEventListener("click", () => shareBadge($("uSh")));
  /* Apparition du badge décroché à la fin d'une partie, quand sa carte arrive à l'écran */
  const popBadge = () => {
    const u = $("unl");
    if (u.hidden || RM.matches) return;
    u.classList.add("attente");
    const io = new IntersectionObserver(es => { if (es[0].isIntersecting) { io.disconnect(); u.classList.replace("attente", "entree"); } }, {threshold: .6});
    io.observe(u);
  };
  /* Invitation à changer de niveau le lendemain : après une victoire en Oreillette, ou deux Voiture-balai d'affilée en Hors catégorie.
     Masquée une semaine après un refus (S.inv : numéro du jour du refus, par niveau proposé), et quand le niveau proposé est déjà choisi. */
  const INV = {hc: ["Demain, tente le Hors catégorie", "avec l'oreillette : tu peux rouler sans. Demain, trouve le nom seul, sans propositions, en 6 essais.", "Je relève le défi", "Je garde l'oreillette", "C'est noté : demain, Hors catégorie. Bonne chance !"],
    o: ["Demain, branche l'oreillette ?", "Deux voitures-balais de suite : même les meilleurs écoutent la radio. Demain, 6 cols proposés, en 3 essais.", "Oui, demain", "Je reste en Hors catégorie", "C'est noté : demain, l'oreillette est branchée."]};
  let invTo = null;
  const invite2 = (L, n) => {
    const prev = Object.keys(S.days).map(Number).filter(k => k < N && S.days[k].done && (S.days[k].lv || "hc") === "hc").sort((a, b) => b - a)[0];
    invTo = L === "o" && D.win ? "hc" : L === "hc" && !D.win && prev != null && !S.days[prev].win ? "o" : null;
    const on = invTo && S.lvl !== invTo && !(N - (S.inv?.[invTo] ?? -99) < 7);
    $("inv").hidden = !on;
    if (!on) return;
    const t = INV[invTo];
    $("invT").textContent = t[0];
    $("invP").textContent = invTo === "hc" ? `${VERDO[n - 1][0].replace(" !", "")} ${t[1]}` : t[1];
    $("invB").hidden = false;
    $("invB").children[0].textContent = t[2]; $("invB").children[1].textContent = t[3];
  };
  $("invB").addEventListener("click", e => {
    const b = e.target.closest("button");
    if (!b || !invTo) return;
    const yes = b.dataset.c === "oui";
    track("invitation", {vers: invTo, choix: b.dataset.c});
    if (yes) { S.lvl = invTo; $("invP").textContent = INV[invTo][4]; $("invB").hidden = true; } else { (S.inv ||= {})[invTo] = N; $("inv").hidden = true; }
    save();
  });

  /* Défi : annonce au-dessus de la consigne, courte pour tenir sur une ligne, puis comparaison en fin de partie (t titre, p phrase, s première ligne du score partagé).
     Pas de vainqueur entre deux niveaux différents. */
  const essais = n => `${n} essai${n > 1 ? "s" : ""}`;
  const annonce = ({l, n}) => {
    const autre = l === lv() ? "" : l === "o" ? " avec l'oreillette" : " en Hors catégorie";
    if (autre) return `Ton ami ${n ? `: ${essais(n)}` : "a calé"}${autre}.`;
    return `Ton ami ${!n ? "n'a pas trouvé, sauve l'honneur" : n > 1 ? `a mis ${essais(n)}, fais mieux` : "a trouvé en 1 essai, à toi"} !`;
  };
  const defier = jour => {
    const vu = jour && !!D.df && !D.done;
    document.documentElement.classList.toggle("defie", vu);
    if (vu) $("defiT").textContent = annonce(D.df);
  };
  const duelAmi = ({l, n}) => {
    const moi = D.win ? D.g.length : 0;
    if (l !== lv()) return {t: "Défi relevé !", p: `Ton ami a joué en mode ${LVN[l]} : pas de vainqueur aujourd'hui.`, s: "Défi relevé !"};
    if (moi === n) return n ? {t: "Égalité !", p: `${essais(n)} chacun. On remet ça demain ?`, s: `Égalité, ${essais(n)} partout !`}
      : {t: "Égalité", p: "La voiture-balai vous a pris tous les deux. On remet ça demain ?", s: "Égalité : la voiture-balai pour tous les deux !"};
    if (moi && (!n || moi < n)) return {t: "Défi gagné !", p: n ? `${essais(moi)} contre ${n}. Va le lui dire.` : "Tu as trouvé le col, pas ton ami. Va le lui dire.", s: n ? `Défi gagné, ${essais(moi)} contre ${n} !` : "Défi gagné, j'ai trouvé le col !"};
    return {t: "Défi perdu", p: `${moi ? `${essais(moi)} contre ${n}` : `Ton ami l'a trouvé en ${essais(n)}`}. Revanche demain ?`, s: `Défi perdu${moi ? `, ${essais(moi)} contre ${n}` : ""}. Revanche demain !`};
  };

  const render = () => {
    const L = lv(), o = L === "o", max = MAX(), miss = D.g.length, on = !o && D.qa != null, lice = on ? D.qo.filter(i => !D.g.includes(i)).length : 0;
    if (o && !D.q6) { draw6(); save(); }
    $("grid").innerHTML = (miss ? `<div class="head"><div>Altitude</div><div>Massif</div><div>Longueur</div><div>Pente</div><div>Distance</div></div>` : "") +
      D.g.map((g, n) => {
        const c = guess(g);
        return `<div class="try${g === T.ci ? " win" : ""}${fresh && n === miss - 1 ? " new" : ""}"><h3>${esc(c.n)} <em>essai ${n + 1}${c.out ? " · hors jeu" : ""}</em></h3><div class="cells">${cmp(c).map((z, k) => `<div class="cell ${z.k}" style="--i:${k}">${esc(z.v)}${z.x ? `<small>${z.t ? esc(z.x) : z.x}</small>` : ""}</div>`).join("")}</div>${n === miss - 1 && g !== T.ci ? `<p class="say">${say(c)}</p>` : ""}</div>`;
      }).reverse().join("");
    /* Oreillette : pas de grille de comparaison pendant la partie, seulement les indices */
    $("grid").hidden = o && !D.done;
    $("key").hidden = !miss || o && !D.done;
    $("know").hidden = !miss || D.done || o;
    if (miss && !D.done) $("know").innerHTML = know();
    /* Indice : libellé, valeur, essais ratés pour le débloquer, phrase affichée une fois */
    const band = Math.floor(T.a / 200) * 200;
    const hints = o ? [["Altitude", `entre ${band} et ${band + 200} m`, 1, "Altitude débloquée"], ["Massif", T.m, 2, "Massif débloqué"]]
      : [["Massif", T.x, 2, "Ravito ! Le massif est débloqué."], ["Département", T.d, 3, "Musette servie : voici le département."], ["Départ", T.s, 5, "Dernier bidon : le lieu de départ."]];
    $("hints").innerHTML = hints.map(h => {
      const on = miss >= h[2] || D.done;
      return `<span class="hint${on ? " on" : ""}"><small>${h[0]}</small><b>${on ? esc(h[1]) : `après ${h[2]} essai${h[2] > 1 ? "s" : ""}`}</b></span>`;
    }).join("");
    const up = fresh && !D.done && hints.find(h => h[2] === miss);
    const rav = $("rav");
    rav.textContent = up ? up[3] : "";
    rav.classList.remove("in"); if (up) { void rav.offsetWidth; rav.classList.add("in"); rav.closest(".clues").scrollIntoView({behavior: RM.matches ? "auto" : "smooth", block: "nearest"}); }
    fresh = false;
    $("pips").innerHTML = Array.from({length: max}, (_, k) => `<i class="${k < miss ? "used" : ""}"></i>`).join("");
    const rest = max - miss;
    $("left").textContent = D.done || o ? "" : rest === 1 ? "Flamme rouge : dernier essai !" : !on ? `${rest} essais restants` : lice > rest ? `${rest} essais pour ${lice} cols en lice` : lice > 1 ? `${lice} cols en lice` : "Plus qu'un col en lice";
    $("play").hidden = D.done;
    defier(true);
    /* Pastille du niveau : se touche pour changer tant qu'aucun essai n'est joué, puis porte un cadenas */
    $("lvl").textContent = "Mode " + LVN[L]; $("lvl").classList.toggle("hc", !o); $("lvl").classList.toggle("bat", S.played > 0);
    $("lvl").disabled = miss > 0; $("lvl").title = miss ? "Niveau verrouillé pour cette partie" : "Changer de niveau";
    if (miss) pop(false);
    document.querySelectorAll(".lv").forEach(b => b.setAttribute("aria-pressed", b.dataset.l === L));
    /* Cols proposés (6 en Oreillette, 4 avec l'oreillette de secours du Hors catégorie) à la place de la saisie ; un col déjà tenté est barré */
    $("ore").hidden = o;
    $("f").hidden = on || o; $("qcm").hidden = !on && !o;
    /* Interrupteur : débrancher reste possible tant qu'aucun col proposé n'a été choisi */
    const lock = on && D.g.length > D.qa;
    $("ore").setAttribute("aria-checked", on); $("ore").disabled = lock;
    $("oreS").textContent = lock ? "Branchée jusqu'à l'arrivée" : D.qo && !on ? "Noms déjà vus : partie avec oreillette" : "Choisis parmi 4 cols";
    if (on || o) $("qT").textContent = !o ? "L'oreillette te souffle quatre noms." : rest === 1 ? "Flamme rouge : dernier essai !" : miss ? `Ça grimpe : plus que ${rest} essais !` : `Choisis un col, tu as ${rest} essais.`;
    /* Oreillette : au dernier essai, l'indice « Massif » se débloque et chaque nom porte le sien, pour s'en servir sans connaître la carte des cols */
    if (on || o) $("qOpts").innerHTML = (o ? D.q6 : D.qo).map(g => `<button type="button" data-g="${g}"${D.g.includes(g) ? " disabled" : ""}>${esc(guess(g).n)}${o && rest <= 1 ? `<small>${esc(guess(g).m)}</small>` : ""}</button>`).join("");
    $("num").textContent = D.done ? T.a + " m" : "? m";
    draw(svg);
    if (D.done) end();
  };

  const SHL = () => D.df ? "Répondre avec mon score" : "Partager mon score";
  const end = () => {
    $("end").style.display = "block";
    const n = D.g.length, L = lv(), V = L === "o" ? VERDO : VERD;
    $("verdict").textContent = D.win ? V[n - 1][0] : LOSE[0];
    $("vsub").textContent = (D.win ? V[n - 1][1] : LOSE[1](MAX())) + (L === "hc" && D.qo ? " Avec l'oreillette." : "");
    $("eLvl").textContent = "Mode " + LVN[L]; $("eLvl").classList.toggle("hc", L === "hc");
    $("duelA").hidden = !D.df;
    if (D.df) { const d = duelAmi(D.df); $("duelT").textContent = d.t; $("duelP").textContent = d.p; }
    $("share").lastElementChild.textContent = SHL();
    $("eName").textContent = T.n;
    $("eFrom").textContent = `Versant depuis ${T.s} · ${T.m} · ${T.d}`;
    $("eFigs").innerHTML = [[T.a + " m", "altitude"], [fmt(T.l) + " km", "longueur"], [fmt(T.p.toFixed(1)) + " %", "pente moy."], [T.dp + " m", "D+"]].map(f => `<div><b class="big">${esc(f[0])}</b><span>${f[1]}</span></div>`).join("");
    $("eNote").textContent = T.t + " " + T.h;
    $("eSrc").href = T.src;
    $("fOpen").href = colUrl(T.n) + "#" + T.id.slice(T.ci.length + 1);
    /* Bonus versant : seulement si le départ n'était pas déjà donné en indice (Hors catégorie : débloqué après 5 essais, donc col trouvé au 6e) */
    const vs = C[T.i].v, bonus = vs.length > 1 && D.win && (L === "o" || n <= 5);
    $("bonus").hidden = !bonus;
    if (bonus) {
      $("bQ").textContent = D.vb == null ? `Bonus : ce col a ${vs.length} versants. D'où partait le profil du jour ?` : D.vb ? "Bonus réussi : versant trouvé, une étoile en plus." : `Bonus manqué : le profil partait de ${T.s}.`;
      $("bOpts").innerHTML = D.vb == null ? vs.map((v, k) => `<button type="button" data-k="${k}">${esc(v.s)}</button>`).join("") : "";
    }
    deja();
    stats(L);
    showBadges();
    invite2(L, n);
    draw(mini, 1);
    tick();
  };
  $("fOpen").addEventListener("click", () => track("fiche-ouverte"));
  /* « Je l'ai grimpé », sous la réponse : retiré après 5 parties sans aucun col coché (S.gv, compté une fois par jour) pour ne pas insister */
  const deja = () => {
    if (!D.gv) { D.gv = true; S.gv = (S.gv || 0) + 1; save(); }
    $("deja").hidden = S.gv > 5 && !CARNET.lire().c.length;
  };
  CARNET.bouton($("eGr"), T.ci, "jeu");
  const tick = () => {
    const n = new Date(), m = new Date(n.getFullYear(), n.getMonth(), n.getDate() + 1), s = Math.max(0, Math.floor((m - n) / 1000));
    $("count").textContent = `Prochain col dans ${Math.floor(s / 3600)} h ${String(Math.floor(s % 3600 / 60)).padStart(2, "0")}. D'ici là, récupère.`;
  };
  /* Partie finie et page restée à l'écran à minuit : place au nouveau col */
  setInterval(() => { if (!D.done) return; if (new Date().toDateString() !== t0.toDateString()) location.reload(); else tick(); }, 30000);

  const confetti = () => {
    if (RM.matches) return;
    const box = $("confetti"), cs = ["#ffd100", "#1d9a57", "#ff9b1a", "#4aa3e0", "#d8261c", "#ffffff"];
    box.innerHTML = Array.from({length: 60}, (_, k) => `<i style="left:${Math.random() * 100}%;background:${cs[k % cs.length]};--dx:${(Math.random() - .5) * 160}px;--r:${Math.random() * 720 - 360}deg;animation-delay:${Math.random() * .5}s"></i>`).join("");
    setTimeout(() => { box.innerHTML = ""; }, 3200);
  };

  /* Autocomplétion : accents, articles et « col » sont ignorés (« croix fer » trouve la Croix de Fer), espaces oubliés compris (« alpe dhuez ») */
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
    const hit = all.filter(o => t.every(x => o.w.some(w => w.startsWith(x))) || norm(o.n).includes(norm(v)));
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
    let g = C.find(c => key(c.n) === key(q.value))?.ci;
    /* Un col hors jeu : d'abord par son nom entier (« Col de la Cou » n'est pas la Couillole), après les morceaux de noms du jeu sinon (« bonette ») */
    if (!g) {
      await loadNames();
      const h = C.filter(c => norm(c.n).includes(v)), o = OUT.get(key(q.value))?.n;
      g = o && (norm(o) === v || h.length !== 1) ? o : h.length === 1 ? h[0].ci : null;
    }
    if (!g) { nope("Ce col n'est pas dans notre liste. Choisis-en un parmi les suggestions."); return; }
    if (D.g.includes(g)) { nope("Déjà tenté ! Même en danseuse, ça ne passera pas mieux."); return; }
    q.value = ""; play(g);
  });
  /* Essai, saisi ou choisi parmi les cols de l'oreillette */
  const play = g => {
    $("msg").textContent = "";
    if (!D.g.length) D.lv = lv();
    D.g.push(g);
    const fin = g === T.ci || D.g.length >= MAX();
    if (fin) {
      D.done = true; D.win = g === T.ci; S.played++;
    }
    save(); fresh = true; render();
    if (D.g.length === 1) track("partie-commencee");
    /* Col tapé hors jeu, par son nom (toujours tiré de notre liste de cols) : la liste des ajouts demandés par les joueurs */
    if (!IX.has(g)) track("col-hors-jeu", {nom: g});
    if (fin) {
      /* Le col se lit à la date (un par jour) ; indices et cols hors jeu se déduisent des essais et de « col-hors-jeu ». appli : partie jouée depuis l'appli installée */
      track(D.win ? "partie-gagnee" : "partie-perdue", {essais: D.g.length, mode: D.lv, ...D.lv === "hc" && D.qo && {secours: true}, ...D.df && {defi: true}, partie: S.played, ...APPLI && {appli: true}});
      setTimeout(() => {
        $("end").scrollIntoView({behavior: RM.matches ? "auto" : "smooth", block: "start"});
        const c = $("carte"); c.classList.remove("reveal"); void c.offsetWidth; c.classList.add("reveal");
        if (D.win) confetti();
        popBadge();
      }, 750);
    }
  };

  /* Oreillette : le col du jour et 3 leurres non tentés, pris d'abord dans son massif, puis dans un massif voisin, puis ailleurs.
     Tirage fait une fois par partie (D.qo) : le même au rechargement, et rebrancher ne révèle pas d'autres leurres.
     D.qa : nombre d'essais au branchement, absent quand l'oreillette est débranchée. Une fois les noms vus, la partie compte avec l'oreillette. */
  const plug = () => {
    const near = c => c.m === T.m ? 0 : alpes(c.m) && alpes(T.m) ? 1 : 2;
    const pool = C.filter(c => c.ci !== T.ci && !D.g.includes(c.ci)).map(c => [near(c), Math.random(), c.ci]).sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    D.qo ||= pool.slice(0, 3).map(p => p[2]).concat(T.ci).map(g => [Math.random(), g]).sort((a, b) => a[0] - b[0]).map(p => p[1]);
    D.qa = D.g.length;
    save(); close(); $("msg").textContent = ""; render();
  };
  $("ore").addEventListener("click", () => {
    if (D.qa == null) return plug();
    delete D.qa; save(); render();
  });
  $("qOpts").addEventListener("click", e => {
    const b = e.target.closest("button");
    if (b && !b.disabled && !D.done) play(b.dataset.g);
  });

  /* Partage : menu de partage du système sur mobile, copie dans le presse-papiers ailleurs.
     Le lien porte le score (defi/<jour>/?o2) : l'ami qui l'ouvre est défié. Sa réponse mène à la fiche du col, dont l'aperçu montre le nom. */
  $("share").addEventListener("click", async () => {
    const n = D.g.length, L = lv(), V = L === "o" ? VERDO : VERD, row = D.g.map(g => g === T.ci ? "✅" : "❌").join("");
    const verdict = (D.win ? `${V[n - 1][0].replace(" !", "")} en ${n}/${MAX()}${D.vb ? " ⭐" : ""}` : "Voiture-balai, col non trouvé") + (L === "hc" && D.qo ? " · avec oreillette" : "");
    const txt = `${D.df ? duelAmi(D.df).s + "\n" : ""}${verdict} ${D.win ? "🚴" : "🚐"}\nLe Col du jour n°${N} · Mode ${LVN[L]}\n${row}\n` +
      (D.df ? `Découvre les infos et anecdotes de ce col : https://lecoldujour.fr${colUrl(T.n)}?partage#${T.id.slice(T.ci.length + 1)}`
        : `Tu fais ${D.win && n === 1 ? "aussi bien" : "mieux"} ? https://lecoldujour.fr/defi/${N}/?${L === "o" ? "o" : "h"}${D.win ? n : 0}`);
    /* Premier score partagé : badge Radio Tour */
    const radio = () => { track("partage"); if (!S.bx?.radio) { (S.bx ||= {}).radio = N; save(); showBadges(); } };
    if (SHARE) { try { await navigator.share({text: txt}); radio(); } catch (e) { /* partage annulé */ } return; }
    const lab = $("share").lastElementChild;
    try { await navigator.clipboard.writeText(txt); lab.textContent = "Copié ! Va narguer tes amis."; radio(); } catch (e) { lab.textContent = "Copie impossible ici"; }
    setTimeout(() => { lab.textContent = SHL(); }, 2200);
  });
  $("bOpts").addEventListener("click", e => {
    const b = e.target.closest("button");
    if (!b || D.vb != null) return;
    D.vb = +b.dataset.k === T.j; save(); end();
    if (D.vb) confetti();
  });

  /* Échauffement (mode illimité) : duels entre versants */
  const VV = C.flatMap((c, i) => c.v.map(v => Object.assign({}, c, v, {i})));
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
    defier(m === "d"); $("sub").textContent = m === "d" ? SUBD : SUBI; $("day").textContent = m === "d" ? DAY : "Échauffement";
    if (m === "i" && !cur) { duel(); track("mode-illimite"); }
    if (m === "d") { draw(svg); if (D.done) draw(mini, 1); }
  };
  $("tDaily").addEventListener("click", () => mode("d"));
  $("tInf").addEventListener("click", () => mode("i"));

  /* Une partie en cours avec des cols hors jeu attend leurs données avant d'être affichée */
  if (D.g.some(g => !IX.has(g))) loadNames().then(render); else render();
  /* Jeu affiché à qui n'a pas encore joué, compté une fois par jour et par appareil : à rapprocher de « partie-commencee » (premier essai) */
  if (!D.g.length && !D.vu) { D.vu = true; save(); track("jeu-affiche"); }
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
