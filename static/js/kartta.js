// Yhteysvälikartta. Kaikki kirjastot, karttatiilet ja fontit ladataan omalta palvelimelta.
(function () {
  const el = document.getElementById("kartta");
  const VARIT = { vahvistettu: "#1a7f37", yksipuolinen: "#2f80ed", osittain: "#d97706", epaonnistui: "#c62828" };
  const NIMET = { vahvistettu: "vahvistettu", yksipuolinen: "yksipuolinen", osittain: "osittain", epaonnistui: "epäonnistunut" };
  // Rinnakkaiset viivat samalle välille eri tiloissa, jotta myös epäonnistuneet yritykset näkyvät.
  const SIIRTO = { vahvistettu: 0, yksipuolinen: 4, osittain: -4, epaonnistui: 8 };

  maplibregl.setWorkerUrl(el.dataset.worker);

  function tyyli() {
    const tausta = { id: "tausta", type: "background", paint: { "background-color": "#e4eaef" } };
    if (!el.dataset.tiilet) return { version: 8, sources: {}, layers: [tausta] };
    const protokolla = new pmtiles.Protocol();
    maplibregl.addProtocol("pmtiles", protokolla.tile);
    const pohja = new URL(el.dataset.tiilet, window.location.href).href;
    let tasot = basemaps.layers("protomaps", basemaps.namedFlavor("light"), { lang: "fi" });
    const s = {
      version: 8,
      sources: { protomaps: { type: "vector", url: "pmtiles://" + pohja, attribution: "© OpenStreetMap" } },
      layers: tasot,
    };
    if (el.dataset.fontit) {
      s.glyphs = new URL(el.dataset.fontit, window.location.href).href + "/{fontstack}/{range}.pbf";
      s.sprite = new URL(el.dataset.sprite, window.location.href).href;
    } else {
      s.layers = tasot.filter((t) => t.type !== "symbol");
    }
    return s;
  }

  const kartta = new maplibregl.Map({ container: el, style: tyyli(), center: [25.5, 63.5], zoom: 4.6, attributionControl: { compact: true } });
  kartta.addControl(new maplibregl.NavigationControl(), "top-right");
  kartta.addControl(new maplibregl.ScaleControl({ unit: "metric" }));

  let data = { asemat: [], yhteydet: [] };
  let asemat = {};
  let aikaraja = [0, 0];

  function valitut(id) {
    return new Set([...document.querySelectorAll("#" + id + " input:checked")].map((i) => i.value));
  }

  function valintalista(id, arvot) {
    const div = document.getElementById(id);
    div.textContent = "";
    for (const a of arvot) {
      const l = document.createElement("label");
      const i = document.createElement("input");
      i.type = "checkbox"; i.value = a; i.checked = true;
      l.append(i, " " + (a || "(tuntematon)"));
      div.append(l);
    }
  }

  function aikaHetki() {
    const v = +document.getElementById("aika").value;
    return aikaraja[0] + (aikaraja[1] - aikaraja[0]) * v / 1000;
  }

  function suodatetut() {
    const tilat = valitut("suodatin-tila"), kaistat = valitut("suodatin-kaista"), lajit = valitut("suodatin-laji");
    const loppu = aikaHetki();
    const ikkuna = +document.getElementById("ikkuna").value * 60000;
    const alku = ikkuna ? loppu - ikkuna : -Infinity;
    const tulos = data.yhteydet.filter((y) => {
      const t = Date.parse(y.aika);
      return tilat.has(y.tila) && kaistat.has(y.kaista) && lajit.has(y.laji) && t <= loppu + 1 && t >= alku;
    });
    // Vahvistettu yhteys on kahdesti lokissa (molempien asemien kirjaukset); näytetään kerran.
    const idt = new Set(tulos.map((y) => y.id));
    return tulos.filter((y) => !(y.pari && idt.has(y.pari) && y.pari < y.id));
  }

  function piirra() {
    const yhteydet = suodatetut();
    const ryhmat = new Map();
    for (const y of yhteydet) {
      const [p, q] = String(y.a) < String(y.b) ? [y.a, y.b] : [y.b, y.a];
      const avain = p + "|" + q + "|" + y.tila;
      if (!ryhmat.has(avain)) ryhmat.set(avain, { p, q, tila: y.tila, lista: [] });
      ryhmat.get(avain).lista.push(y);
    }
    const piirteet = [];
    for (const [avain, r] of ryhmat) {
      const A = asemat[r.p], B = asemat[r.q];
      if (!A || !B || A.lat == null || B.lat == null) continue;
      piirteet.push({
        type: "Feature",
        properties: { avain, tila: r.tila, lkm: r.lista.length, vari: VARIT[r.tila], siirto: SIIRTO[r.tila] },
        geometry: { type: "LineString", coordinates: [[A.lon, A.lat], [B.lon, B.lat]] },
      });
    }
    kartta.getSource("valit").setData({ type: "FeatureCollection", features: piirteet });
    window._ryhmat = ryhmat;
    const lkm = (t) => yhteydet.filter((y) => y.tila === t).length;
    const yv = document.getElementById("yhteenveto");
    yv.textContent = "";
    for (const t of Object.keys(VARIT)) {
      const d = document.createElement("div");
      d.textContent = NIMET[t] + ": " + lkm(t);
      yv.append(d);
    }
    const valeja = new Set([...ryhmat.values()].filter((r) => r.tila !== "epaonnistui").map((r) => r.p + "|" + r.q)).size;
    const dd = document.createElement("div");
    dd.textContent = "Toimineita yhteysvälejä: " + valeja;
    yv.append(dd);
    const hetki = document.getElementById("aika").value === "1000" ? "kaikki" : new Date(aikaHetki()).toISOString().slice(0, 16).replace("T", " ") + "Z";
    document.getElementById("aika-teksti").textContent = hetki;
  }

  function popupSisalto(r) {
    const A = asemat[r.p], B = asemat[r.q];
    const div = document.createElement("div");
    const h = document.createElement("b");
    h.textContent = A.tunnus + " – " + B.tunnus + " (" + NIMET[r.tila] + ", " + r.lista.length + ")";
    div.append(h);
    const t = document.createElement("table");
    for (const y of r.lista.slice(-30)) {
      const tr = t.insertRow();
      for (const v of [y.aika.slice(5, 16).replace("T", " "), y.kutsu_a + "→" + y.kutsu_b, y.kaista, y.laji, y.rst, y.km != null ? y.km + " km" : "", y.kommentti]) {
        tr.insertCell().textContent = v || "";
      }
    }
    div.append(t);
    return div;
  }

  kartta.on("load", () => {
    kartta.addSource("valit", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    const leveys = ["+", 2, ["*", 0.6, ["min", ["get", "lkm"], 10]]];
    kartta.addLayer({
      id: "valit-yhtenainen", type: "line", source: "valit", filter: ["!=", ["get", "tila"], "epaonnistui"],
      layout: { "line-cap": "round" },
      paint: { "line-color": ["get", "vari"], "line-width": leveys, "line-offset": ["get", "siirto"], "line-opacity": 0.85 },
    });
    kartta.addLayer({
      id: "valit-katko", type: "line", source: "valit", filter: ["==", ["get", "tila"], "epaonnistui"],
      paint: { "line-color": ["get", "vari"], "line-width": leveys, "line-offset": ["get", "siirto"], "line-dasharray": [2, 1.5], "line-opacity": 0.85 },
    });
    for (const taso of ["valit-yhtenainen", "valit-katko"]) {
      kartta.on("click", taso, (e) => {
        const r = window._ryhmat.get(e.features[0].properties.avain);
        if (r) new maplibregl.Popup({ maxWidth: "460px" }).setLngLat(e.lngLat).setDOMContent(popupSisalto(r)).addTo(kartta);
      });
      kartta.on("mouseenter", taso, () => (kartta.getCanvas().style.cursor = "pointer"));
      kartta.on("mouseleave", taso, () => (kartta.getCanvas().style.cursor = ""));
    }

    fetch(el.dataset.dataUrl, { credentials: "same-origin" }).then((r) => r.json()).then((d) => {
      data = d;
      asemat = Object.fromEntries(d.asemat.map((a) => [a.id, a]));
      const rajat = new maplibregl.LngLatBounds();
      for (const a of d.asemat) {
        if (a.lat == null) continue;
        const m = document.createElement("div");
        m.className = "asemamerkki" + (a.ulkoinen ? " ulkoinen" : "");
        m.textContent = a.tunnus;
        const sis = document.createElement("div");
        const b = document.createElement("b"); b.textContent = a.tunnus + " (" + a.kutsu + ")";
        sis.append(b, document.createElement("br"), a.dms || "", document.createElement("br"), (a.mgrs || "") + " · " + (a.lokaattori || ""));
        if (a.url) { const l = document.createElement("a"); l.href = a.url; l.textContent = "Asemakortti"; sis.append(document.createElement("br"), l); }
        new maplibregl.Marker({ element: m }).setLngLat([a.lon, a.lat]).setPopup(new maplibregl.Popup({ offset: 14 }).setDOMContent(sis)).addTo(kartta);
        rajat.extend([a.lon, a.lat]);
      }
      if (!rajat.isEmpty()) kartta.fitBounds(rajat, { padding: 60, maxZoom: 11, duration: 0 });
      const ajat = d.yhteydet.map((y) => Date.parse(y.aika));
      aikaraja = ajat.length ? [Math.min(...ajat), Math.max(...ajat)] : [0, 0];
      valintalista("suodatin-kaista", [...new Set(d.yhteydet.map((y) => y.kaista))].sort());
      valintalista("suodatin-laji", [...new Set(d.yhteydet.map((y) => y.laji))].sort());
      document.querySelector(".karttapaneeli").addEventListener("input", piirra);
      piirra();
    });
  });
})();
