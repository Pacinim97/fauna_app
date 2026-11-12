(function () {
  "use strict";
  var F = window.FaunaMappa;
  var mappa = F.creaMappa("mappa");
  if (!mappa) { return; }

  var punti = F.leggiJSON("dati-punti");
  var limiti = [];

  punti.forEach(function (p) {
    // Piccolo spostamento casuale: punti sfumati sulla stessa cella non si sovrappongono del tutto.
    var lat = p.lat + (Math.random() - 0.5) * 0.004;
    var lon = p.lon + (Math.random() - 0.5) * 0.004;
    F.pallino([lat, lon], F.COLORI[p.classe] || "#666")
      .bindPopup(F.popupTesto([[p.specie, true], [p.causa], [p.mese + " · " + p.stato]]))
      .addTo(mappa);
    limiti.push([lat, lon]);
  });

  if (limiti.length) { mappa.fitBounds(limiti, { padding: [30, 30], maxZoom: 11 }); }
})();
