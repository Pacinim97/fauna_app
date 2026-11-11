/* Nel form: clic sulla mappa -> compila latitudine e longitudine. */
(function () {
  "use strict";
  var F = window.FaunaMappa;
  var mappa = F.creaMappa("mappa", { scrollWheelZoom: true });
  if (!mappa) { return; }

  var campoLat = document.getElementById("id_latitudine");
  var campoLon = document.getElementById("id_longitudine");
  var segnaposto = null;

  function posiziona(lat, lon, centra) {
    if (segnaposto) { segnaposto.setLatLng([lat, lon]); }
    else { segnaposto = F.pallino([lat, lon], F.COLORI.ritrovamento, 9).addTo(mappa); }
    if (centra) { mappa.setView([lat, lon], 12); }
  }

  // Se il form ha già delle coordinate (modifica o errore di validazione), mostrale.
  var lat0 = parseFloat(campoLat.value), lon0 = parseFloat(campoLon.value);
  if (!isNaN(lat0) && !isNaN(lon0)) { posiziona(lat0, lon0, true); }

  mappa.on("click", function (e) {
    campoLat.value = e.latlng.lat.toFixed(6);
    campoLon.value = e.latlng.lng.toFixed(6);
    posiziona(e.latlng.lat, e.latlng.lng, false);
  });

  // Se l'operatore scrive le coordinate a mano, aggiorna il punto.
  [campoLat, campoLon].forEach(function (campo) {
    campo.addEventListener("change", function () {
      var lat = parseFloat(campoLat.value), lon = parseFloat(campoLon.value);
      if (!isNaN(lat) && !isNaN(lon)) { posiziona(lat, lon, true); }
    });
  });
})();
