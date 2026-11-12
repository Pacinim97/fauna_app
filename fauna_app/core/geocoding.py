"""
Reverse geocoding con Nominatim (OpenStreetMap): da coordinate -> nome del comune.

Perché passa dal server e non dal browser:
- le regole d'uso di Nominatim chiedono di identificare l'applicazione (User-Agent)
  e di non superare 1 richiesta al secondo: lato server possiamo garantirlo;
- la Content-Security-Policy del sito resta chiusa (il browser parla solo col nostro server);
- il server di Nominatim non vede l'IP né il browser degli operatori.

Sicurezza:
- l'URL è FISSO (nelle impostazioni): l'utente passa solo due numeri già validati,
  quindi non può farci chiamare indirizzi a sua scelta (niente SSRF);
- la risposta è un dato esterno NON fidato: ne prendiamo un solo campo testuale,
  lo tronchiamo e lo restituiamo come JSON (il browser lo mette in un campo di testo).
"""
import json
import logging
import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.cache import cache

log = logging.getLogger("core.geocoding")


class ServizioNonDisponibile(Exception):
    """Nominatim non risponde, è disattivato o abbiamo raggiunto il limite di frequenza."""


CHIAVI_COMUNE = ("city", "town", "village", "municipality")
DURATA_CACHE = 60 * 60 * 24 * 30     # 30 giorni: i confini comunali cambiano di rado
MAX_LUNGHEZZA = 80                   # come il campo comune_ritrovamento


def _rispetta_limite(tentativi=3):
    """Massimo 1 richiesta al secondo verso Nominatim, condiviso tra i processi."""
    for _ in range(tentativi):
        if cache.add("nominatim:turno", 1, timeout=1):
            return True
        time.sleep(1)
    return False


def comune_da_coordinate(lat, lon):
    """
    Restituisce il nome del comune, oppure None se in quel punto non c'è un comune
    (es. in mare). Solleva ServizioNonDisponibile se non è stato possibile chiederlo.
    """
    if not settings.NOMINATIM_ATTIVO:
        raise ServizioNonDisponibile("Nominatim disattivato")

    # Coordinate arrotondate a ~100 m: punti vicini condividono la stessa risposta in cache.
    chiave = f"nominatim:{round(float(lat), 3)}:{round(float(lon), 3)}"
    in_cache = cache.get(chiave)
    if in_cache is not None:
        return in_cache or None

    if not _rispetta_limite():
        log.warning("Nominatim: limite di frequenza raggiunto, richiesta saltata")
        raise ServizioNonDisponibile("limite di frequenza")

    parametri = urlencode({
        "lat": f"{float(lat):.6f}", "lon": f"{float(lon):.6f}",
        "format": "jsonv2", "zoom": 10, "addressdetails": 1, "accept-language": "it",
    })
    richiesta = Request(
        f"{settings.NOMINATIM_URL}?{parametri}",
        headers={"User-Agent": settings.NOMINATIM_USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urlopen(richiesta, timeout=5) as risposta:   # noqa: S310 (URL fisso, https)
            dati = json.loads(risposta.read(64 * 1024))   # al massimo 64 KB
    except (URLError, TimeoutError, ValueError) as errore:
        log.warning("Nominatim non raggiungibile: %s", errore)
        raise ServizioNonDisponibile(str(errore)) from errore

    indirizzo = dati.get("address", {}) if isinstance(dati, dict) else {}
    comune = next((indirizzo[k] for k in CHIAVI_COMUNE if isinstance(indirizzo.get(k), str)), "")
    comune = comune.strip()[:MAX_LUNGHEZZA]
    cache.set(chiave, comune, DURATA_CACHE)   # salva anche "" per non richiedere di nuovo
    return comune or None
