#!/bin/sh
# Eseguito a ogni avvio del container "web", prima del server.
set -eu

# 1. Rifiuta di partire se il .env contiene ancora segnaposto o segreti vuoti.
#    (Stampa solo i NOMI delle variabili, mai i valori.)
DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY:-}"
SEGNAPOSTO=$(env | grep '=cambiami' | cut -d= -f1 | tr '\n' ' ' || true)
if [ -n "$SEGNAPOSTO" ]; then
  echo "ERRORE: valori non configurati nel .env: $SEGNAPOSTO" >&2
  echo "Lancia bash setup.sh (vedi README)." >&2
  exit 1
fi
if [ "${#DJANGO_SECRET_KEY}" -lt 24 ]; then
  echo "ERRORE: DJANGO_SECRET_KEY mancante o troppo corta. Lancia bash setup.sh" >&2
  exit 1
fi
if [ ! -r "${POSTGRES_PASSWORD_FILE:-/nessuno}" ] || [ "$(wc -c < "$POSTGRES_PASSWORD_FILE")" -lt 24 ]; then
  echo "ERRORE: password del database (secrets/postgres_password) mancante. Lancia bash setup.sh" >&2
  exit 1
fi

# 2. Aggiorna lo schema del database e crea la tabella della cache.
python manage.py migrate --noinput
python manage.py createcachetable

# 3. Dati e utenti di prova, solo se richiesto nel .env.
if [ "${DEMO_DATA:-0}" = "1" ]; then
  python manage.py prepara_demo
fi

# 4. Avvia il comando passato dal Dockerfile (gunicorn).
exec "$@"
