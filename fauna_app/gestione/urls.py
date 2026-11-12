from django.contrib.auth.views import LogoutView
from django.urls import path, register_converter

from . import views


class CodiceRicovero:
    """Accetta nell'URL solo codici nel formato AAAA-NNNN (es. 2026-0042)."""
    regex = r"\d{4}-\d{4,6}"

    def to_python(self, valore):
        return valore

    def to_url(self, valore):
        return valore


register_converter(CodiceRicovero, "codice")

app_name = "gestione"

urlpatterns = [
    path("login/", views.Login.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),  # in Django 5 accetta solo POST
    path("", views.Dashboard.as_view(), name="dashboard"),
    path("ricoveri/", views.ListaRicoveri.as_view(), name="lista"),
    path("ricoveri/nuovo/", views.NuovoRicovero.as_view(), name="nuovo"),
    path("ricoveri/<codice:codice>/", views.DettaglioRicovero.as_view(), name="dettaglio"),
    path("ricoveri/<codice:codice>/modifica/", views.ModificaRicovero.as_view(), name="modifica"),
    path("ricoveri/<codice:codice>/trattamenti/", views.AggiungiTrattamento.as_view(), name="trattamento"),
    path("api/comune/", views.ComuneDaCoordinate.as_view(), name="comune"),
]
