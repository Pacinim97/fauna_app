"""
Riempie il database con dati di PROVA realistici ambientati in Toscana.

    python manage.py popola_demo                 # 180 ricoveri
    python manage.py popola_demo --numero 400
    python manage.py popola_demo --azzera        # cancella i ricoveri esistenti prima
    python manage.py popola_demo --crea-operatore mario

I centri hanno nomi volutamente fittizi ("Centro Demo …").
Ogni ricovero passa da full_clean(): se le regole del modello cambiano,
anche i dati demo devono rispettarle.
"""
import getpass
import random
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from core.models import CentroRiabilitazione, Ricovero, Specie, Trattamento

C = Ricovero.Causa

# nome comune, nome scientifico, classe, sensibile, peso, {causa: peso}
SPECIE = [
    ("Riccio europeo", "Erinaceus europaeus", "mammifero", False, 14,
     {C.AUTO: 5, C.PREDAZIONE: 2, C.DEBILITAZIONE: 3, C.RECINZIONE: 1}),
    ("Capriolo", "Capreolus capreolus", "mammifero", False, 4, {C.AUTO: 6, C.RECINZIONE: 3, C.CACCIA: 1}),
    ("Volpe rossa", "Vulpes vulpes", "mammifero", False, 4, {C.AUTO: 6, C.CACCIA: 1, C.AVVELENAMENTO: 2}),
    ("Tasso", "Meles meles", "mammifero", False, 3, {C.AUTO: 7, C.RECINZIONE: 1}),
    ("Istrice", "Hystrix cristata", "mammifero", False, 3, {C.AUTO: 5, C.CACCIA: 2}),
    ("Lupo", "Canis lupus", "mammifero", True, 1, {C.AUTO: 4, C.AVVELENAMENTO: 3, C.CACCIA: 3}),
    ("Scoiattolo comune", "Sciurus vulgaris", "mammifero", False, 2, {C.PREDAZIONE: 3, C.CADUTA: 2, C.AUTO: 2}),
    ("Poiana", "Buteo buteo", "uccello", True, 6, {C.CACCIA: 4, C.AUTO: 3, C.CAVI: 2, C.DEBILITAZIONE: 1}),
    ("Gheppio", "Falco tinnunculus", "uccello", True, 5, {C.CADUTA: 4, C.VETRO: 1, C.CAVI: 2, C.CACCIA: 1}),
    ("Falco pellegrino", "Falco peregrinus", "uccello", True, 1, {C.CACCIA: 3, C.CAVI: 1}),
    ("Barbagianni", "Tyto alba", "uccello", True, 3, {C.AUTO: 6, C.RECINZIONE: 1}),
    ("Civetta", "Athene noctua", "uccello", False, 5, {C.AUTO: 4, C.CADUTA: 3}),
    ("Allocco", "Strix aluco", "uccello", False, 4, {C.AUTO: 4, C.CADUTA: 3}),
    ("Gabbiano reale", "Larus michahellis", "uccello", False, 6, {C.CADUTA: 4, C.DEBILITAZIONE: 3, C.ALTRO: 1}),
    ("Airone cenerino", "Ardea cinerea", "uccello", False, 2, {C.CAVI: 2, C.CACCIA: 2, C.RECINZIONE: 1}),
    ("Rondone comune", "Apus apus", "uccello", False, 8, {C.CADUTA: 6, C.DEBILITAZIONE: 3}),
    ("Merlo", "Turdus merula", "uccello", False, 5, {C.PREDAZIONE: 5, C.VETRO: 3, C.CADUTA: 2}),
    ("Colombaccio", "Columba palumbus", "uccello", False, 3, {C.CACCIA: 2, C.VETRO: 2, C.PREDAZIONE: 2}),
    ("Testuggine di Hermann", "Testudo hermanni", "rettile", True, 2, {C.ALTRO: 2, C.PREDAZIONE: 2, C.AUTO: 1}),
    ("Rospo comune", "Bufo bufo", "anfibio", False, 1, {C.AUTO: 5}),
]

T = Ricovero.TipoFerita
FERITE_PER_CAUSA = {
    C.AUTO: [T.FRATTURA_ARTO, T.FRATTURA_ALA, T.TRAUMA_CRANICO],
    C.CACCIA: [T.PALLINI, T.PALLINI, T.FRATTURA_ALA],
    C.RECINZIONE: [T.LACERAZIONE],
    C.VETRO: [T.TRAUMA_CRANICO],
    C.CAVI: [T.USTIONE, T.FRATTURA_ALA],
    C.AVVELENAMENTO: [T.INTOSSICAZIONE],
    C.CADUTA: [T.NESSUNA, T.NESSUNA, T.FRATTURA_ARTO],
    C.PREDAZIONE: [T.LACERAZIONE],
    C.DEBILITAZIONE: [T.NESSUNA],
    C.ALTRO: [T.LACERAZIONE, T.ALTRO],
}

