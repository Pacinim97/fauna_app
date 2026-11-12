# Immagine della web app. Funziona sia su PC (amd64) sia su Raspberry Pi 5 (arm64/aarch64):
# l'immagine base ufficiale di Python è multi-architettura.
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Utente senza privilegi: se qualcuno compromettesse l'app, non sarebbe root nel container.
RUN groupadd --system --gid 1000 app \
 && useradd --system --uid 1000 --gid app --home-dir /app --shell /usr/sbin/nologin app

# Prima solo le dipendenze: Docker riusa questo strato finché requirements.txt non cambia.
COPY requirements.txt .
RUN pip install -r requirements.txt

# Il codice resta di proprietà di root: l'utente "app" può leggerlo ma NON modificarlo.
COPY . .

# Le uniche cartelle scrivibili da "app": i file statici raccolti e i log.
RUN mkdir -p /app/staticfiles /app/logs \
 && chown app:app /app/staticfiles /app/logs

USER app

# I file statici vengono raccolti durante la build (chiave fittizia, usata solo qui).
RUN DJANGO_DEBUG=False DJANGO_SECRET_KEY=solo-per-la-build python manage.py collectstatic --noinput -v0

EXPOSE 8000

ENTRYPOINT ["sh", "/app/docker/entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", \
     "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "30", \
     "--no-control-socket", \
     "--access-logfile", "-", "--error-logfile", "-"]
