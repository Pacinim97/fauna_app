(function () {
  "use strict";
  var F = window.FaunaMappa;
  var el = document.getElementById("mappa");
  var mappa = F.creaMappa("mappa");
  if (!mappa) { return; }

  var ritrovamento = [parseFloat(el.dataset.lat), parseFloat(el.dataset.lon)];
  var centro = [parseFloat(el.dataset.centroLat), parseFloat(el.dataset.centroLon)];

  F.pallino(ritrovamento, F.COLORI.ritrovamento, 9)
    .bindPopup(F.popupTesto([["Luogo di ritrovamento", true]])).addTo(mappa);
  F.pallino(centro, F.COLORI.centro, 9)
    .bindPopup(F.popupTesto([[el.dataset.centroNome, true]])).addTo(mappa);
  L.polyline([ritrovamento, centro], { color: "#2d5a3d", weight: 2, dashArray: "6 6" }).addTo(mappa);

  mappa.fitBounds([ritrovamento, centro], { padding: [40, 40], maxZoom: 13 });
})();
