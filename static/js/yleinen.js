document.addEventListener("click", (e) => {
  const kohde = e.target.closest("[data-varmista]");
  if (kohde && !window.confirm(kohde.dataset.varmista)) e.preventDefault();
});
