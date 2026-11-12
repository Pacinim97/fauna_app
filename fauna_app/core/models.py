"""
Modello dati: specie, centri di riabilitazione, ricoveri e trattamenti.

Le regole di dominio (date coerenti, coordinate in Italia, esiti) stanno QUI,
in clean(): così valgono sia per i form della gestione sia per il pannello admin.
"""
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

# Riquadro geografico dell'Italia (isole comprese): rifiuta coordinate assurde.
LAT_MIN, LAT_MAX = Decimal("35.40"), Decimal("47.10")
LON_MIN, LON_MAX = Decimal("6.60"), Decimal("18.60")


def campo_latitudine(**kwargs):
    return models.DecimalField(
        max_digits=8, decimal_places=6,
        validators=[MinValueValidator(LAT_MIN), MaxValueValidator(LAT_MAX)],
        **kwargs,
    )


def campo_longitudine(**kwargs):
    return models.DecimalField(
        max_digits=9, decimal_places=6,
        validators=[MinValueValidator(LON_MIN), MaxValueValidator(LON_MAX)],
        **kwargs,
    )


class Specie(models.Model):
    class Classe(models.TextChoices):
        MAMMIFERO = "mammifero", "Mammifero"
        UCCELLO = "uccello", "Uccello"
        RETTILE = "rettile", "Rettile"
        ANFIBIO = "anfibio", "Anfibio"

    nome_comune = models.CharField(max_length=80)
    nome_scientifico = models.CharField(max_length=120, unique=True)
    classe = models.CharField(max_length=12, choices=Classe.choices)
    sensibile = models.BooleanField(
        default=False,
        help_text="Specie protetta o a rischio bracconaggio: sulla mappa pubblica "
                  "la posizione viene sfumata molto di più (circa 10 km).",
    )

    class Meta:
        verbose_name = "specie"
        verbose_name_plural = "specie"
        ordering = ["nome_comune"]

    def __str__(self):
        return f"{self.nome_comune} ({self.nome_scientifico})"


class CentroRiabilitazione(models.Model):
    nome = models.CharField(max_length=120, unique=True)
    indirizzo = models.CharField(max_length=200)
    comune = models.CharField(max_length=80)
    latitudine = campo_latitudine()
    longitudine = campo_longitudine()
    telefono = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    attivo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "centro di riabilitazione"
        verbose_name_plural = "centri di riabilitazione"
        ordering = ["nome"]

    def __str__(self):
        return self.nome


