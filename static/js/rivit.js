// Asemakortin toistuvat rivit: "Lisää rivi" ja antennin kenttien näyttäminen tyypin mukaan.
const VALINNAISET = ["lanka_suunta_ast", "atsimuutti_ast", "pituus_m", "kulma_ast", "vahvistus_dbi", "elementit", "vastapainot"];

function lueJson(id) {
  const el = document.getElementById(id);
  return el ? JSON.parse(el.textContent) : null;
}
const ANTENNIKENTAT = lueJson("antennikentat");
const ANTENNIOLETUKSET = lueJson("antennioletukset") || {};

function paivitaAntenni(rivi, asetaOletukset) {
  const valinta = rivi.querySelector('select[name$="-laji"]');
  if (!valinta || !ANTENNIKENTAT) return;
  const naytettavat = ANTENNIKENTAT[valinta.value] || VALINNAISET;
  for (const nimi of VALINNAISET) {
    const p = rivi.querySelector('[data-kentta="' + nimi + '"]');
    if (!p) continue;
    const input = p.querySelector("input, select");
    const nayta = naytettavat.includes(nimi) || (input && input.value);
    p.hidden = !nayta;
  }
  if (asetaOletukset && ANTENNIOLETUKSET[valinta.value]) {
    const [pol, kuvio] = ANTENNIOLETUKSET[valinta.value];
    const polSel = rivi.querySelector('select[name$="-polarisaatio"]');
    const kuvioSel = rivi.querySelector('select[name$="-sateilykuvio"]');
    if (polSel) polSel.value = pol;
    if (kuvioSel) kuvioSel.value = kuvio;
  }
}

document.querySelectorAll('[data-rivit] [data-rivi]').forEach((r) => paivitaAntenni(r, false));
document.addEventListener("change", (e) => {
  if (e.target.matches('select[name$="-laji"]')) paivitaAntenni(e.target.closest("[data-rivi]"), true);
});

document.addEventListener("click", (e) => {
  const nappi = e.target.closest("[data-lisaa-rivi]");
  if (!nappi) return;
  const etuliite = nappi.dataset.lisaaRivi;
  const yhteensa = document.getElementById("id_" + etuliite + "-TOTAL_FORMS");
  const pohja = document.querySelector('template[data-pohja="' + etuliite + '"]');
  const sailio = document.querySelector('[data-rivit="' + etuliite + '"]');
  const n = parseInt(yhteensa.value, 10);
  const html = pohja.innerHTML.replace(/__prefix__/g, String(n));
  if (sailio.tagName === "TABLE") {
    const tbody = document.createElement("tbody");
    tbody.innerHTML = html;
    (sailio.querySelector("tbody") || sailio).append(...tbody.children);
  } else {
    const div = document.createElement("div");
    div.innerHTML = html;
    const uusi = div.firstElementChild;
    sailio.append(uusi);
    paivitaAntenni(uusi, true);
    if (typeof lisaaNytNapit === "function") lisaaNytNapit(uusi);
  }
  yhteensa.value = String(n + 1);
});
