"use strict";
/* Page « Tes cols grimpés » : bilan, cochage (#cocher), image à partager, sauvegarde et restauration par un lien (#s=…).
   La base est lue dans les lignes à cocher, déjà dans la page. */
const $ = id => document.getElementById(id);
const sp = n => String(n).replace(/\B(?=(\d{3})+$)/g, " ");
const track = (name, data) => window.umami?.track(name, data);
const {APPLI, IOS, MASSIFS, PALIERS, pl, lire, ecrire, bilan, annonce} = CARNET;
const lignes = [...document.querySelectorAll("#cocher section label")], groupes = [...document.querySelectorAll("#cocher section")];
const B = lignes.map(l => { const i = l.querySelector("input"), d = i.dataset; return {id: i.value, m: l.closest("section").dataset.m, num: +d.num, a: +d.a, dp: +d.dp, n: l.querySelector("b").textContent, l, i}; });
const PAR = new Map(B.map(c => [c.id, c])), NUM = new Map(B.map(c => [c.num, c.id]));
const PARTAGE = navigator.share && matchMedia("(pointer: coarse)").matches;
const jeu = () => { try { return JSON.parse(localStorage.getItem("cdj-v5")); } catch (e) { return null; } };
const parties = days => Object.values(days || {}).filter(d => d.done).length;
const dateLongue = d => d.toLocaleDateString("fr-FR", {day: "numeric", month: "long", year: "numeric"});

/* ---------- Lien de sauvegarde ----------
   Octets : version, jour de la sauvegarde (2), niveau de jeu, record de l'Échauffement (2), jour du premier score partagé (2),
   jour de la première trace GPX (2), badges, un palier par massif, nombre d'octets de cols puis un bit par col (numéro « num » de data/cols.json),
   nombre d'essais du jour puis leurs cols (2 octets chacun), enfin un octet par jour depuis le col n°1 :
   1 partie finie, 2 gagnée, 4 à 16 nombre d'essais, 32 Hors catégorie, 64 avec l'oreillette de secours.
   Le tout reste derrière « # » : le navigateur ne l'envoie à aucun serveur. */
