"use strict";
/* Liste des cols : recherche, filtres (difficulté, Tour) et tri, sur les cartes déjà dans la page */
const norm = s => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const q = document.getElementById("q"), sort = document.getElementById("tri"), count = document.getElementById("nb"), empty = document.getElementById("vide");
const list = document.getElementById("cols"), cards = [...list.children], chips = [...document.querySelectorAll("[data-f]")];
let f = null;
const run = () => {
  const t = norm(q.value.trim());
  let n = 0, v = 0;
  cards.forEach(c => {
    const ok = (!t || c.dataset.q.includes(t)) && (!f || c.dataset.f.split(" ").includes(f));
    c.hidden = !ok;
    if (ok) { n++; v += +c.dataset.nv; }
  });
  count.textContent = `${n} col${n > 1 ? "s" : ""}, ${v} versant${v > 1 ? "s" : ""}`;
  empty.hidden = n > 0;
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
