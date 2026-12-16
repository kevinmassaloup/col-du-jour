"use strict";
/* Liste des cols : recherche, filtres (difficulté, Tour), tri et carte, sur les cartes déjà dans la page */
const norm = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const q = document.getElementById("q"), sort = document.getElementById("tri"), count = document.getElementById("nb"), empty = document.getElementById("vide");
const list = document.getElementById("cols"), cards = [...list.children], chips = [...document.querySelectorAll("button[data-f]")];
const pins = new Map([...document.querySelectorAll(".pins a")].map(a => [a.dataset.i, a])), pop = document.getElementById("pop");
let f = null, cur = null;
/* Un point touché sur la carte : on montre la carte du col sous la carte de France, le lien mène à sa page */
const show = a => {
  cur = a;
  pins.forEach(p => p.classList.toggle("sel", p === a));
  pop.hidden = !a;
  pop.replaceChildren(...(a ? [cards.find(c => c.dataset.i === a.dataset.i).cloneNode(true)] : []));
};
pins.forEach(a => a.addEventListener("click", ev => {
  if (a === cur) return;
  ev.preventDefault();
  show(a);
}));
const res = document.querySelector(".res"), views = [...document.querySelectorAll("[data-v]")];
views.forEach(b => b.addEventListener("click", () => {
  res.classList.toggle("vc", b.dataset.v === "carte");
  views.forEach(x => x.setAttribute("aria-pressed", x === b));
}));
const run = () => {
  const t = norm(q.value.trim());
  let n = 0, v = 0;
  cards.forEach(c => {
    const ok = (!t || c.dataset.q.includes(t)) && (!f || c.dataset.f.split(" ").includes(f));
    c.hidden = !ok;
    pins.get(c.dataset.i).toggleAttribute("hidden", !ok);
    if (ok) { n++; v += +c.dataset.nv; }
  });
  count.textContent = `${n} col${n > 1 ? "s" : ""}, ${v} versant${v > 1 ? "s" : ""}`;
  empty.hidden = n > 0;
  if (cur && cur.hasAttribute("hidden")) show(null);
};
chips.forEach(b => b.addEventListener("click", () => {
  f = f === b.dataset.f ? null : b.dataset.f;
  chips.forEach(c => c.setAttribute("aria-pressed", c.dataset.f === f));
  run();
}));
q.addEventListener("input", run);
sort.addEventListener("change", () => {
  const k = sort.value;
  cards.sort((a, b) => k === "nom" ? a.dataset.nom.localeCompare(b.dataset.nom, "fr") : b.dataset[k] - a.dataset[k] || a.dataset.nom.localeCompare(b.dataset.nom, "fr"));
  list.append(...cards);
});
document.getElementById("raz").addEventListener("click", () => { q.value = ""; f = null; chips.forEach(c => c.setAttribute("aria-pressed", false)); run(); q.focus(); });
