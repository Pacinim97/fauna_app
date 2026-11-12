"""
Prepara l'ambiente di prova SENZA domande a terminale (adatto a Docker).

Legge dal .env:
    DEMO_ADMIN_USER / DEMO_ADMIN_PASSWORD           -> amministratore (accesso all'admin)
    DEMO_OPERATORE_USER / DEMO_OPERATORE_PASSWORD   -> operatore (gruppo "Operatori")

È idempotente: si può lanciare a ogni avvio del container.
- I dati di prova vengono caricati solo se il database non ha ancora ricoveri.
- Gli utenti vengono creati solo se non esistono (le password non vengono mai
  sovrascritte: se le cambi dall'admin, il riavvio non le riporta indietro).
"""
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from core.models import Ricovero


class Command(BaseCommand):
    help = "Crea utenti demo e dati di prova leggendo le credenziali dalle variabili d'ambiente."

    def handle(self, *args, **opzioni):
        if Ricovero.objects.exists():
            self.stdout.write("Dati di prova già presenti: non li ricarico.")
        else:
            call_command("popola_demo", stdout=self.stdout)

        self._utente("DEMO_ADMIN_USER", "DEMO_ADMIN_PASSWORD", amministratore=True)
        self._utente("DEMO_OPERATORE_USER", "DEMO_OPERATORE_PASSWORD", amministratore=False)

    def _utente(self, var_nome, var_password, amministratore):
        username = os.environ.get(var_nome, "").strip()
        password = os.environ.get(var_password, "")
        if not username:
            self.stdout.write(f"{var_nome} non impostato: nessun utente creato.")
            return

        User = get_user_model()
        if User.objects.filter(username=username).exists():
            self.stdout.write(f"Utente '{username}' già esistente: non lo modifico.")
            return

        if not password or password.lower().startswith("cambiami"):
            raise CommandError(f"Imposta una password vera in {var_password} nel file .env.")
        try:
            validate_password(password, user=User(username=username))
        except ValidationError as errore:
            raise CommandError(f"{var_password} non valida: {' '.join(errore.messages)}")

        if amministratore:
            User.objects.create_superuser(username=username, password=password)
        else:
            utente = User.objects.create_user(username=username, password=password)
            utente.groups.add(Group.objects.get(name="Operatori"))
        ruolo = "amministratore" if amministratore else "operatore"
        self.stdout.write(self.style.SUCCESS(f"Creato {ruolo} '{username}'."))