const URL_SV = "https://lecoldujour.fr/cols/grimpes/#s=", J1 = new Date("2026-12-17T00:00"), KM = Object.keys(MASSIFS);
const numJour = d => Math.max(1, Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - J1) / 864e5) + 1);
const jourNum = k => new Date(J1.getFullYear(), J1.getMonth(), J1.getDate() + k - 1);
const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const deux = n => { const v = Math.min(65535, n || 0); return [v & 255, v >> 8]; };
const coder = () => {
  const d = lire(), S = jeu() || {}, N = numJour(new Date()), days = S.days || {}, b = bilan(B, d);
  let gpx = null; try { gpx = localStorage.getItem("cdj-gpx"); } catch (e) { /* stockage indisponible */ }
  const cols = new Uint8Array(Math.ceil((Math.max(...B.map(c => c.num)) + 1) / 8));
  d.c.forEach(id => { const n = PAR.get(id)?.num; if (n != null) cols[n >> 3] |= 1 << (n & 7); });
  /* Partie du jour : le jeu réaffiche ses essais, il lui faut les cols ; un col hors base la laisse de côté */
  const ce = days[N]?.done ? days[N].g.map(id => PAR.get(id)?.num) : [], entier = ce.every(n => n != null);
  const js = [];
  for (let k = 1; k <= N; k++) {
    const j = days[k];
    js.push(j?.done && (k < N || entier) ? 1 | (j.win ? 2 : 0) | j.g.length << 2 | ((j.lv || "hc") === "hc" ? 32 : 0) | (j.qo ? 64 : 0) : 0);
  }
  const o = [1, ...deux(N), S.lvl === "hc" ? 1 : 0, ...deux(S.iBest), ...deux(S.bx?.radio), ...deux(gpx ? numJour(new Date(gpx + "T00:00")) : 0), S.nb || 0,
    KM.length, ...KM.map(m => b.per[m].l), cols.length, ...cols, entier ? ce.length : 0, ...(entier ? ce.flatMap(deux) : []), ...js];
  return URL_SV + btoa(String.fromCharCode(...o)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
};
/* Sauvegarde contenue dans un texte collé ou un lien ouvert ; null si elle est absente ou coupée */
const decoder = texte => {
  try {
    const o = Uint8Array.from(atob(/#s=([\w-]+)/.exec(texte)[1].replace(/-/g, "+").replace(/_/g, "/")), c => c.charCodeAt(0));
    let i = 0;
    const un = () => { if (i >= o.length) throw new RangeError(); return o[i++]; }, duo = () => un() + 256 * un(), liste = (n, f) => Array.from({length: n}, f);
    if (un() !== 1) return null;
    const r = {N: duo(), lvl: un() ? "hc" : "o", iBest: duo(), radio: duo(), gpx: duo(), nb: un(), t: {}, c: [], days: {}};
    liste(un(), un).forEach((l, k) => { if (KM[k] && l) r.t[KM[k]] = Math.min(4, l); });
    liste(un(), un).forEach((x, k) => { for (let b = 0; b < 8; b++) if (x >> b & 1 && NUM.has(k * 8 + b)) r.c.push(NUM.get(k * 8 + b)); });
    const ce = liste(un(), duo).map(n => NUM.get(n));
    if (o.length - i !== r.N) return null;
    for (let k = 1; k <= r.N; k++) {
      const x = un(), n = x >> 2 & 7;
      if (!(x & 1) || k === r.N && ce.some(id => !id)) continue;
      r.days[k] = {g: k === r.N ? ce : Array(n).fill(""), done: true, win: !!(x & 2), lv: x & 32 ? "hc" : "o", ...x & 64 && {qo: [], qa: 0}};
    }
    return r;
  } catch (e) { return null; }
};
/* Restaurer complète ce qui est déjà là : une partie jouée ici l'emporte, aucun col n'est retiré */
const restaurer = r => {
  const d = lire(), avant = d.c.length, S = {days: {}, played: 0, iBest: 0, iCur: 0, iWk: "", iWkBest: 0, ...jeu()}, neuf = !parties(S.days);
  const extra = d.c.filter(id => !r.c.includes(id)).length;
  d.c = [...new Set([...d.c, ...r.c])];
  KM.forEach(m => { d.t[m] = Math.max(d.t[m] || 0, r.t[m] || 0); });
  KM.forEach(m => { d.t[m] = bilan(B, d).per[m].l; });
  d.a = extra; d.sv = iso(jourNum(r.N));
  for (const k in r.days) if (!S.days[k]?.done) S.days[k] = r.days[k];
  S.played = Math.max(S.played, parties(S.days)); S.iBest = Math.max(S.iBest, r.iBest); S.nb = Math.max(S.nb || 0, r.nb);
  if (neuf && parties(r.days)) S.lvl = r.lvl;
  if (r.radio) (S.bx ||= {}).radio = Math.min(S.bx.radio || r.radio, r.radio);
  if (!ecrire(d)) { annonce("", "Ton navigateur bloque l'enregistrement : impossible de restaurer ici."); return; }
  localStorage.setItem("cdj-v5", JSON.stringify(S));
  if (r.gpx && !localStorage.getItem("cdj-gpx")) localStorage.setItem("cdj-gpx", iso(jourNum(r.gpx)));
  track("restauration");
  const n = d.c.length - avant;
  recu = null; try { sessionStorage.removeItem("cdj-lien"); } catch (e) { /* stockage indisponible */ }
  aller("");
  annonce("Tout est de retour", n ? `${pl(n, "col")} retrouvé${n > 1 ? "s" : ""}.` : "Tout était déjà là.");
};
const chiffres = r => `<div class="fg">${[[r.c.length, r.c.length > 1 ? "cols grimpés" : "col grimpé"], ...parties(r.days) ? [[parties(r.days), parties(r.days) > 1 ? "parties" : "partie"]] : [], ...r.nb ? [[r.nb, r.nb > 1 ? "badges" : "badge"]] : []].map(([n, t]) => `<div><b class="big">${n}</b><span>${t}</span></div>`).join("")}</div>`;

/* ---------- Vues : bilan, cochage, lien ouvert ---------- */
let texteLien = null; try { texteLien = sessionStorage.getItem("cdj-lien"); } catch (e) { /* stockage indisponible */ }
let recu = texteLien && decoder(texteLien), dernier = null;
const aller = h => { history.pushState(null, "", location.pathname + (h && "#" + h)); vue(); };
const vue = () => {
  const h = location.hash.slice(1), v = h === "cocher" ? "cocher" : recu ? "lien" : "moi";
  ["moi", "cocher", "lien"].forEach(x => { $(x).hidden = x !== v; });
  $("titre").textContent = {moi: "Tes cols grimpés", cocher: "Coche tes cols", lien: "Retrouve tes cols"}[v];
  if (v === "moi") moi();
  if (v === "cocher") { dernier = null; coches(); }
  if (v === "lien") $("lC").innerHTML = `<p>Ta sauvegarde du ${dateLongue(jourNum(recu.N))} est arrivée. Où veux-tu la retrouver ?</p>${chiffres(recu)}`;
  if (h === "restaurer") ouvrir("dRes"); else if (h === "sauvegarde") $("sauvegarde").scrollIntoView(); else scrollTo(0, 0);
};
const moi = () => {
  const d = lire(), b = bilan(B, d), L = B.filter(c => d.c.includes(c.id)), haut = [...L].sort((x, y) => y.a - x.a)[0];
  $("plein").hidden = $("parMassif").hidden = !b.n; $("vide").hidden = !!b.n;
  $("rap").hidden = d.a < 5;
  $("rap").textContent = d.sv ? `${d.a} cols ajoutés depuis ta dernière sauvegarde.` : `${d.a} cols pas encore sauvegardés.`;
  if (!b.n) return;
  $("k").textContent = b.n; $("u").textContent = `col${b.n > 1 ? "s" : ""} grimpé${b.n > 1 ? "s" : ""} sur ${b.total}`;
  $("tt").innerHTML = CARNET.titres(b);
  document.querySelectorAll(".mp circle").forEach(c => { const on = d.c.includes(c.dataset.i); c.classList.toggle("on", on); c.setAttribute("r", on ? 14 : 6); if (on) c.parentNode.append(c); });
  $("fg").innerHTML = [[sp(haut.a) + " m", haut.n + ", ton toit"], [sp(L.reduce((s, c) => s + c.dp, 0)) + " m", "de montée, au moins"], [`${b.vus.length} sur ${KM.length}`, "massifs visités"]].map(([n, t]) => `<div><b class="big">${n}</b><span>${t}</span></div>`).join("");
  $("ms").innerHTML = [...b.vus].sort((x, y) => b.per[y].n - b.per[x].n).map(m => { const p = b.per[m]; return `<details><summary><span><b class="big">${m}</b><small>${p.n} sur ${p.t}</small></span><i class="pb"><i style="width:${p.n / p.t * 100}%"></i></i><small>${CARNET.titre(m, p.l)}</small></summary><ul>${L.filter(c => c.m === m).map(c => `<li><a href="${c.l.dataset.u}">${c.n}</a><span>${sp(c.a)} m</span></li>`).join("")}</ul></details>`; }).join("");
  const reste = KM.filter(m => !b.per[m].n);
  $("reste").textContent = reste.length ? `Pas encore visité${reste.length > 1 ? "s" : ""} : ${reste.join(", ")}.` : "";
};

/* ---------- Cochage ---------- */
/* Compteur du bas : massif du dernier col touché, sinon le meilleur titre */
const coches = () => {
  const d = lire(), b = bilan(B, d);
  B.forEach(c => { c.i.checked = d.c.includes(c.id); });
  groupes.forEach(g => { const p = b.per[g.dataset.m]; g.querySelector("h2 span").textContent = `${p.n} sur ${p.t}`; });
  const p = b.per[dernier];
  $("cN").textContent = pl(b.n, "col");
  $("cT").textContent = p ? `${dernier} : ${p.n} sur ${p.t}${p.l > 1 ? ", " + PALIERS[p.l] : ""}` : b.n ? CARNET.titre(b.mieux, b.per[b.mieux].l) : "Coche ton premier col";
};
$("cocher").addEventListener("change", e => {
  const c = PAR.get(e.target.value);
  if (c) { dernier = c.m; CARNET.basculer(c.id, "page", coches, B); }
});
const mots = s => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/œ/g, "oe").split(/[^a-z0-9]+/).filter(w => w && !/^(l|le|la|les|d|de|du|des)$/.test(w)).map(w => w === "st" ? "saint" : w === "ste" ? "sainte" : w);
lignes.forEach(l => { l.mots = mots(l.dataset.q); });
let massif = "";
const trier = () => {
  const t = mots($("q").value); let n = 0;
  groupes.forEach(g => {
    let v = 0;
    g.querySelectorAll("label").forEach(l => { const ok = (!massif || massif === g.dataset.m) && t.every(x => l.mots.some(w => w.startsWith(x))); l.hidden = !ok; v += ok; });
    g.hidden = !v; n += v;
  });
  $("rien").hidden = n > 0;
  $("manque").href = `mailto:bonjour@kevinmassaloup.fr?subject=${encodeURIComponent("Il manque un col")}&body=${encodeURIComponent(`Bonjour, je ne trouve pas ce col : ${$("q").value.trim()}`)}`;
};
$("q").addEventListener("input", trier);
$("manque").addEventListener("click", () => track("col-manquant"));
$("fm").addEventListener("click", e => {
  const b = e.target.closest("button"); if (!b) return;
  massif = b.dataset.m; $("fm").querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b));
  trier(); scrollTo(0, 0);
});

