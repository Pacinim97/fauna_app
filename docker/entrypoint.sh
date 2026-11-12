#!/bin/sh
# Eseguito a ogni avvio del container "web", prima del server.
set -eu

# 1. Rifiuta di partire con i valori di esempio del .env.
case "${DJANGO_SECRET_KEY:-}" in
  ""|cambiami*)
    echo "ERRORE: imposta DJANGO_SECRET_KEY nel file .env (vedi README)." >&2
    exit 1 ;;
esac
case "${POSTGRES_PASSWORD:-}" in
  ""|cambiami*)
    echo "ERRORE: imposta POSTGRES_PASSWORD nel file .env (vedi README)." >&2
    exit 1 ;;
esac

# 2. Aggiorna lo schema del database e crea la tabella della cache.
python manage.py migrate --noinput
python manage.py createcachetable

# 3. Dati e utenti di prova, solo se richiesto nel .env.
if [ "${DEMO_DATA:-0}" = "1" ]; then
  python manage.py prepara_demo
fi

# 4. Avvia il comando passato dal Dockerfile (gunicorn).
exec "$@"
