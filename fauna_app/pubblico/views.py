"""
Interfaccia PUBBLICA: sola lettura, nessun login, nessun form che scrive.

Regola d'oro: queste viste costruiscono a mano i dizionari che mandano al
template, scegliendo campo per campo cosa è pubblico. Così un campo aggiunto
in futuro al modello (es. dati di chi ha trovato l'animale) NON finisce online
per sbaglio. Mai passare oggetti Ricovero interi ai template pubblici.
"""
from django import forms
from django.db.models import Count, Q
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_safe

from core import statistiche
from core.models import CentroRiabilitazione, Ricovero

STATO_PUBBLICO = {
    Ricovero.Esito.IN_CURA: "In cura",
    Ricovero.Esito.RILASCIATO: "Rilasciato in natura",
}


class FiltroAnnoForm(forms.Form):
    anno = forms.TypedChoiceField(coerce=int, required=False, empty_value=None)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        anni = Ricovero.objects.dates("data_ingresso", "year", order="DESC")
        self.fields["anno"].choices = [("", "Tutti gli anni")] + [(d.year, d.year) for d in anni]


def _ricoveri_filtrati(request):
    filtro = FiltroAnnoForm(request.GET or None)
    qs = Ricovero.objects.select_related("specie")
    if filtro.is_valid() and filtro.cleaned_data.get("anno"):
        qs = qs.filter(data_ingresso__year=filtro.cleaned_data["anno"])
    return filtro, qs


@require_safe
def home(request):
    filtro, qs = _ricoveri_filtrati(request)
    punti = []
    for r in qs.only("latitudine", "longitudine", "data_ritrovamento", "causa", "esito",
                     "specie__nome_comune", "specie__classe", "specie__sensibile"):
        lat, lon = r.coordinate_pubbliche()
        punti.append({
            "lat": lat,
            "lon": lon,
            "specie": r.specie.nome_comune,
            "classe": r.specie.classe,
            "causa": r.get_causa_display(),
            "mese": r.data_ritrovamento.strftime("%m/%Y"),   # mai il giorno esatto
            "stato": STATO_PUBBLICO.get(r.esito, "Percorso concluso"),
        })
    contesto = {
        "filtro": filtro,
        "punti": punti,
        "n_totale": len(punti),
        "n_in_cura": sum(1 for p in punti if p["stato"] == "In cura"),
        "n_rilasciati": sum(1 for p in punti if p["stato"] == "Rilasciato in natura"),
    }
    return render(request, "pubblico/home.html", contesto)


@require_safe
def centri(request):
    qs = CentroRiabilitazione.objects.filter(attivo=True).annotate(
        n_in_cura=Count("ricoveri", filter=Q(ricoveri__esito=Ricovero.Esito.IN_CURA))
    )
    elenco = [
        {
            "nome": c.nome, "indirizzo": c.indirizzo, "comune": c.comune,
            "telefono": c.telefono, "email": c.email,
            "lat": float(c.latitudine), "lon": float(c.longitudine),
            "in_cura": c.n_in_cura,
        }
        for c in qs
    ]
    return render(request, "pubblico/centri.html", {"centri": elenco})


@require_safe
def statistiche_pubbliche(request):
    filtro, qs = _ricoveri_filtrati(request)
    contesto = {
        "filtro": filtro,
        "n_totale": qs.count(),
        "per_causa": statistiche.per_causa(qs),
        "per_specie": statistiche.per_specie(qs),
        "per_esito": statistiche.per_esito(qs),
        "per_mese": statistiche.per_mese(qs),
        "aggiornato": timezone.localdate(),
    }
    return render(request, "pubblico/statistiche.html", contesto)
