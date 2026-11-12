/*
 * Nel form: clic sulla mappa -> compila latitudine e longitudine,
 * poi chiede al NOSTRO server il nome del comune (che a sua volta interroga Nominatim).
 */
(function () {
  "use strict";
  var F = window.FaunaMappa;
  var el = document.getElementById("mappa");
  var mappa = F.creaMappa("mappa", { scrollWheelZoom: true });
  if (!mappa) { return; }

  var campoLat = document.getElementById("id_latitudine");
  var campoLon = document.getElementById("id_longitudine");
  var campoComune = document.getElementById("id_comune_ritrovamento");
  var stato = document.getElementById("stato-comune");
  var urlComune = el.dataset.urlComune;
  var segnaposto = null;
  var ultimaRichiesta = 0;
  // Il comune si compila in automatico solo se è vuoto o se l'avevamo compilato noi:
  // un comune scritto a mano dall'operatore non viene mai sovrascritto.
  var comuneAutomatico = campoComune && campoComune.value === "";

  function scriviStato(testo) { if (stato) { stato.textContent = testo; } }

  function posiziona(lat, lon, centra) {
    if (segnaposto) { segnaposto.setLatLng([lat, lon]); }
    else { segnaposto = F.pallino([lat, lon], F.COLORI.ritrovamento, 9).addTo(mappa); }
    if (centra) { mappa.setView([lat, lon], 12); }
  }

  function cercaComune(lat, lon) {
    if (!urlComune || !campoComune || !comuneAutomatico) { return; }
    var numero = ++ultimaRichiesta;
    scriviStato("Cerco il comune…");
    var url = urlComune + "?lat=" + encodeURIComponent(lat.toFixed(6)) +
              "&lon=" + encodeURIComponent(lon.toFixed(6));
    fetch(url, { credentials: "same-origin", headers: { "Accept": "application/json" } })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, status: r.status, dati: d }; }); })
      .then(function (risposta) {
        if (numero !== ultimaRichiesta) { return; }      // è arrivato un clic più recente
        if (risposta.ok && typeof risposta.dati.comune === "string") {
          campoComune.value = risposta.dati.comune;      // .value: mai interpretato come HTML
          scriviStato("Comune trovato: " + risposta.dati.comune + " (dati © OpenStreetMap)");
        } else if (risposta.status === 404) {
          scriviStato("In quel punto non risulta un comune: scrivilo a mano.");
        } else {
          scriviStato("Servizio dei comuni non raggiungibile: scrivilo a mano.");
        }
      })
      .catch(function () { scriviStato("Servizio non raggiungibile: scrivi il comune a mano."); });
  }

  // Se il form ha già delle coordinate (modifica o errore di validazione), mostrale.
  var lat0 = parseFloat(campoLat.value), lon0 = parseFloat(campoLon.value);
  if (!isNaN(lat0) && !isNaN(lon0)) { posiziona(lat0, lon0, true); }

  mappa.on("click", function (e) {
    campoLat.value = e.latlng.lat.toFixed(6);
    campoLon.value = e.latlng.lng.toFixed(6);
    posiziona(e.latlng.lat, e.latlng.lng, false);
    cercaComune(e.latlng.lat, e.latlng.lng);
  });

  // Se l'operatore scrive le coordinate a mano, aggiorna il punto.
  [campoLat, campoLon].forEach(function (campo) {
    campo.addEventListener("change", function () {
      var lat = parseFloat(campoLat.value), lon = parseFloat(campoLon.value);
      if (!isNaN(lat) && !isNaN(lon)) { posiziona(lat, lon, true); cercaComune(lat, lon); }
    });
  });

  // Se l'operatore scrive il comune a mano, smettiamo di compilarlo in automatico.
  if (campoComune) {
    campoComune.addEventListener("input", function () { comuneAutomatico = campoComune.value === ""; });
  }
})();
