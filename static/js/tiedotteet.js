// Tarkistaa minuutin välein, onko uusia tiedotteita. Kysely menee vain omalle palvelimelle.
(function () {
  const linkki = document.getElementById("tiedotelinkki");
  if (!linkki) return;
  const merkki = document.getElementById("tiedotemerkki");
  const ilmoitus = document.getElementById("uusi-tiedote");
  let edellinen = parseInt(merkki.textContent || "0", 10);
  function tarkista() {
    fetch(linkki.dataset.kysely, { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (!d) return;
        merkki.textContent = d.lkm;
        merkki.hidden = d.lkm === 0;
        if (d.lkm > edellinen && ilmoitus) {
          ilmoitus.querySelector("span").textContent = d.kiireellinen ? d.kiireellinen.otsikko : "lukemattomia " + d.lkm;
          document.getElementById("uusi-tiedote-linkki").href = linkki.href;
          ilmoitus.hidden = false;
        }
        edellinen = d.lkm;
      })
      .catch(() => {});
  }
  setInterval(tarkista, 60000);
})();
