"use strict";
/* Cols grimpés pour de vrai, communs au jeu, aux fiches, aux listes et à /cols/grimpes/.
   « cdj-cols » : c identifiants des cols cochés, t meilleur palier atteint par massif (gardé quand la base s'agrandit),
   a cols ajoutés depuis la dernière sauvegarde, sv jour de cette sauvegarde. */
const CARNET = (() => {
  const APPLI = matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
  const IOS = /iP(hone|ad|od)/.test(navigator.userAgent) || /Mac/.test(navigator.userAgent) && navigator.maxTouchPoints > 1;
  /* Massif : « de », « dans ». L'ordre sert au lien de sauvegarde : un nouveau massif s'ajoute à la fin */
  const MASSIFS = {"Pyrénées": ["des Pyrénées", "dans les Pyrénées"], "Alpes du Nord": ["des Alpes du Nord", "dans les Alpes du Nord"], "Alpes du Sud": ["des Alpes du Sud", "dans les Alpes du Sud"],
    "Massif central": ["du Massif central", "dans le Massif central"], "Vosges": ["des Vosges", "dans les Vosges"], "Jura": ["du Jura", "dans le Jura"], "Provence": ["de Provence", "en Provence"],
    "Corse": ["de Corse", "en Corse"], "Massif armoricain": ["du Massif armoricain", "dans le Massif armoricain"]};
  const PALIERS = ["", "En repérage", "Baroudeur", "Patron", "Légende"];
  const palier = (n, total) => n && n >= total ? 4 : n >= 3 && (n / total >= .6 || n >= 20) ? 3 : n >= 3 && (n / total >= .25 || n >= 5) ? 2 : n ? 1 : 0;
  const titre = (m, l) => l === 1 ? `En repérage ${MASSIFS[m][1]}` : `${PALIERS[l]} ${MASSIFS[m][0]}`;
  const pl = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;

  const lire = () => {
    let d = null;
    try { d = JSON.parse(localStorage.getItem("cdj-cols")); } catch (e) { /* stockage indisponible */ }
    return {c: [], t: {}, a: 0, sv: null, ...d};
  };
  const ecrire = d => { try { localStorage.setItem("cdj-cols", JSON.stringify(d)); return true; } catch (e) { return false; } };

  /* Base : [{id, m}], lue dans la page quand elle y est, sinon dans data/cols.json */
  let promesse = null;
  const base = () => promesse ||= fetch("/data/cols.json").then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(d => d.cols.map(c => ({id: c.id, m: c.massif}))).catch(e => { promesse = null; throw e; });
  /* Par massif : n cols grimpés sur t, palier l ; mieux : massif du meilleur titre ; suite : titre suivant le plus proche, à k cols */
  const bilan = (B, d = lire()) => {
    const la = new Set(d.c), per = {};
    for (const m in MASSIFS) {
      const L = B.filter(c => c.m === m), n = L.filter(c => la.has(c.id)).length;
      per[m] = {n, t: L.length, l: n ? Math.max(d.t[m] || 0, palier(n, L.length)) : 0};
    }
    const vus = Object.keys(per).filter(m => per[m].n), part = m => per[m].n / per[m].t;
    const suite = vus.filter(m => per[m].l < 4).map(m => { let k = 1; while (palier(per[m].n + k, per[m].t) <= per[m].l) k++; return {m, k, l: palier(per[m].n + k, per[m].t)}; })
      .sort((a, b) => a.k - b.k || per[b.m].n - per[a.m].n)[0];
    return {per, vus, n: vus.reduce((s, m) => s + per[m].n, 0), total: B.length, mieux: [...vus].sort((a, b) => per[b].l - per[a].l || part(b) - part(a))[0], suite};
  };
  const titres = b => `<dl class="tt"><div><dt>Meilleur titre</dt><dd><b class="big">${titre(b.mieux, b.per[b.mieux].l)}</b><span>${b.per[b.mieux].n} sur ${b.per[b.mieux].t}</span></dd></div>`
    + (b.suite ? `<div><dt>Prochain titre</dt><dd><b class="big">${titre(b.suite.m, b.suite.l)}</b><span>dans ${pl(b.suite.k, "col")}</span></dd></div>` : "") + "</dl>";

  /* Annonce en bas de l'écran, cinq secondes : gras, texte, puis un bouton ou un lien facultatif [libellé, action ou adresse] */
  let minuteur = 0;
  const annonce = (gras, texte, action) => {
    document.querySelector(".toast")?.remove(); clearTimeout(minuteur);
    const d = document.createElement("div"), p = document.createElement("p");
    d.className = "toast"; d.setAttribute("role", "status");
    if (gras) { const b = document.createElement("b"); b.className = "big"; b.textContent = gras; p.append(b); }
    p.append(texte); d.append(p);
    if (action) {
      const [lab, f] = action, x = document.createElement(typeof f === "string" ? "a" : "button");
      if (typeof f === "string") x.href = f; else { x.type = "button"; x.addEventListener("click", () => { d.remove(); f(); }); }
      x.textContent = lab; d.append(x);
    }
    (document.querySelector("dialog[open]") || document.body).append(d);
    minuteur = setTimeout(() => d.remove(), 5000);
  };

  /* Coche ou décoche un col. ou : endroit du site, pour la mesure ; maj : met la page à jour (aussi après « Annuler ») ; B : base déjà lue */
  const basculer = async (id, ou, maj, B) => {
    const avant = lire(), on = !avant.c.includes(id), d = {...avant, t: {...avant.t}, c: on ? [...avant.c, id] : avant.c.filter(x => x !== id), a: Math.max(0, avant.a + (on ? 1 : -1))};
    if (!ecrire(d)) { annonce("", "Ton navigateur bloque l'enregistrement : ce col ne peut pas être coché."); return; }
    maj();
    if (on) window.umami?.track("col-grimpe", {ou});
    let gagne = null, p = null, m = null;
    try {
      B ||= await base();
      m = B.find(c => c.id === id)?.m;
      p = bilan(B, d).per[m];
      const ancien = bilan(B, avant).per[m].l, frais = lire();
      gagne = on && p.l > Math.max(1, ancien);
      frais.t[m] = on ? p.l : palier(p.n, p.t);
      ecrire(frais);
    } catch (e) { /* sans la base, le col est coché et son titre sera calculé plus tard */ }
    const voir = ou === "page" ? undefined : ["Voir", "/cols/grimpes/"];
    if (!on) annonce("", "Retiré de tes cols.", ["Annuler", () => { ecrire(avant); maj(); }]);
    else if (gagne) annonce(`Te voilà ${titre(m, p.l)} !`, `${p.n} cols sur ${p.t} ${MASSIFS[m][1]}.`, voir);
    else if (ou !== "page") annonce("", d.c.length > 1 ? `Ajouté à tes cols : ${d.c.length} au total.` : "Ton premier col est coché.", voir);
  };
  /* Bouton « Je l'ai grimpé » d'une fiche ou de la fin de partie */
  const bouton = (b, id, ou) => {
    const maj = () => { const on = lire().c.includes(id); b.setAttribute("aria-pressed", on); b.lastElementChild.textContent = on ? "Grimpé" : "Je l'ai grimpé"; };
    maj();
    b.addEventListener("click", () => basculer(id, ou, maj));
    addEventListener("pageshow", maj);
  };
  return {APPLI, IOS, MASSIFS, PALIERS, palier, titre, pl, lire, ecrire, bilan, titres, annonce, basculer, bouton};
})();
