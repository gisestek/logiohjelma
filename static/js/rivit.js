// "Lisää rivi" -napit asemakortin toistuville riveille (Djangon formset).
document.addEventListener("click", (e) => {
  const nappi = e.target.closest("[data-lisaa-rivi]");
  if (!nappi) return;
  const etuliite = nappi.dataset.lisaaRivi;
  const yhteensa = document.getElementById("id_" + etuliite + "-TOTAL_FORMS");
  const pohja = document.querySelector('template[data-pohja="' + etuliite + '"]');
  const taulu = document.querySelector('table[data-rivit="' + etuliite + '"] tbody') || document.querySelector('table[data-rivit="' + etuliite + '"]');
  const n = parseInt(yhteensa.value, 10);
  const html = pohja.innerHTML.replace(/__prefix__/g, String(n));
  const tbody = document.createElement("tbody");
  tbody.innerHTML = html;
  taulu.append(...tbody.children);
  yhteensa.value = String(n + 1);
});
