document.addEventListener("click", (e) => {
  const kohde = e.target.closest("[data-varmista]");
  if (kohde && !window.confirm(kohde.dataset.varmista)) e.preventDefault();
});
document.addEventListener("click", (e) => {
  if (e.target.closest("[data-tulosta]")) window.print();
});
document.addEventListener("click", (e) => {
  const nappi = e.target.closest("[data-valilehti]");
  if (!nappi) return;
  document.querySelectorAll("[data-valilehti]").forEach((b) => b.classList.toggle("valittu", b === nappi));
  document.querySelectorAll("[data-lehti]").forEach((s) => (s.hidden = s.dataset.lehti !== nappi.dataset.valilehti));
});
document.addEventListener("click", (e) => {
  const avaa = e.target.closest("[data-avaa]");
  if (avaa) document.getElementById(avaa.dataset.avaa)?.showModal();
  const sulje = e.target.closest("[data-sulje]");
  if (sulje) document.getElementById(sulje.dataset.sulje)?.close();
});
