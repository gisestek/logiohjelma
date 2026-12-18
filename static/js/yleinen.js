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

// "Nyt"-nappi jokaisen päivämäärä- ja aikakentän viereen. Ajat ovat UTC:tä.
function lisaaNytNapit(juuri) {
  (juuri || document).querySelectorAll('input[type="datetime-local"]:not([data-nyt])').forEach((kentta) => {
    kentta.dataset.nyt = "1";
    const nappi = document.createElement("button");
    nappi.type = "button";
    nappi.className = "toissijainen nyt";
    nappi.textContent = "Nyt";
    nappi.title = "Aseta nykyinen aika (UTC)";
    nappi.addEventListener("click", () => {
      const sekunnit = kentta.step === "1";
      kentta.value = new Date().toISOString().slice(0, sekunnit ? 19 : 16);
      kentta.dispatchEvent(new Event("change", { bubbles: true }));
    });
    const kaari = document.createElement("span");
    kaari.className = "aikakentta";
    kentta.replaceWith(kaari);
    kaari.append(kentta, nappi);
  });
}
lisaaNytNapit();

// Valitse kaikki -ruutu taulukon otsikossa
document.addEventListener("change", (e) => {
  const kaikki = e.target.closest("[data-valitse-kaikki]");
  if (!kaikki) return;
  document.querySelectorAll(`input[type="checkbox"][name="${kaikki.dataset.valitseKaikki}"]`).forEach((r) => (r.checked = kaikki.checked));
});

// Kenttien näyttäminen valinnan mukaan (esim. energialomake: lähde → kentät)
(function () {
  const data = document.getElementById("riippuvuudet");
  const ohjaaja = document.getElementById("id_lahde");
  if (!data || !ohjaaja) return;
  const riippuvuudet = JSON.parse(data.textContent);
  const paivita = () => {
    Object.entries(riippuvuudet).forEach(([kentta, arvot]) => {
      const kaari = document.querySelector(`[data-kentta="${kentta}"]`);
      if (kaari) kaari.hidden = Boolean(ohjaaja.value) && !arvot.includes(ohjaaja.value);
    });
  };
  ohjaaja.addEventListener("change", paivita);
  paivita();
})();
