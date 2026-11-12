"""
Form della gestione interna.

Tutti i dati in ingresso passano da un form: Django controlla tipo, lunghezza,
scelte ammesse e poi chiama clean() del modello (regole di dominio).
Anche i filtri della lista (parametri GET) passano da un form: niente
parametri "grezzi" usati direttamente nelle query.
"""
from django import forms

from core.models import (LAT_MAX, LAT_MIN, LON_MAX, LON_MIN, CentroRiabilitazione, Ricovero,
                         Specie, Trattamento)


class DataInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class RicoveroForm(forms.ModelForm):
    required_css_class = "obbligatorio"

    class Meta:
        model = Ricovero
        fields = [
            "specie", "classe_eta", "sesso",
            "data_ritrovamento", "comune_ritrovamento", "latitudine", "longitudine",
            "causa", "tipo_ferita", "note_cliniche",
            "centro", "data_ingresso", "esito", "data_uscita",
        ]
        widgets = {
            "data_ritrovamento": DataInput(),
            "data_ingresso": DataInput(),
            "data_uscita": DataInput(),
            "latitudine": forms.NumberInput(attrs={"step": "0.000001", "id": "id_latitudine"}),
            "longitudine": forms.NumberInput(attrs={"step": "0.000001", "id": "id_longitudine"}),
            "note_cliniche": forms.Textarea(attrs={"rows": 4}),
        }
        help_texts = {
            "latitudine": "Clicca sulla mappa per impostarla, oppure scrivila a mano.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo i centri attivi (ma se il ricovero è già in un centro dismesso, lo teniamo).
        centri = CentroRiabilitazione.objects.filter(attivo=True)
        if self.instance.pk:
            centri = centri | CentroRiabilitazione.objects.filter(pk=self.instance.centro_id)
        self.fields["centro"].queryset = centri.distinct()


class TrattamentoForm(forms.ModelForm):
    required_css_class = "obbligatorio"

    class Meta:
        model = Trattamento
        fields = ["tipo", "data_inizio", "data_fine", "descrizione"]
        widgets = {
            "data_inizio": DataInput(),
            "data_fine": DataInput(),
            "descrizione": forms.Textarea(attrs={"rows": 3}),
        }


class CoordinateForm(forms.Form):
    """Valida le coordinate prima di passarle a Nominatim: solo numeri dentro l'Italia."""
    lat = forms.DecimalField(min_value=LAT_MIN, max_value=LAT_MAX, max_digits=9, decimal_places=6)
    lon = forms.DecimalField(min_value=LON_MIN, max_value=LON_MAX, max_digits=9, decimal_places=6)


class FiltroRicoveriForm(forms.Form):
    STATO = [("", "Tutti"), ("in_cura", "Solo in cura"), ("conclusi", "Solo conclusi")]

    q = forms.CharField(label="Cerca", required=False, max_length=50,
                        widget=forms.TextInput(attrs={"placeholder": "codice o comune"}))
    stato = forms.ChoiceField(choices=STATO, required=False)
    specie = forms.ModelChoiceField(queryset=Specie.objects.all(), required=False, empty_label="Tutte")
    causa = forms.ChoiceField(choices=[("", "Tutte")] + list(Ricovero.Causa.choices), required=False)
    centro = forms.ModelChoiceField(queryset=CentroRiabilitazione.objects.all(), required=False,
                                    empty_label="Tutti")

    def filtra(self, qs):
        if not self.is_valid():
            return qs.none()
        d = self.cleaned_data
        if d["q"]:
            qs = qs.filter(codice__icontains=d["q"]) | qs.filter(comune_ritrovamento__icontains=d["q"])
        if d["stato"] == "in_cura":
            qs = qs.filter(esito=Ricovero.Esito.IN_CURA)
        elif d["stato"] == "conclusi":
            qs = qs.exclude(esito=Ricovero.Esito.IN_CURA)
        if d["specie"]:
            qs = qs.filter(specie=d["specie"])
        if d["causa"]:
            qs = qs.filter(causa=d["causa"])
        if d["centro"]:
            qs = qs.filter(centro=d["centro"])
        return qs
