"""
Query aggregate riusate da gestione e pubblico.
Restituiscono solo conteggi: nessun dato del singolo ricovero.
"""
from django.db.models import Count
from django.db.models.functions import TruncMonth

from .models import Ricovero


def _con_etichette(righe, campo, scelte):
    etichette = dict(scelte)
    totale = sum(r["n"] for r in righe) or 1
    massimo = max((r["n"] for r in righe), default=1)
    return [
        {"etichetta": etichette.get(r[campo], r[campo]), "n": r["n"],
         "percentuale": round(100 * r["n"] / totale), "massimo": massimo}
        for r in righe
    ]


def per_causa(qs=None):
    qs = qs if qs is not None else Ricovero.objects.all()
    righe = qs.values("causa").annotate(n=Count("id")).order_by("-n")
    return _con_etichette(righe, "causa", Ricovero.Causa.choices)


def per_esito(qs=None):
    qs = qs if qs is not None else Ricovero.objects.all()
    righe = qs.values("esito").annotate(n=Count("id")).order_by("-n")
    return _con_etichette(righe, "esito", Ricovero.Esito.choices)


def per_specie(qs=None, limite=10):
    qs = qs if qs is not None else Ricovero.objects.all()
    righe = list(qs.values("specie__nome_comune").annotate(n=Count("id")).order_by("-n")[:limite])
    massimo = max((r["n"] for r in righe), default=1)
    return [{"etichetta": r["specie__nome_comune"], "n": r["n"], "massimo": massimo} for r in righe]


def per_mese(qs=None):
    qs = qs if qs is not None else Ricovero.objects.all()
    righe = list(qs.annotate(mese=TruncMonth("data_ingresso")).values("mese")
                 .annotate(n=Count("id")).order_by("mese"))
    massimo = max((r["n"] for r in righe), default=1)
    return [{"etichetta": r["mese"].strftime("%m/%Y"), "n": r["n"], "massimo": massimo} for r in righe]