# Comuni toscani (centri spostati verso l'entroterra per non finire in mare).
COMUNI = [
    ("Livorno", 43.540, 10.345), ("Collesalvetti", 43.589, 10.476), ("Rosignano Marittimo", 43.405, 10.490),
    ("Cecina", 43.312, 10.535), ("Piombino", 42.940, 10.550), ("Pisa", 43.722, 10.410),
    ("San Giuliano Terme", 43.764, 10.441), ("Cascina", 43.676, 10.549), ("Pontedera", 43.663, 10.632),
    ("Volterra", 43.401, 10.861), ("Lucca", 43.843, 10.508), ("Pistoia", 43.933, 10.917),
    ("Prato", 43.878, 11.102), ("Firenze", 43.770, 11.256), ("Empoli", 43.719, 10.946),
    ("Poggibonsi", 43.470, 11.148), ("Siena", 43.319, 11.331), ("Arezzo", 43.463, 11.880),
    ("Massa Marittima", 43.050, 10.893), ("Grosseto", 42.764, 11.112),
]

CENTRI = [
    ("Centro Demo · Colline Livornesi", "Via dei Lecci 12", "Collesalvetti", "43.5310", "10.4210", "0586 000001"),
    ("Centro Demo · Valdarno Pisano", "Strada Vicinale del Fosso 3", "Cascina", "43.6950", "10.5260", "050 000002"),
    ("Centro Demo · Chianti", "Località Poggio Alto 7", "Castellina in Chianti", "43.4640", "11.2870", "0577 000003"),
    ("Centro Demo · Maremma", "Podere Le Querce 21", "Grosseto", "42.8100", "11.1500", "0564 000004"),
]

# Più ingressi in primavera-estate (nidiate, cadute dal nido).
PESO_MESE = {1: 3, 2: 3, 3: 5, 4: 8, 5: 12, 6: 14, 7: 12, 8: 9, 9: 7, 10: 6, 11: 4, 12: 3}