/* ---------- Image à partager : 1080 × 1350, dessinée sur l'appareil ---------- */
let fichier = null;
const image = async () => {
  await Promise.all([document.fonts.load('italic 800 80px "Barlow Condensed"'), document.fonts.load("600 40px Barlow")]);
  const d = lire(), b = bilan(B, d), p = b.per[b.mieux], cv = document.createElement("canvas"), x = cv.getContext("2d");
  cv.width = 1080; cv.height = 1350; x.textAlign = "center";
  const ligne = (t, taille, y, c) => { let s = taille; do x.font = `italic 800 ${s}px "Barlow Condensed"`; while (x.measureText(t).width > 960 && (s -= 2)); x.fillStyle = c; x.fillText(t, 540, y); };
  x.fillStyle = "#13202c"; x.fillRect(0, 0, 1080, 1350); x.fillStyle = "#ffd100"; x.fillRect(0, 0, 1080, 372);
  ligne(b.n > 1 ? `J'ai grimpé ${b.n} cols de France` : "J'ai grimpé mon premier col", 104, 150, "#1a1a12");
  ligne(CARNET.titre(b.mieux, p.l), 76, 250, "#1a1a12");
  x.font = "600 36px Barlow"; x.fillText(p.l > 1 ? `${p.n} sur ${p.t} ${MASSIFS[b.mieux][1]}` : `${pl(p.n, "col")} sur ${p.t}`, 540, 320);
  x.save(); x.translate(108, 372); x.scale(.83, .83); x.fillStyle = "#223c52"; x.strokeStyle = "#13202c"; x.lineWidth = 1.5;
  document.querySelectorAll(".mp path").forEach(f => { const c = new Path2D(f.getAttribute("d")); x.fill(c); x.stroke(c); });
  document.querySelectorAll(".mp circle").forEach(c => {
    const on = c.classList.contains("on");
    x.beginPath(); x.arc(c.getAttribute("cx"), c.getAttribute("cy"), on ? 15 : 5, 0, 7); x.fillStyle = on ? "#ffd100" : "#6c879d"; x.fill();
    if (on) { x.lineWidth = 4; x.stroke(); }
  });
  x.restore();
  ligne("Et toi, combien ?", 72, 1235, "#fff"); x.font = "600 38px Barlow"; x.fillStyle = "#ffd100"; x.fillText("lecoldujour.fr/cols/grimpes", 540, 1295);
  return new Promise(ok => cv.toBlob(f => ok(new File([f], "lecoldujour-mes-cols.png", {type: "image/png"})), "image/png"));
};
$("partager").addEventListener("click", async () => {
  fichier = await image();
  const im = $("im"); URL.revokeObjectURL(im.src); im.src = URL.createObjectURL(fichier);
  $("envImg").lastElementChild.textContent = PARTAGE ? "Partager" : "Enregistrer l'image";
  ouvrir("dImg");
});
$("envImg").addEventListener("click", async () => {
  const n = lire().c.length, text = `${n > 1 ? `J'ai grimpé ${n} cols de France` : "J'ai grimpé mon premier col"}. Et toi, combien ?\nhttps://lecoldujour.fr/cols/grimpes/?partage`;
  if (PARTAGE) {
    try { await navigator.share(navigator.canShare?.({files: [fichier]}) ? {files: [fichier], text} : {text}); } catch (e) { return; /* partage annulé */ }
  } else {
    const a = document.createElement("a"); a.href = $("im").src; a.download = fichier.name; document.body.append(a); a.click(); a.remove();
  }
  track("partage-cols"); $("dImg").close();
});

