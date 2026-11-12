"""
Interfaccia INTERNA: ogni vista richiede login E il permesso specifico.
Non c'è nessuna vista di cancellazione: eliminare un ricovero si fa solo
dal pannello admin, e solo un amministratore può farlo.
"""
import logging

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.auth.views import LoginView
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView

from core import statistiche
from core.geocoding import ServizioNonDisponibile, comune_da_coordinate
from core.models import Ricovero, Trattamento

from .forms import CoordinateForm, FiltroRicoveriForm, RicoveroForm, TrattamentoForm

audit = logging.getLogger("core.audit")


class AccessoGestione(LoginRequiredMixin, PermissionRequiredMixin):
    """Utente non loggato -> pagina di login. Loggato ma senza permesso -> 403."""

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            self.raise_exception = True
        return super().handle_no_permission()


class Login(LoginView):
    template_name = "registration/login.html"
    redirect_authenticated_user = True


class Dashboard(AccessoGestione, TemplateView):
    permission_required = "core.view_ricovero"
    template_name = "gestione/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        in_cura = Ricovero.objects.filter(esito=Ricovero.Esito.IN_CURA)
        ctx.update(
            n_in_cura=in_cura.count(),
            n_totale=Ricovero.objects.count(),
            ultimi=in_cura.select_related("specie", "centro")[:8],
            per_causa=statistiche.per_causa(),
            per_esito=statistiche.per_esito(),
        )
        return ctx


class ListaRicoveri(AccessoGestione, ListView):
    permission_required = "core.view_ricovero"
    template_name = "gestione/ricoveri_lista.html"
    context_object_name = "ricoveri"
    paginate_by = 25

    def get_queryset(self):
        self.filtro = FiltroRicoveriForm(self.request.GET or None)
        qs = Ricovero.objects.select_related("specie", "centro")
        return self.filtro.filtra(qs) if self.request.GET else qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filtro"] = self.filtro
        # Ricostruisce i parametri di filtro per i link di paginazione (senza "page").
        parametri = self.request.GET.copy()
        parametri.pop("page", None)
        ctx["parametri"] = parametri.urlencode()
        return ctx


class DettaglioRicovero(AccessoGestione, DetailView):
    permission_required = "core.view_ricovero"
    model = Ricovero
    slug_field = slug_url_kwarg = "codice"
    template_name = "gestione/ricovero_dettaglio.html"
    context_object_name = "ricovero"

    def get_queryset(self):
        return Ricovero.objects.select_related("specie", "centro", "creato_da", "modificato_da")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["trattamenti"] = self.object.trattamenti.select_related("registrato_da")
        ctx["form_trattamento"] = TrattamentoForm()
        return ctx


class NuovoRicovero(AccessoGestione, CreateView):
    permission_required = "core.add_ricovero"
    model = Ricovero
    form_class = RicoveroForm
    template_name = "gestione/ricovero_form.html"

    def form_valid(self, form):
        form.instance.creato_da = self.request.user
        form.instance.modificato_da = self.request.user
        risposta = super().form_valid(form)
        audit.info("Ricovero %s creato da %s", self.object.codice, self.request.user.username)
        messages.success(self.request, f"Ricovero {self.object.codice} registrato.")
        return risposta

    def get_success_url(self):
        return reverse("gestione:dettaglio", args=[self.object.codice])


class ModificaRicovero(AccessoGestione, UpdateView):
    permission_required = "core.change_ricovero"
    model = Ricovero
    form_class = RicoveroForm
    slug_field = slug_url_kwarg = "codice"
    template_name = "gestione/ricovero_form.html"

    def form_valid(self, form):
        form.instance.modificato_da = self.request.user
        risposta = super().form_valid(form)
        audit.info("Ricovero %s modificato da %s (campi: %s)", self.object.codice,
                   self.request.user.username, ", ".join(form.changed_data) or "nessuno")
        messages.success(self.request, "Modifiche salvate.")
        return risposta

    def get_success_url(self):
        return reverse("gestione:dettaglio", args=[self.object.codice])


class ComuneDaCoordinate(AccessoGestione, View):
    """
    Piccola API interna usata dal form: GET ?lat=..&lon=.. -> {"comune": "..."}.
    Richiede login e permesso, così nessuno da fuori può usare il nostro server
    come "proxy gratuito" verso Nominatim.
    """
    permission_required = "core.add_ricovero"
    http_method_names = ["get"]

    def get(self, request):
        form = CoordinateForm(request.GET)
        if not form.is_valid():
            return JsonResponse({"errore": "Coordinate non valide."}, status=400)
        try:
            comune = comune_da_coordinate(form.cleaned_data["lat"], form.cleaned_data["lon"])
        except ServizioNonDisponibile:
            return JsonResponse({"errore": "Servizio non disponibile."}, status=503)
        if not comune:
            return JsonResponse({"errore": "Comune non trovato."}, status=404)
        return JsonResponse({"comune": comune, "fonte": "© OpenStreetMap contributors"})


class AggiungiTrattamento(AccessoGestione, View):
    """Accetta solo POST (dal form nella pagina di dettaglio)."""
    permission_required = "core.add_trattamento"
    http_method_names = ["post"]

    def post(self, request, codice):
        ricovero = get_object_or_404(Ricovero, codice=codice)
        form = TrattamentoForm(
            request.POST,
            instance=Trattamento(ricovero=ricovero, registrato_da=request.user),
        )
        if form.is_valid():
            form.save()
            audit.info("Trattamento aggiunto a %s da %s", codice, request.user.username)
            messages.success(request, "Trattamento aggiunto.")
        else:
            for errori in form.errors.values():
                for errore in errori:
                    messages.error(request, f"Trattamento non salvato: {errore}")
        return redirect("gestione:dettaglio", codice=ricovero.codice)
