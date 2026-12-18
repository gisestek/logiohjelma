// Viestiperusteiden suunnittelu: aika–taajuus-kaavio, ikkunoiden piirtäminen ja muokkaus.
(function () {
  "use strict";
  const data = JSON.parse(document.getElementById("suunnitelma-data").textContent);
  const osoitteet = document.getElementById("osoitteet").dataset;
  const csrf = document.querySelector("[name=csrfmiddlewaretoken]").value;
  const svg = document.getElementById("kaavio");
  const NS = "http://www.w3.org/2000/svg";

  const ALKU = Date.parse(data.alku);
  const LOPPU = Date.parse(data.loppu);
  const TUNTI = 3600e3;
  const VARTTI = 900e3;
  const FMIN = 1.5, FMAX = 30;
  const VASEN = 58, OIKEA = 70, YLA = 46, ALA = 34, VHF = 34;
  const KORKEUS = 470;
  const KAISTAT = [[1.81, 2.0, "160m"], [3.5, 3.8, "80m"], [5.3515, 5.3665, "60m"], [7.0, 7.2, "40m"],
    [10.1, 10.15, "30m"], [14.0, 14.35, "20m"], [18.068, 18.168, "17m"], [21.0, 21.45, "15m"], [24.89, 24.99, "12m"], [28.0, 29.7, "10m"]];
  const TICKS = [1.5, 2, 3, 4, 5, 7, 10, 14, 20, 30];
  const VIIVAT = ["6 3", "2 3", "10 4", "1 2", "12 3 2 3"];

  let ikkunat = data.ikkunat;
  let valittu = null; // ikkunan id tai "uusi"
  let leveys = 1000;

  const tunnit = (LOPPU - ALKU) / TUNTI;
  const x = (t) => VASEN + ((t - ALKU) / (LOPPU - ALKU)) * (leveys - VASEN - OIKEA);
  const t = (px) => ALKU + ((px - VASEN) / (leveys - VASEN - OIKEA)) * (LOPPU - ALKU);
  const ala = KORKEUS - ALA;
  const yla = YLA + VHF;
  const y = (f) => (f > FMAX ? YLA + VHF / 2 : ala - (Math.log(f / FMIN) / Math.log(FMAX / FMIN)) * (ala - yla));
  const f = (py) => (py < yla - 4 ? 145.5 : FMIN * Math.exp(((ala - py) / (ala - yla)) * Math.log(FMAX / FMIN)));
  const pyorista = (ms) => Math.round(ms / VARTTI) * VARTTI;
  const rajaa = (ms) => Math.min(LOPPU, Math.max(ALKU, ms));
  const fof2 = (ms) => data.fof2[new Date(ms).getUTCHours()];
  const fot = (f0, d) => 0.85 * f0 * Math.sqrt(1 + (d / 600) ** 2);
  const vari = (laji) => {
    let h = 0;
    for (const c of laji || "") h = (h * 31 + c.charCodeAt(0)) % 360;
    return `hsl(${h} 55% 45%)`;
  };

  function el(nimi, attrs, vanhempi) {
    const e = document.createElementNS(NS, nimi);
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    if (vanhempi) vanhempi.appendChild(e);
    return e;
  }
  function teksti(sisalto, attrs, vanhempi) {
    const e = el("text", attrs, vanhempi);
    e.textContent = sisalto;
    return e;
  }

  function piirra() {
    const ala_ = svg.parentElement.clientWidth || 1000;
    leveys = Math.max(ala_, VASEN + OIKEA + tunnit * 26);
    svg.setAttribute("width", leveys);
    svg.setAttribute("height", KORKEUS);
    svg.setAttribute("viewBox", `0 0 ${leveys} ${KORKEUS}`);
    svg.replaceChildren();
    const pohja = el("g", {}, svg);
    el("rect", { x: VASEN, y: YLA, width: leveys - VASEN - OIKEA, height: ala - YLA, class: "k-tausta" }, pohja);
    el("rect", { x: VASEN, y: YLA, width: leveys - VASEN - OIKEA, height: VHF - 4, class: "k-vhf" }, pohja);
    teksti("VHF/UHF", { x: VASEN - 6, y: YLA + VHF / 2 + 4, class: "k-akseli", "text-anchor": "end" }, pohja);
    // Amatöörikaistat
    for (const [a, b, nimi] of KAISTAT) {
      el("rect", { x: VASEN, y: y(b), width: leveys - VASEN - OIKEA, height: Math.max(1.5, y(a) - y(b)), class: "k-kaista" }, pohja);
      teksti(nimi, { x: leveys - OIKEA + 4, y: (y(a) + y(b)) / 2 + 4, class: "k-kaistanimi" }, pohja);
    }
    for (const tf of TICKS) {
      el("line", { x1: VASEN, x2: leveys - OIKEA, y1: y(tf), y2: y(tf), class: "k-ruudukko" }, pohja);
      teksti(String(tf), { x: VASEN - 6, y: y(tf) + 4, class: "k-akseli", "text-anchor": "end" }, pohja);
    }
    teksti("MHz", { x: VASEN - 6, y: YLA - 8, class: "k-akseli", "text-anchor": "end" }, pohja);
    // Aika-akseli
    const askel = tunnit > 96 ? 12 : tunnit > 48 ? 6 : tunnit > 24 ? 3 : 1;
    for (let ms = Math.ceil(ALKU / TUNTI) * TUNTI; ms <= LOPPU; ms += TUNTI) {
      const d = new Date(ms);
      const h = d.getUTCHours();
      const keski = h === 0;
      el("line", { x1: x(ms), x2: x(ms), y1: YLA, y2: ala, class: keski ? "k-paivaraja" : "k-ruudukko" }, pohja);
      if (h % askel === 0) {
        teksti(`${String(h).padStart(2, "0")}Z`, { x: x(ms), y: ala + 14, class: "k-akseli", "text-anchor": "middle" }, pohja);
        if (keski || ms === Math.ceil(ALKU / TUNTI) * TUNTI) {
          teksti(`${d.getUTCDate()}.${d.getUTCMonth() + 1}.`, { x: x(ms), y: ala + 28, class: "k-akseli k-paiva", "text-anchor": "middle" }, pohja);
        }
      }
    }
    // Etenemisarvio: NVIS-alue foF2:n alla ja FOT-käyrät
    const pisteet = [];
    const fotPisteet = data.etaisyydet.map(() => []);
    for (let ms = Math.floor(ALKU / TUNTI) * TUNTI; ms <= LOPPU + TUNTI; ms += TUNTI / 2) {
      const msr = rajaa(ms);
      const arvo = fof2(msr);
      pisteet.push(`${x(msr)},${y(Math.min(FMAX, Math.max(FMIN, arvo)))}`);
      data.etaisyydet.forEach((d, i) => fotPisteet[i].push(`${x(msr)},${y(Math.min(FMAX, Math.max(FMIN, fot(arvo, d))))}`));
    }
    el("polygon", { points: `${x(ALKU)},${ala} ${pisteet.join(" ")} ${x(LOPPU)},${ala}`, class: "k-nvis" }, pohja);
    el("polyline", { points: pisteet.join(" "), class: "k-fof2" }, pohja);
    data.etaisyydet.forEach((d, i) => {
      el("polyline", { points: fotPisteet[i].join(" "), class: "k-fot", "stroke-dasharray": VIIVAT[i % VIIVAT.length] }, pohja);
    });
    // Nykyhetki
    const nyt = Date.now();
    if (nyt > ALKU && nyt < LOPPU) el("line", { x1: x(nyt), x2: x(nyt), y1: YLA, y2: ala, class: "k-nyt" }, pohja);
    // Ikkunat
    const kerros = el("g", { id: "ikkunat" }, svg);
    for (const i of ikkunat) piirraIkkuna(i, kerros);
    if (valittu === "uusi" && uusi) piirraIkkuna(uusi, kerros, true);
    selite();
  }

  function piirraIkkuna(i, kerros, luonnos) {
    const x1 = x(Date.parse(i.alku)), x2 = x(Date.parse(i.loppu));
    const yy = y(i.taajuus);
    const g = el("g", { class: "k-ikkuna" + (i.varoitukset && i.varoitukset.length ? " varoitus" : "") + (valittu === i.id || luonnos ? " valittu" : ""), "data-id": i.id || "uusi" }, kerros);
    const r = el("rect", { x: x1, y: yy - 7, width: Math.max(3, x2 - x1), height: 14, rx: 3, fill: vari(i.laji) }, g);
    const otsikko = el("title", {}, r);
    otsikko.textContent = `${i.kanava || ""} ${i.taajuus} MHz ${i.laji}${i.kaytto ? " – " + i.kaytto : ""}\n${i.alku.slice(5, 16).replace("T", " ")}–${i.loppu.slice(11, 16)}Z` +
      (i.varoitukset && i.varoitukset.length ? "\n⚠ " + i.varoitukset.join(" ") : "");
    if (x2 - x1 > 46) teksti(`${i.kanava ? i.kanava + " " : ""}${i.laji}`, { x: x1 + 4, y: yy + 4, class: "k-ikkunateksti" }, g);
  }

  function selite() {
    const s = document.getElementById("selite");
    s.replaceChildren();
    const lisaa = (luokka, tekstiSisalto, tyyli) => {
      const span = document.createElement("span");
      const merkki = document.createElement("i");
      merkki.className = luokka;
      if (tyyli) merkki.style.cssText = tyyli;
      span.append(merkki, " " + tekstiSisalto);
      s.append(span);
    };
    lisaa("s-nvis", "NVIS-alue (alle foF2)");
    data.etaisyydet.forEach((d, i) => lisaa("s-fot", `FOT ${d} km`, `border-top-style:${i === 0 ? "dashed" : i === 1 ? "dotted" : "dashed"}`));
    lisaa("s-kaista", "amatöörikaista");
    lisaa("s-varoitus", "taajuus yli arvioidun FOT:n");
  }

  // --- Vuorovaikutus ---------------------------------------------------------------------
  let veto = null;
  let uusi = null;

  function sijainti(e) {
    const r = svg.getBoundingClientRect();
    return { px: e.clientX - r.left, py: e.clientY - r.top };
  }
  function lahinTaajuus(py) {
    let paras = null;
    for (const i of ikkunat) {
      const d = Math.abs(y(i.taajuus) - py);
      if (d < 8 && (!paras || d < paras.d)) paras = { d, f: i.taajuus, laji: i.laji, kanava: i.kanava };
    }
    return paras;
  }
  const pyoristaF = (fr) => (fr > FMAX ? fr : Math.round(fr * 1000) / 1000);

  svg.addEventListener("pointerdown", (e) => {
    const { px, py } = sijainti(e);
    if (px < VASEN || px > leveys - OIKEA || py < YLA || py > ala) return;
    const kohde = e.target.closest(".k-ikkuna");
    svg.setPointerCapture(e.pointerId);
    if (kohde && kohde.dataset.id !== "uusi") {
      const i = ikkunat.find((k) => String(k.id) === kohde.dataset.id);
      veto = { tyyppi: "siirto", i, px, py, alku: Date.parse(i.alku), loppu: Date.parse(i.loppu), f: i.taajuus, liikkui: false };
    } else {
      veto = { tyyppi: "uusi", px, py };
    }
  });
  svg.addEventListener("pointermove", (e) => {
    if (!veto) return;
    const { px, py } = sijainti(e);
    if (veto.tyyppi === "uusi") {
      if (Math.abs(px - veto.px) < 6) return;
      const a = rajaa(pyorista(t(Math.min(px, veto.px))));
      let l = rajaa(pyorista(t(Math.max(px, veto.px))));
      if (l <= a) l = Math.min(LOPPU, a + VARTTI);
      const lahin = lahinTaajuus(veto.py);
      const fr = lahin ? lahin.f : pyoristaF(f(veto.py));
      uusi = { id: null, alku: new Date(a).toISOString(), loppu: new Date(l).toISOString(), taajuus: fr,
        laji: lahin ? lahin.laji : (fr > FMAX ? "FM" : "SSB"), kanava: lahin ? lahin.kanava : "", alilaji: fr > FMAX ? "" : (fr < 10 ? "LSB" : "USB"),
        kaytto: "", johtoasema: null, asemat: [], etaisyys: null, huom: "", varoitukset: [] };
      if (fr >= 5 && fr < 6) uusi.alilaji = "USB"; // 60 m: USB
      valittu = "uusi";
      piirra();
    } else {
      const dx = t(px) - t(veto.px);
      if (Math.abs(px - veto.px) < 4 && Math.abs(py - veto.py) < 4) return;
      veto.liikkui = true;
      const kesto = veto.loppu - veto.alku;
      const a = Math.min(LOPPU - kesto, Math.max(ALKU, pyorista(veto.alku + dx)));
      veto.i.alku = new Date(a).toISOString();
      veto.i.loppu = new Date(a + kesto).toISOString();
      if (Math.abs(py - veto.py) > 10) {
        const lahin = lahinTaajuus(py);
        veto.i.taajuus = lahin && lahin.f !== veto.f ? lahin.f : pyoristaF(f(py));
      } else {
        veto.i.taajuus = veto.f;
      }
      piirra();
    }
  });
  svg.addEventListener("pointerup", async () => {
    if (!veto) return;
    const v = veto;
    veto = null;
    if (v.tyyppi === "uusi") {
      if (uusi) avaa(uusi);
    } else if (v.liikkui) {
      await tallenna(v.i, true);
    } else {
      valittu = v.i.id;
      avaa(v.i);
      piirra();
    }
  });

  // --- Paneeli -----------------------------------------------------------------------------
  const paneeli = document.getElementById("paneeli");
  const kentta = (id) => document.getElementById(id);
  const lajiValinta = kentta("i-laji");
  for (const l of data.lajit) {
    const o = document.createElement("option");
    o.value = o.textContent = l;
    lajiValinta.append(o);
  }
  const dtArvo = (iso) => iso.slice(0, 16);
  const dtIso = (arvo) => (arvo ? new Date(arvo + ":00Z").toISOString() : "");

  function avaa(i) {
    paneeli.hidden = false;
    kentta("paneeli-otsikko").textContent = i.id ? "Muokkaa ikkunaa" : "Uusi ikkuna";
    kentta("i-alku").value = dtArvo(i.alku);
    kentta("i-loppu").value = dtArvo(i.loppu);
    kentta("i-taajuus").value = i.taajuus;
    kentta("i-kanava").value = i.kanava || "";
    if (![...lajiValinta.options].some((o) => o.value === i.laji)) {
      const o = document.createElement("option");
      o.value = o.textContent = i.laji;
      lajiValinta.append(o);
    }
    lajiValinta.value = i.laji;
    kentta("i-alilaji").value = i.alilaji || "";
    kentta("i-kaytto").value = i.kaytto || "";
    kentta("i-johto").value = i.johtoasema || "";
    document.querySelectorAll("[name=i-asemat]").forEach((c) => (c.checked = (i.asemat || []).includes(Number(c.value))));
    kentta("i-etaisyys").value = i.etaisyys ?? "";
    kentta("i-huom").value = i.huom || "";
    kentta("i-valit").textContent = i.vali ? `Välit johtoasemalta ${i.vali[0]}–${i.vali[1]} km. Varoitus lasketaan lyhimmälle yli 40 km välille.` : "";
    const lista = kentta("i-varoitukset");
    lista.replaceChildren();
    for (const v of i.varoitukset || []) {
      const li = document.createElement("li");
      li.textContent = v;
      lista.append(li);
    }
    kentta("i-virhe").hidden = true;
    kentta("i-poista").hidden = !i.id;
    paneeli.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
  function lue() {
    return {
      alku: dtIso(kentta("i-alku").value), loppu: dtIso(kentta("i-loppu").value),
      taajuus: kentta("i-taajuus").value, kanava: kentta("i-kanava").value.trim(), laji: lajiValinta.value,
      alilaji: kentta("i-alilaji").value.trim(), kaytto: kentta("i-kaytto").value.trim(),
      johtoasema: kentta("i-johto").value || null,
      asemat: [...document.querySelectorAll("[name=i-asemat]:checked")].map((c) => Number(c.value)),
      etaisyys: kentta("i-etaisyys").value === "" ? null : Number(kentta("i-etaisyys").value),
      huom: kentta("i-huom").value.trim(),
    };
  }
  function sulje() {
    paneeli.hidden = true;
    valittu = null;
    uusi = null;
    piirra();
  }

  async function laheta(url, runko) {
    const vastaus = await fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": csrf },
      body: JSON.stringify(runko),
    });
    const json = await vastaus.json().catch(() => ({ virhe: `Palvelin vastasi ${vastaus.status}` }));
    if (!vastaus.ok) throw new Error(json.virhe || `Virhe ${vastaus.status}`);
    return json;
  }
  const ikkunaUrl = (id) => osoitteet.ikkuna.replace(/0\/$/, `${id}/`);

  async function tallenna(i, hiljaa) {
    const runko = hiljaa ? i : { ...i, ...lue() };
    try {
      const json = await laheta(i.id ? ikkunaUrl(i.id) : osoitteet.uusi, runko);
      const indeksi = ikkunat.findIndex((k) => k.id === json.ikkuna.id);
      if (indeksi >= 0) ikkunat[indeksi] = json.ikkuna; else ikkunat.push(json.ikkuna);
      uusi = null;
      valittu = json.ikkuna.id;
      if (!hiljaa || !paneeli.hidden) avaa(json.ikkuna);
      piirra();
      paivitaTaulu();
    } catch (virhe) {
      if (hiljaa) {
        alert(virhe.message);
        location.reload();
        return;
      }
      kentta("i-virhe").textContent = virhe.message;
      kentta("i-virhe").hidden = false;
    }
  }

  paneeli.addEventListener("submit", (e) => {
    e.preventDefault();
    const i = valittu === "uusi" ? uusi || {} : ikkunat.find((k) => k.id === valittu) || {};
    tallenna(i, false);
  });
  kentta("i-peru").addEventListener("click", sulje);
  kentta("i-poista").addEventListener("click", async () => {
    if (!valittu || valittu === "uusi" || !confirm("Poistetaanko ikkuna?")) return;
    try {
      await laheta(ikkunaUrl(valittu), { poista: true });
      ikkunat = ikkunat.filter((k) => k.id !== valittu);
      sulje();
      paivitaTaulu();
    } catch (virhe) {
      kentta("i-virhe").textContent = virhe.message;
      kentta("i-virhe").hidden = false;
    }
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !paneeli.hidden) sulje();
  });

  async function paivitaTaulu() {
    const kohde = document.getElementById("taulu");
    const vastaus = await fetch(kohde.dataset.url, { credentials: "same-origin" });
    if (vastaus.ok) kohde.innerHTML = await vastaus.text();
  }
  document.getElementById("taulu").addEventListener("click", (e) => {
    const rivi = e.target.closest("tr[data-ikkuna]");
    if (!rivi) return;
    const i = ikkunat.find((k) => String(k.id) === rivi.dataset.ikkuna);
    if (i) {
      valittu = i.id;
      avaa(i);
      piirra();
      const kaavio = svg.parentElement;
      kaavio.scrollLeft = Math.max(0, x(Date.parse(i.alku)) - kaavio.clientWidth / 3);
    }
  });

  window.addEventListener("resize", piirra);
  piirra();
})();
