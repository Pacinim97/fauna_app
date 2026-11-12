"""
Test automatici. Si lanciano con:   python manage.py test

Coprono soprattutto la SICUREZZA: chi può vedere cosa, cosa esce verso il
pubblico, e che le regole di validazione reggano.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.models import CentroRiabilitazione, Ricovero, Specie

OGGI = timezone.localdate()


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.specie = Specie.objects.create(nome_comune="Riccio", nome_scientifico="Erinaceus europaeus",
                                           classe="mammifero")
        cls.sensibile = Specie.objects.create(nome_comune="Lupo", nome_scientifico="Canis lupus",
                                              classe="mammifero", sensibile=True)
        cls.centro = CentroRiabilitazione.objects.create(
            nome="Centro Test", indirizzo="Via Test 1", comune="Livorno",
            latitudine=Decimal("43.5"), longitudine=Decimal("10.4"))
        cls.ricovero = cls.crea_ricovero(cls.specie, note="<script>alert('xss')</script> NOTA SEGRETA")
        cls.ricovero_lupo = cls.crea_ricovero(cls.sensibile)

        cls.operatore = User.objects.create_user("operatore", password="PasswordLunga-2026!")
        cls.operatore.groups.add(Group.objects.get(name="Operatori"))
        cls.senza_permessi = User.objects.create_user("curioso", password="PasswordLunga-2026!")

    @classmethod
    def crea_ricovero(cls, specie, note=""):
        return Ricovero.objects.create(
            specie=specie, classe_eta="adulto", data_ritrovamento=OGGI - timedelta(days=3),
            comune_ritrovamento="Livorno", latitudine=Decimal("43.551234"), longitudine=Decimal("10.312345"),
            causa="auto", tipo_ferita="frattura_arto", note_cliniche=note,
            centro=cls.centro, data_ingresso=OGGI - timedelta(days=3))

    def dati_form(self, **extra):
        dati = {
            "specie": self.specie.pk, "classe_eta": "adulto", "sesso": "?",
            "data_ritrovamento": OGGI.isoformat(), "comune_ritrovamento": "Pisa",
            "latitudine": "43.72", "longitudine": "10.40", "causa": "vetro", "tipo_ferita": "trauma_cranico",
            "note_cliniche": "", "centro": self.centro.pk, "data_ingresso": OGGI.isoformat(),
            "esito": "in_cura", "data_uscita": "",
        }
        dati.update(extra)
        return dati


class AccessoGestioneTest(Base):
    def test_anonimo_viene_mandato_al_login(self):
        for nome in ("gestione:dashboard", "gestione:lista", "gestione:nuovo"):
            r = self.client.get(reverse(nome))
            self.assertEqual(r.status_code, 302, nome)
            self.assertIn(reverse("gestione:login"), r["Location"])

    def test_anonimo_non_puo_creare(self):
        r = self.client.post(reverse("gestione:nuovo"), self.dati_form())
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Ricovero.objects.count(), 2)

    def test_utente_senza_permessi_riceve_403(self):
        self.client.force_login(self.senza_permessi)
        self.assertEqual(self.client.get(reverse("gestione:dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("gestione:nuovo")).status_code, 403)

    def test_operatore_puo_creare(self):
        self.client.force_login(self.operatore)
        r = self.client.post(reverse("gestione:nuovo"), self.dati_form())
        self.assertEqual(r.status_code, 302)
        nuovo = Ricovero.objects.latest("id")
        self.assertEqual(nuovo.creato_da, self.operatore)
        self.assertRegex(nuovo.codice, r"^\d{4}-\d{4}$")

    def test_operatore_non_puo_cancellare(self):
        self.assertFalse(self.operatore.has_perm("core.delete_ricovero"))

    def test_csrf_obbligatorio(self):
        client = self.client_class(enforce_csrf_checks=True)
        client.force_login(self.operatore)
        r = client.post(reverse("gestione:nuovo"), self.dati_form())
        self.assertEqual(r.status_code, 403)

    def test_logout_solo_post(self):
        self.client.force_login(self.operatore)
        self.assertEqual(self.client.get(reverse("gestione:logout")).status_code, 405)

    def test_pagine_riservate_non_in_cache(self):
        self.client.force_login(self.operatore)
        r = self.client.get(reverse("gestione:dashboard"))
        self.assertEqual(r["Cache-Control"], "no-store")


class AreaPubblicaTest(Base):
    def test_pagine_pubbliche_rispondono(self):
        for nome in ("pubblico:home", "pubblico:centri", "pubblico:statistiche"):
            self.assertEqual(self.client.get(reverse(nome)).status_code, 200, nome)

    def test_non_espone_coordinate_esatte_ne_note(self):
        html = self.client.get(reverse("pubblico:home")).content.decode()
        self.assertNotIn("43.551234", html)
        self.assertNotIn("10.312345", html)
        self.assertNotIn("NOTA SEGRETA", html)
        self.assertNotIn(self.ricovero.codice, html)
        self.assertIn("43.55", html)  # specie normale: ~1 km

    def test_specie_sensibile_piu_sfumata(self):
        self.assertEqual(self.ricovero_lupo.coordinate_pubbliche(), (43.6, 10.3))

    def test_pubblico_accetta_solo_lettura(self):
        self.assertEqual(self.client.post(reverse("pubblico:home")).status_code, 405)

    def test_filtro_anno_malevolo_non_rompe(self):
        r = self.client.get(reverse("pubblico:home"), {"anno": "2026' OR 1=1 --"})
        self.assertEqual(r.status_code, 200)

    def test_intestazioni_sicurezza(self):
        r = self.client.get(reverse("pubblico:home"))
        self.assertIn("script-src 'self'", r["Content-Security-Policy"])
        self.assertEqual(r["X-Frame-Options"], "DENY")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")


class XSSTest(Base):
    def test_note_escapate_in_gestione(self):
        self.client.force_login(self.operatore)
        html = self.client.get(reverse("gestione:dettaglio", args=[self.ricovero.codice])).content.decode()
        self.assertNotIn("<script>alert", html)
        self.assertIn("&lt;script&gt;", html)

    def test_nome_specie_malevolo_nel_json_pubblico(self):
        Specie.objects.filter(pk=self.specie.pk).update(nome_comune="</script><img src=x onerror=alert(1)>")
        html = self.client.get(reverse("pubblico:home")).content.decode()
        self.assertNotIn("</script><img", html)


class RegoleDominioTest(Base):
    def test_data_futura_rifiutata(self):
        r = Ricovero(**{**self._campi(), "data_ritrovamento": OGGI + timedelta(days=1)})
        with self.assertRaises(ValidationError):
            r.full_clean()

    def test_uscita_obbligatoria_se_concluso(self):
        r = Ricovero(**{**self._campi(), "esito": "rilasciato"})
        with self.assertRaises(ValidationError):
            r.full_clean()

    def test_coordinate_fuori_italia_rifiutate(self):
        r = Ricovero(**{**self._campi(), "latitudine": Decimal("51.5"), "longitudine": Decimal("-0.12")})
        with self.assertRaises(ValidationError):
            r.full_clean()

    def test_ricovero_valido(self):
        Ricovero(**self._campi()).full_clean(exclude=["codice"])

    def _campi(self):
        return dict(specie=self.specie, classe_eta="adulto", data_ritrovamento=OGGI,
                    comune_ritrovamento="Pisa", latitudine=Decimal("43.7"), longitudine=Decimal("10.4"),
                    causa="vetro", tipo_ferita="trauma_cranico", centro=self.centro, data_ingresso=OGGI)


@override_settings(AXES_FAILURE_LIMIT=3)
class BruteForceTest(Base):
    def test_blocco_dopo_tentativi_falliti(self):
        url = reverse("gestione:login")
        for _ in range(3):
            self.client.post(url, {"username": "operatore", "password": "sbagliata"})
        r = self.client.post(url, {"username": "operatore", "password": "PasswordLunga-2026!"})
        self.assertEqual(r.status_code, 429)


# ---------------------------------------------------------------------------
# API interna "comune da coordinate" (Nominatim) — la rete viene simulata.
# ---------------------------------------------------------------------------
import io
import json
import os
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command

from core import geocoding


def finta_risposta(dati):
    risposta = mock.MagicMock()
    risposta.read.return_value = json.dumps(dati).encode()
    risposta.__enter__.return_value = risposta
    return risposta


class ComuneApiTest(Base):
    def setUp(self):
        cache.clear()
        self.url = reverse("gestione:comune")

    def test_anonimo_non_puo_usare_api(self):
        r = self.client.get(self.url, {"lat": "43.55", "lon": "10.31"})
        self.assertEqual(r.status_code, 302)

    def test_utente_senza_permessi_403(self):
        self.client.force_login(self.senza_permessi)
        self.assertEqual(self.client.get(self.url, {"lat": "43.55", "lon": "10.31"}).status_code, 403)

    def test_coordinate_fuori_italia_rifiutate(self):
        self.client.force_login(self.operatore)
        for dati in ({"lat": "51.5", "lon": "-0.1"}, {"lat": "abc", "lon": "10"}, {}):
            self.assertEqual(self.client.get(self.url, dati).status_code, 400, dati)

    @mock.patch("core.geocoding.urlopen")
    def test_restituisce_il_comune(self, finto_urlopen):
        finto_urlopen.return_value = finta_risposta({"address": {"town": "Collesalvetti", "county": "Livorno"}})
        self.client.force_login(self.operatore)
        r = self.client.get(self.url, {"lat": "43.59", "lon": "10.47"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["comune"], "Collesalvetti")
        # La richiesta parte verso l'URL fisso, con User-Agent identificativo.
        richiesta = finto_urlopen.call_args[0][0]
        self.assertTrue(richiesta.full_url.startswith("https://nominatim.openstreetmap.org/reverse?"))
        self.assertIn("RecuperoFauna", richiesta.get_header("User-agent"))

    @mock.patch("core.geocoding.urlopen")
    def test_usa_la_cache(self, finto_urlopen):
        finto_urlopen.return_value = finta_risposta({"address": {"city": "Pisa"}})
        geocoding.comune_da_coordinate(43.7228, 10.4017)
        geocoding.comune_da_coordinate(43.7229, 10.4018)   # stessa cella di ~100 m
        self.assertEqual(finto_urlopen.call_count, 1)

    @mock.patch("core.geocoding.urlopen")
    def test_risposta_esterna_lunga_viene_troncata(self, finto_urlopen):
        finto_urlopen.return_value = finta_risposta({"address": {"city": "<b>" + "x" * 500}})
        comune = geocoding.comune_da_coordinate(43.0, 11.0)
        self.assertEqual(len(comune), 80)

    @mock.patch("core.geocoding.urlopen", side_effect=geocoding.URLError("rete assente"))
    def test_servizio_irraggiungibile_risponde_503(self, _):
        self.client.force_login(self.operatore)
        r = self.client.get(self.url, {"lat": "43.0", "lon": "11.0"})
        self.assertEqual(r.status_code, 503)

    @mock.patch("core.geocoding.urlopen")
    def test_punto_senza_comune_risponde_404(self, finto_urlopen):
        finto_urlopen.return_value = finta_risposta({"error": "Unable to geocode"})
        self.client.force_login(self.operatore)
        r = self.client.get(self.url, {"lat": "43.0", "lon": "10.0"})
        self.assertEqual(r.status_code, 404)

    @mock.patch("core.geocoding.time.sleep")
    @mock.patch("core.geocoding.urlopen")
    def test_limite_una_richiesta_al_secondo(self, finto_urlopen, _sleep):
        cache.add("nominatim:turno", 1, timeout=60)   # un'altra richiesta è "in corso"
        with self.assertRaises(geocoding.ServizioNonDisponibile):
            geocoding.comune_da_coordinate(43.0, 11.0)
        finto_urlopen.assert_not_called()


class PreparaDemoTest(TestCase):
    AMBIENTE = {
        "DEMO_ADMIN_USER": "admin", "DEMO_ADMIN_PASSWORD": "Admin-Demo-2026!",
        "DEMO_OPERATORE_USER": "operatore", "DEMO_OPERATORE_PASSWORD": "Operatore-Demo-2026!",
    }

    def test_crea_utenti_e_dati_ed_e_idempotente(self):
        with mock.patch.dict(os.environ, self.AMBIENTE):
            call_command("prepara_demo", stdout=io.StringIO())
            n = Ricovero.objects.count()
            call_command("prepara_demo", stdout=io.StringIO())   # secondo avvio del container
        self.assertEqual(Ricovero.objects.count(), n)
        self.assertTrue(User.objects.get(username="admin").is_superuser)
        operatore = User.objects.get(username="operatore")
        self.assertFalse(operatore.is_staff)
        self.assertTrue(operatore.has_perm("core.add_ricovero"))

    def test_rifiuta_password_di_esempio(self):
        ambiente = {**self.AMBIENTE, "DEMO_ADMIN_PASSWORD": "cambiami"}
        with mock.patch.dict(os.environ, ambiente):
            with self.assertRaises(Exception):
                call_command("prepara_demo", stdout=io.StringIO())
