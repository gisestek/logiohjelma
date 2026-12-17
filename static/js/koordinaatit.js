// Näyttää syötetyn koordinaatin kaikissa muodoissa. Muunnos tehdään omalla palvelimella.
(function () {
  const kentta = document.getElementById("id_koordinaatti");
  const esikatselu = document.getElementById("koordinaattiesikatselu");
  const nappi = document.getElementById("oma-sijainti");
  if (!kentta || !esikatselu) return;
  let ajastin;
  function paivita() {
    const q = kentta.value.trim();
    if (!q) { esikatselu.textContent = ""; return; }
    fetch(esikatselu.dataset.url + "?q=" + encodeURIComponent(q), { credentials: "same-origin" })
      .then((r) => r.json())
      .then((d) => {
        esikatselu.textContent = "";
        if (d.virhe) { esikatselu.textContent = d.virhe; return; }
        for (const [nimi, arvo] of [["WGS84", d.dms], ["MGRS", d.mgrs], ["Lokaattori", d.lokaattori], ["Desimaalit", d.wgs84], ["TM35FIN", d.tm35fin]]) {
          const b = document.createElement("b");
          b.textContent = nimi + ": ";
          esikatselu.append(b, arvo + "   ");
        }
      });
  }
  kentta.addEventListener("input", () => { clearTimeout(ajastin); ajastin = setTimeout(paivita, 300); });
  paivita();
  if (nappi && navigator.geolocation) {
    nappi.addEventListener("click", () => {
      navigator.geolocation.getCurrentPosition(
        (p) => { kentta.value = p.coords.latitude.toFixed(6) + ", " + p.coords.longitude.toFixed(6); paivita(); },
        (e) => { esikatselu.textContent = "Sijaintia ei saatu: " + e.message; },
        { enableHighAccuracy: true, timeout: 15000 }
      );
    });
  } else if (nappi) { nappi.hidden = true; }
})();