class Ricovero(models.Model):
    """Un animale che entra in un centro. È la tabella centrale."""

    class ClasseEta(models.TextChoices):
        PULLO = "pullo", "Pullo / cucciolo"
        GIOVANE = "giovane", "Giovane"
        ADULTO = "adulto", "Adulto"
        INDETERMINATA = "indet", "Non determinabile"

    class Sesso(models.TextChoices):
        MASCHIO = "M", "Maschio"
        FEMMINA = "F", "Femmina"
        INDETERMINATO = "?", "Non determinato"

    class Causa(models.TextChoices):
        CACCIA = "caccia", "Caccia / bracconaggio (arma da fuoco, trappola)"
        AUTO = "auto", "Collisione con veicolo"
        RECINZIONE = "recinzione", "Impigliato o ferito da recinzione"
        VETRO = "vetro", "Impatto contro vetrata"
        CAVI = "cavi", "Elettrocuzione o impatto con cavi"
        AVVELENAMENTO = "avvelenamento", "Avvelenamento"
        CADUTA = "caduta", "Caduta (da nido, albero o sporgenza)"
        PREDAZIONE = "predazione", "Predazione (gatto, cane…)"
        DEBILITAZIONE = "debilitazione", "Debilitazione / malattia"
        ALTRO = "altro", "Altro / sconosciuta"

    class TipoFerita(models.TextChoices):
        FRATTURA_ALA = "frattura_ala", "Frattura ala / arto anteriore"
        FRATTURA_ARTO = "frattura_arto", "Frattura arto posteriore"
        TRAUMA_CRANICO = "trauma_cranico", "Trauma cranico"
        LACERAZIONE = "lacerazione", "Lacerazione / ferita aperta"
        PALLINI = "pallini", "Ferita da pallini / proiettile"
        INTOSSICAZIONE = "intossicazione", "Intossicazione"
        USTIONE = "ustione", "Ustione"
        NESSUNA = "nessuna", "Nessuna ferita evidente"
        ALTRO = "altro", "Altro"

    class Esito(models.TextChoices):
        IN_CURA = "in_cura", "In cura"
        RILASCIATO = "rilasciato", "Rilasciato in natura"
        TRASFERITO = "trasferito", "Trasferito (non rilasciabile o altro centro)"
        DECEDUTO = "deceduto", "Deceduto"
        EUTANASIA = "eutanasia", "Eutanasia"

    codice = models.CharField(max_length=12, unique=True, editable=False)
    specie = models.ForeignKey(Specie, on_delete=models.PROTECT, related_name="ricoveri")
    classe_eta = models.CharField("classe di età", max_length=8, choices=ClasseEta.choices)
    sesso = models.CharField(max_length=1, choices=Sesso.choices, default=Sesso.INDETERMINATO)

    data_ritrovamento = models.DateField()
    comune_ritrovamento = models.CharField("comune di ritrovamento", max_length=80)
    latitudine = campo_latitudine()
    longitudine = campo_longitudine()

    causa = models.CharField("causa del ferimento", max_length=15, choices=Causa.choices)
    tipo_ferita = models.CharField("tipo di ferita", max_length=15, choices=TipoFerita.choices)
    note_cliniche = models.TextField(blank=True, max_length=4000)

    centro = models.ForeignKey(CentroRiabilitazione, on_delete=models.PROTECT, related_name="ricoveri")
    data_ingresso = models.DateField()

    esito = models.CharField(max_length=12, choices=Esito.choices, default=Esito.IN_CURA)
    data_uscita = models.DateField(null=True, blank=True)

    # Tracciabilità: chi ha creato e chi ha modificato per ultimo.
    creato_da = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                  related_name="+", null=True, editable=False)
    modificato_da = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                      related_name="+", null=True, editable=False)
    creato_il = models.DateTimeField(auto_now_add=True)
    modificato_il = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "ricovero"
        verbose_name_plural = "ricoveri"
        ordering = ["-data_ingresso", "-id"]
        indexes = [
            models.Index(fields=["esito"]),
            models.Index(fields=["data_ingresso"]),
            models.Index(fields=["causa"]),
        ]

    def __str__(self):
        return f"{self.codice} – {self.specie.nome_comune}" if self.specie_id else self.codice

    # --- Regole di dominio ---------------------------------------------------
    def clean(self):
        errori = {}
        oggi = timezone.localdate()

        for campo in ("data_ritrovamento", "data_ingresso", "data_uscita"):
            valore = getattr(self, campo)
            if valore and valore > oggi:
                errori[campo] = "La data non può essere nel futuro."

        if self.data_ritrovamento and self.data_ingresso and self.data_ingresso < self.data_ritrovamento:
            errori["data_ingresso"] = "L'ingresso non può precedere il ritrovamento."

        if self.esito == self.Esito.IN_CURA:
            if self.data_uscita:
                errori["data_uscita"] = "Un animale in cura non ha data di uscita."
        else:
            if not self.data_uscita:
                errori["data_uscita"] = "Indica la data di uscita per questo esito."
            elif self.data_ingresso and self.data_uscita < self.data_ingresso:
                errori["data_uscita"] = "L'uscita non può precedere l'ingresso."

        if errori:
            raise ValidationError(errori)

    def save(self, *args, **kwargs):
        if not self.codice:
            self.codice = self._genera_codice()
        super().save(*args, **kwargs)

    def _genera_codice(self):
        """Codice leggibile tipo 2026-0042, progressivo per anno di ingresso."""
        anno = (self.data_ingresso or date.today()).year
        prefisso = f"{anno}-"
        ultimo = (Ricovero.objects.filter(codice__startswith=prefisso)
                  .order_by("-codice").values_list("codice", flat=True).first())
        numero = int(ultimo.split("-")[1]) + 1 if ultimo else 1
        return f"{prefisso}{numero:04d}"

    # --- Valori calcolati ----------------------------------------------------
    @property
    def giorni_degenza(self):
        """Durata del periodo riabilitativo (fino a oggi se ancora in cura)."""
        fine = self.data_uscita or timezone.localdate()
        return (fine - self.data_ingresso).days

    def coordinate_pubbliche(self):
        """
        Posizione SFUMATA per la mappa pubblica.
        Specie normali: 2 decimali (~1 km). Specie sensibili: 1 decimale (~10 km).
        Le coordinate esatte non escono mai da questo modello verso il pubblico.
        """
        decimali = 1 if self.specie.sensibile else 2
        return round(float(self.latitudine), decimali), round(float(self.longitudine), decimali)


class Trattamento(models.Model):
    """Una fase del percorso riabilitativo (terapia, chirurgia, voliera…)."""

    class Tipo(models.TextChoices):
        VISITA = "visita", "Visita / diagnosi"
        TERAPIA = "terapia", "Terapia farmacologica"
        CHIRURGIA = "chirurgia", "Chirurgia"
        FISIOTERAPIA = "fisioterapia", "Fisioterapia"
        SVEZZAMENTO = "svezzamento", "Alimentazione / svezzamento"
        RIABILITAZIONE = "riabilitazione", "Riabilitazione in voliera / recinto"

    ricovero = models.ForeignKey(Ricovero, on_delete=models.CASCADE, related_name="trattamenti")
    tipo = models.CharField(max_length=15, choices=Tipo.choices)
    data_inizio = models.DateField()
    data_fine = models.DateField(null=True, blank=True)
    descrizione = models.TextField(blank=True, max_length=2000)
    registrato_da = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                      related_name="+", null=True, editable=False)

    class Meta:
        verbose_name = "trattamento"
        verbose_name_plural = "trattamenti"
        ordering = ["data_inizio", "id"]

    def __str__(self):
        return f"{self.get_tipo_display()} dal {self.data_inizio:%d/%m/%Y}"

    def clean(self):
        errori = {}
        if self.data_inizio and self.data_inizio > timezone.localdate():
            errori["data_inizio"] = "La data non può essere nel futuro."
        if self.data_fine and self.data_inizio and self.data_fine < self.data_inizio:
            errori["data_fine"] = "La fine non può precedere l'inizio."
        if self.ricovero_id and self.data_inizio and self.data_inizio < self.ricovero.data_ingresso:
            errori["data_inizio"] = "Il trattamento non può iniziare prima dell'ingresso."
        if errori:
            raise ValidationError(errori)