class Command(BaseCommand):
    help = "Popola il database con dati di prova (Toscana, centri fittizi)."

    def add_arguments(self, parser):
        parser.add_argument("--numero", type=int, default=180, help="Quanti ricoveri creare (default 180).")
        parser.add_argument("--seed", type=int, default=42, help="Seme casuale, per risultati ripetibili.")
        parser.add_argument("--azzera", action="store_true", help="Cancella prima TUTTI i ricoveri esistenti.")
        parser.add_argument("--crea-operatore", metavar="USERNAME",
                            help="Crea anche un utente operatore (la password viene chiesta a terminale).")

    def handle(self, *args, **opt):
        if not 1 <= opt["numero"] <= 5000:
            raise CommandError("--numero deve essere tra 1 e 5000.")
        rnd = random.Random(opt["seed"])

        with transaction.atomic():
            if opt["azzera"]:
                n = Ricovero.objects.count()
                Ricovero.objects.all().delete()
                self.stdout.write(self.style.WARNING(f"Eliminati {n} ricoveri esistenti."))

            specie = self._specie()
            centri = self._centri()
            ricoveri = self._ricoveri(rnd, specie, centri, opt["numero"])

        self.stdout.write(self.style.SUCCESS(
            f"Fatto: {len(specie)} specie, {len(centri)} centri, {ricoveri} ricoveri creati."))

        if opt["crea_operatore"]:
            self._operatore(opt["crea_operatore"])

    # ------------------------------------------------------------------------
    def _specie(self):
        risultato = []
        for nome, scientifico, classe, sensibile, peso, cause in SPECIE:
            obj, _ = Specie.objects.update_or_create(
                nome_scientifico=scientifico,
                defaults={"nome_comune": nome, "classe": classe, "sensibile": sensibile},
            )
            risultato.append((obj, peso, cause))
        return risultato

    def _centri(self):
        risultato = []
        for nome, indirizzo, comune, lat, lon, tel in CENTRI:
            obj, _ = CentroRiabilitazione.objects.update_or_create(
                nome=nome,
                defaults={"indirizzo": indirizzo, "comune": comune, "latitudine": Decimal(lat),
                          "longitudine": Decimal(lon), "telefono": tel, "attivo": True},
            )
            risultato.append(obj)
        return risultato

    def _data_casuale(self, rnd, inizio, fine):
        mesi = []
        d = date(inizio.year, inizio.month, 1)
        while d <= fine:
            mesi.append(d)
            d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        mese = rnd.choices(mesi, weights=[PESO_MESE[m.month] for m in mesi])[0]
        prossimo = date(mese.year + (mese.month == 12), mese.month % 12 + 1, 1)
        ultimo_giorno = min(prossimo - timedelta(days=1), fine)
        primo_giorno = max(mese, inizio)
        return primo_giorno + timedelta(days=rnd.randint(0, (ultimo_giorno - primo_giorno).days))

    def _centro_vicino(self, rnd, centri, lat, lon):
        # Di solito l'animale va al centro più vicino, a volte a un altro.
        ordinati = sorted(centri, key=lambda c: (float(c.latitudine) - lat) ** 2 + (float(c.longitudine) - lon) ** 2)
        return ordinati[0] if rnd.random() < 0.85 else rnd.choice(ordinati[1:] or ordinati)

    def _ricoveri(self, rnd, specie, centri, numero):
        oggi = timezone.localdate()
        inizio = oggi - timedelta(days=600)
        dati = []
        for _ in range(numero):
            sp, _, cause = rnd.choices(specie, weights=[s[1] for s in specie])[0]
            causa = rnd.choices(list(cause), weights=list(cause.values()))[0]
            comune, lat0, lon0 = rnd.choice(COMUNI)
            lat = round(lat0 + rnd.uniform(-0.015, 0.015), 6)
            lon = round(lon0 + rnd.uniform(-0.015, 0.015), 6)
            data_rit = self._data_casuale(rnd, inizio, oggi)
            dati.append((sp, causa, comune, lat, lon, data_rit))

        dati.sort(key=lambda d: d[5])  # in ordine cronologico: codici progressivi coerenti
        for sp, causa, comune, lat, lon, data_rit in dati:
            data_ing = min(data_rit + timedelta(days=rnd.choice([0, 0, 0, 1])), oggi)
            esito, data_usc = self._esito(rnd, data_ing, oggi)
            eta = (Ricovero.ClasseEta.PULLO if causa == C.CADUTA and rnd.random() < 0.8
                   else rnd.choice([Ricovero.ClasseEta.GIOVANE, Ricovero.ClasseEta.ADULTO,
                                    Ricovero.ClasseEta.ADULTO, Ricovero.ClasseEta.INDETERMINATA]))
            r = Ricovero(
                specie=sp, classe_eta=eta, sesso=rnd.choice(["M", "F", "?", "?"]),
                data_ritrovamento=data_rit, comune_ritrovamento=comune,
                latitudine=Decimal(str(lat)), longitudine=Decimal(str(lon)),
                causa=causa, tipo_ferita=rnd.choice(FERITE_PER_CAUSA[causa]),
                note_cliniche="Dato di prova generato automaticamente.",
                centro=self._centro_vicino(rnd, centri, lat, lon),
                data_ingresso=data_ing, esito=esito, data_uscita=data_usc,
            )
            r.full_clean(exclude=["codice"])
            r.save()
            self._trattamenti(rnd, r, oggi)
        return len(dati)

    def _esito(self, rnd, data_ing, oggi):
        E = Ricovero.Esito
        giorni_passati = (oggi - data_ing).days
        if giorni_passati < 45 and rnd.random() < 0.7:
            return E.IN_CURA, None
        esito = rnd.choices([E.RILASCIATO, E.DECEDUTO, E.EUTANASIA, E.TRASFERITO], weights=[55, 25, 8, 12])[0]
        durata = {E.RILASCIATO: rnd.randint(7, 90), E.DECEDUTO: rnd.randint(0, 6),
                  E.EUTANASIA: rnd.randint(0, 3), E.TRASFERITO: rnd.randint(5, 60)}[esito]
        uscita = data_ing + timedelta(days=durata)
        if uscita > oggi:
            return E.IN_CURA, None
        return esito, uscita

    def _trattamenti(self, rnd, r, oggi):
        TT = Trattamento.Tipo
        fine_max = r.data_uscita or oggi
        Trattamento.objects.create(ricovero=r, tipo=TT.VISITA, data_inizio=r.data_ingresso,
                                   data_fine=r.data_ingresso, descrizione="Visita di ingresso.")
        if r.esito in (Ricovero.Esito.DECEDUTO, Ricovero.Esito.EUTANASIA):
            return
        cura = TT.CHIRURGIA if r.tipo_ferita in ("frattura_ala", "frattura_arto") else (
            TT.SVEZZAMENTO if r.classe_eta == "pullo" else TT.TERAPIA)
        inizio = min(r.data_ingresso + timedelta(days=1), fine_max)
        fine = min(inizio + timedelta(days=rnd.randint(3, 20)), fine_max)
        Trattamento.objects.create(ricovero=r, tipo=cura, data_inizio=inizio,
                                   data_fine=fine if (r.data_uscita or fine < oggi) else None)
        if r.esito == Ricovero.Esito.RILASCIATO and fine < fine_max:
            Trattamento.objects.create(ricovero=r, tipo=TT.RIABILITAZIONE, data_inizio=fine,
                                       data_fine=r.data_uscita,
                                       descrizione="Voliera/recinto di preambientamento.")

    def _operatore(self, username):
        User = get_user_model()
        if User.objects.filter(username=username).exists():
            raise CommandError(f"L'utente '{username}' esiste già.")
        while True:
            pw = getpass.getpass(f"Password per '{username}' (min 12 caratteri): ")
            if pw != getpass.getpass("Ripeti la password: "):
                self.stderr.write("Le password non coincidono.")
                continue
            try:
                validate_password(pw, user=User(username=username))
                break
            except ValidationError as e:
                self.stderr.write(" ".join(e.messages))
        utente = User.objects.create_user(username=username, password=pw)
        utente.groups.add(Group.objects.get(name="Operatori"))
        self.stdout.write(self.style.SUCCESS(f"Operatore '{username}' creato nel gruppo Operatori."))