/* ---------- Sauvegarder, restaurer ---------- */
const ouvrir = id => { if (!$(id).open) $(id).showModal(); };
/* Les trois étapes ne sont montrées qu'à la première sauvegarde ; ensuite, le menu de partage s'ouvre directement */
const envoyer = async () => {
  const text = `Ma sauvegarde Le Col du jour, ${dateLongue(new Date())}\nOuvre ce lien pour retrouver tes cols, tes stats et tes badges :\n${coder()}`;
  try { if (PARTAGE) await navigator.share({text}); else await navigator.clipboard.writeText(text); } catch (e) {
    if (e.name !== "AbortError") annonce("", "Envoi impossible depuis ce navigateur.");
    return;
  }
  ecrire({...lire(), a: 0, sv: iso(new Date())});
  track("sauvegarde"); $("dSauv").close(); moi();
  annonce("C'est sauvegardé", PARTAGE ? "Pour retrouver ton lien, cherche « Col du jour » dans tes messages." : "Lien copié : colle-le dans un mail ou une note.");
};
$("sauver").addEventListener("click", () => {
  if (lire().sv) { envoyer(); return; }
  const n = lire().c.length, S = jeu(), p = parties(S?.days);
  $("dT").textContent = [n && pl(n, "col"), p && pl(p, "partie"), S?.nb && pl(S.nb, "badge")].filter(Boolean).join(", ") || "Tes cols, tes stats et tes badges";
  $("envLab").textContent = PARTAGE ? "M'envoyer le lien" : "Copier le lien";
  ouvrir("dSauv");
});
$("envoyer").addEventListener("click", envoyer);
document.querySelectorAll("[data-restaurer]").forEach(b => b.addEventListener("click", () => ouvrir("dRes")));
const lireColle = () => {
  const r = decoder($("rl").value);
  $("re").hidden = !!r; $("rOk").hidden = !r; $("rForm").hidden = !!r;
  if (r) { $("rC").innerHTML = `<p>Ta sauvegarde du ${dateLongue(jourNum(r.N))} :</p>${chiffres(r)}`; $("rGo").onclick = () => { $("dRes").close(); restaurer(r); }; }
};
$("rl").addEventListener("input", () => { $("re").hidden = true; });
$("lireLien").addEventListener("click", lireColle);
$("coller").hidden = !navigator.clipboard?.readText;
$("coller").addEventListener("click", async () => { try { $("rl").value = await navigator.clipboard.readText(); lireColle(); } catch (e) { $("rl").focus(); /* collage refusé : à la main */ } });
$("dRes").addEventListener("close", () => { $("rl").value = ""; $("re").hidden = $("rOk").hidden = true; $("rForm").hidden = false; if (location.hash === "#restaurer") history.replaceState(null, "", location.pathname); });
$("ici").addEventListener("click", () => restaurer(recu));
$("copier").addEventListener("click", async () => { try { await navigator.clipboard.writeText(URL_SV + texteLien.slice(3)); annonce("", "Sauvegarde copiée. Ouvre maintenant l'appli."); } catch (e) { annonce("", "Copie impossible ici : retourne dans ton message et copie le lien."); } });
document.querySelectorAll("dialog").forEach(d => d.addEventListener("click", e => { if (e.target === d || e.target.closest("[data-fermer]")) d.close(); }));

/* Sur iPhone et iPad, un lien s'ouvre dans le navigateur, qui ne partage pas ses données avec l'appli */
$("lApp").hidden = $("lIci").hidden = !IOS || APPLI;
$("saf").hidden = APPLI || !/^((?!chrome|android).)*safari/i.test(navigator.userAgent);
if (new URLSearchParams(location.search).has("partage")) { track("arrivee-partage-cols"); history.replaceState(null, "", location.pathname + location.hash); }
if (texteLien && !recu) { try { sessionStorage.removeItem("cdj-lien"); } catch (e) { /* stockage indisponible */ } annonce("", "Ce lien de sauvegarde est incomplet. Copie le message entier, puis choisis Restaurer."); }
/* Un lien de sauvegarde ouvert dans un onglet déjà sur cette page : on repart du début */
addEventListener("hashchange", () => { if (location.hash.startsWith("#s=")) location.reload(); else vue(); });
addEventListener("pageshow", e => { if (e.persisted) vue(); });
vue();
