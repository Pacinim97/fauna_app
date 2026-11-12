(function () {
  "use strict";
  var F = window.FaunaMappa;
  var mappa = F.creaMappa("mappa");
  if (!mappa) { return; }

  var limiti = [];
  F.leggiJSON("dati-centri").forEach(function (c) {
    var righe = [[c.nome, true], [c.indirizzo + ", " + c.comune]];
    if (c.telefono) { righe.push(["Tel. " + c.telefono]); }
    F.pallino([c.lat, c.lon], F.COLORI.centro, 10)
      .bindPopup(F.popupTesto(righe))
      .addTo(mappa);
    limiti.push([c.lat, c.lon]);
  });
  if (limiti.length) { mappa.fitBounds(limiti, { padding: [40, 40], maxZoom: 11 }); }
})();
