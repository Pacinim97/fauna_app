/*
 * Funzioni comuni per tutte le mappe.
 * Sicurezza: i testi nei popup vengono creati con textContent, MAI con innerHTML,
 * così un nome o una nota con dentro del codice HTML resta solo testo.
 */
(function () {
  "use strict";

  var CENTRO_TOSCANA = [43.45, 10.95];
  var COLORI = {
    mammifero: "#b5562a",
    uccello: "#2f6f8f",
    rettile: "#6b8e23",
    anfibio: "#6b8e23",
    ritrovamento: "#b5562a",
    centro: "#2d5a3d"
  };

  function creaMappa(idElemento, opzioni) {
    var el = document.getElementById(idElemento);
    if (!el || typeof L === "undefined") { return null; }
    var mappa = L.map(el, Object.assign({ scrollWheelZoom: false }, opzioni || {}))
      .setView(CENTRO_TOSCANA, 8);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    }).addTo(mappa);
    // Lo zoom con la rotella si attiva solo dopo un clic: evita di "intrappolare" lo scroll della pagina.
    mappa.once("focus click", function () { mappa.scrollWheelZoom.enable(); });
    return mappa;
  }

  // Crea un popup a partire da righe di testo: [["Titolo", true], ["riga"], ...]
  function popupTesto(righe) {
    var box = document.createElement("div");
    box.className = "popup";
    righe.forEach(function (riga) {
      var p = document.createElement(riga[1] ? "strong" : "div");
      p.textContent = riga[0];
      box.appendChild(p);
    });
    return box;
  }

  function leggiJSON(id) {
    var el = document.getElementById(id);
    return el ? JSON.parse(el.textContent) : [];
  }

  function pallino(latlng, colore, raggio) {
    return L.circleMarker(latlng, {
      radius: raggio || 7, color: "#ffffff", weight: 1.5,
      fillColor: colore, fillOpacity: 0.85
    });
  }

  window.FaunaMappa = {
    creaMappa: creaMappa, popupTesto: popupTesto, leggiJSON: leggiJSON,
    pallino: pallino, COLORI: COLORI
  };
})();
