# Recupero Fauna Selvatica

Web app per i centri di recupero della fauna selvatica ferita. Registra ogni animale soccorso
(specie, età, causa e tipo di ferita, luogo di ritrovamento su mappa, centro di riabilitazione,
percorso di cura, esito) e pubblica una mappa e statistiche per i cittadini, con le posizioni
volutamente sfumate per proteggere gli animali.

Stack: **Python 3.12 · Django 5.2 LTS · PostgreSQL 16 · Docker Compose · Leaflet/OpenStreetMap**.
Gira su PC (amd64) e su **Raspberry Pi 5** (arm64).

| Interfaccia | URL | Chi | Cosa |
|---|---|---|---|
| Pubblica | `/` | tutti, senza login | mappa con posizioni sfumate, centri, statistiche |
| Gestione | `/gestione/` | operatori (login) | inserimento e modifica di ricoveri e trattamenti, coordinate esatte |
| Admin | percorso casuale (vedi `secrets/credenziali.txt`) | amministratori | specie, centri, utenti, cancellazioni |

![Mappa pubblica](docs/screenshots/01-mappa-pubblica.png)

---

## 1. Avvio rapido con Docker (PC o Raspberry Pi 5)

### Prerequisiti

- **Git**
- **Docker Engine + plugin Compose v2** (il comando è `docker compose`, con lo spazio)
  - Raspberry Pi OS **64 bit** (verifica: `uname -m` → `aarch64`):
    ```bash
    curl -fsSL https://get.docker.com | sh
    sudo usermod -aG docker $USER     # poi esci e rientra
    ```
  - Windows/macOS: Docker Desktop
- Connessione a internet (per scaricare le immagini e per le mappe OpenStreetMap)

### Passi

```bash
git clone <URL-DEL-REPO> fauna_app
cd fauna_app
bash setup.sh
```

`setup.sh` (bash + openssl: Linux, Raspberry, oppure Git Bash su Windows) genera **tutti i valori
sensibili in modo casuale**, così nel repository non c'è nessun segreto né credenziale:

| Cosa | Dove finisce |
|---|---|
| chiave segreta di Django | `.env` (permessi 600) |
| password del database (Docker secret, non è una variabile d'ambiente) | `secrets/postgres_password` |
| nomi utente e password degli utenti di prova | `.env` e `secrets/credenziali.txt` |
| percorso casuale del pannello admin | `.env` e `secrets/credenziali.txt` |
| autorità di certificazione privata, certificato HTTPS del server | `secrets/` |
| certificato client per il pannello admin (`admin-client.p12`) | `secrets/` |
| host ammessi: localhost + IP della macchina (rilevato da solo) | `.env` |

Alla fine stampa le credenziali, che restano anche in `secrets/credenziali.txt`. Se l'IP non viene
rilevato, o va usato un nome diverso, indicalo a mano: `bash setup.sh --host 192.168.1.50`.

> `.env` e `secrets/` sono esclusi da git e dall'immagine Docker: vanno creati **sulla macchina
> dove gira Docker**. Lanciato una seconda volta, `setup.sh` si rifiuta di sovrascriverli.
> Il container `web` non parte se nel `.env` resta anche un solo valore segnaposto (`cambiami`).

**Se l'IP della macchina cambia** (es. il Raspberry riceve un nuovo indirizzo dalla rete):

```bash
bash setup.sh --aggiorna-host          # aggiorna host ammessi e certificato; password e CA restano
docker compose up -d --force-recreate
```

Poi avvia:

```bash
docker compose up -d --build
docker compose logs -f web        # Ctrl+C per uscire dai log (l'app resta accesa)
```

Il primo avvio sul Raspberry richiede qualche minuto (download e build). Quando nei log compare
`Listening at: http://0.0.0.0:8000`, apri **http://IP-DEL-RASPBERRY:8000/**
(o http://localhost:8000/ se sei sullo stesso computer).

### Credenziali di prova

Con `DEMO_DATA=1` (valore predefinito) al primo avvio vengono caricati **180 ricoveri di prova**
in Toscana, 20 specie, 4 centri fittizi e due utenti, con nomi e password **generati da `setup.sh`**:

| Ruolo | Dove entra | Credenziali |
|---|---|---|
| Operatore | `/gestione/` | `secrets/credenziali.txt` |
| Amministratore | `/gestione/` e pannello admin (percorso casuale) | `secrets/credenziali.txt` |

Al riavvio del container gli utenti esistenti non vengono toccati: le password cambiate
dall'admin restano tali.

### Comandi utili

```bash
docker compose ps                         # stato dei servizi
docker compose logs -f web                # log della web app
docker compose exec web python manage.py test          # test automatici
docker compose exec web python manage.py createsuperuser
docker compose down                       # spegne (i dati restano nel volume)
docker compose down -v                    # spegne e CANCELLA il database
```

---

## 2. Architettura

```mermaid
flowchart LR
    B[Browser] -- "HTTP :8000" --> W
    subgraph Docker Compose
      W["web<br/>Django + gunicorn<br/>(utente non-root)"] -- "rete_interna :5432" --> D[("db<br/>PostgreSQL 16")]
    end
    W -- "HTTPS (reverse geocoding)" --> N[Nominatim OSM]
    B -- "tessere mappa" --> T[tile.openstreetmap.org]
```

- **`db`**: immagine ufficiale `postgres:16-alpine`. Dati nel volume `dati_postgres`.
  **Nessuna porta esposta**: è raggiungibile solo dal servizio `web` sulla rete interna.
  Ha un healthcheck (`pg_isready`).
- **`web`**: costruita dal `Dockerfile`. Parte solo quando `db` è sano
  (`depends_on: condition: service_healthy`). All'avvio `docker/entrypoint.sh`:
  1. rifiuta di partire se `.env` ha ancora i valori `cambiami`;
  2. esegue le migrazioni e crea la tabella della cache;
  3. se `DEMO_DATA=1`, carica dati e utenti di prova (`prepara_demo`, idempotente);
  4. avvia gunicorn.
- La web app trova il database perché Compose le passa `DB_HOST=db`:
  `config/settings.py` usa PostgreSQL quando `DB_HOST` è impostato, SQLite altrimenti.

### Schema del database

```mermaid
erDiagram
    SPECIE ||--o{ RICOVERO : "riguarda"
    CENTRO_RIABILITAZIONE ||--o{ RICOVERO : "ospita"
    RICOVERO ||--o{ TRATTAMENTO : "ha"
    USER ||--o{ RICOVERO : "crea / modifica"
    USER ||--o{ TRATTAMENTO : "registra"

    SPECIE {
        bigint id PK
        varchar nome_comune
        varchar nome_scientifico UK
        varchar classe "mammifero, uccello, rettile, anfibio"
        bool sensibile "posizione pubblica sfumata a ~10 km"
    }
    CENTRO_RIABILITAZIONE {
        bigint id PK
        varchar nome UK
        varchar indirizzo
        varchar comune
        decimal latitudine
        decimal longitudine
        varchar telefono
        varchar email
        bool attivo
    }
    RICOVERO {
        bigint id PK
        varchar codice UK "es. 2026-0042, generato"
        bigint specie_id FK
        bigint centro_id FK
        varchar classe_eta
        char sesso
        date data_ritrovamento
        varchar comune_ritrovamento
        decimal latitudine
        decimal longitudine
        varchar causa "auto, caccia, vetro, recinzione..."
        varchar tipo_ferita
        text note_cliniche
        date data_ingresso
        varchar esito "in cura, rilasciato, trasferito, deceduto, eutanasia"
        date data_uscita
        bigint creato_da FK
        bigint modificato_da FK
        datetime creato_il
        datetime modificato_il
    }
    TRATTAMENTO {
        bigint id PK
        bigint ricovero_id FK
        varchar tipo "visita, terapia, chirurgia, voliera..."
        date data_inizio
        date data_fine
        text descrizione
        bigint registrato_da FK
    }
```

Regole di dominio (in `core/models.py`, valgono anche nell'admin): niente date future; ingresso
non prima del ritrovamento; data di uscita obbligatoria se l'esito non è "in cura"; coordinate
solo dentro l'Italia. Non esiste l'esito "adozione": la fauna selvatica è patrimonio indisponibile
dello Stato (L. 157/92).

### Struttura del repository

```
├── docker-compose.yml        servizi db + web
├── Dockerfile                immagine della web app
├── docker/entrypoint.sh      operazioni all'avvio del container
├── .env.example              modello di configurazione (il .env vero non va su git)
├── requirements.txt          dipendenze Python con versioni bloccate
├── manage.py
├── config/                   impostazioni (settings.py) e URL principali
├── core/                     modelli, regole, admin, statistiche, Nominatim, test, comandi demo
├── gestione/                 interfaccia interna (login, data entry, editing)
├── pubblico/                 interfaccia pubblica (sola lettura)
├── templates/  static/       pagine comuni, CSS, JS delle mappe, Leaflet in locale
└── docs/screenshots/         schermate della web app
```

---

## 3. Funzionalità

- **Login / logout** degli operatori, blocco dopo 5 tentativi falliti.
- **Data entry ed editing**: nuovo ingresso con mappa cliccabile, modifica, trattamenti del percorso
  riabilitativo; specie, centri e utenti dall'admin.
- **API di terze parti**: cliccando sulla mappa il campo *Comune* si compila da solo grazie al
  reverse geocoding di **Nominatim** (OpenStreetMap). La chiamata parte dal server, non dal browser,
  con User-Agent identificativo, cache di 30 giorni e massimo 1 richiesta al secondo, come chiedono le
  regole d'uso. Disattivabile con `NOMINATIM_ATTIVO=False`.
- **Area pubblica**: mappa dei ritrovamenti (posizioni arrotondate a ~1 km, ~10 km per specie
  sensibili, data solo mese/anno), centri di recupero, statistiche per causa, specie, esito e mese.

| | |
|---|---|
| ![Riepilogo](docs/screenshots/05-riepilogo.png) | ![Lista](docs/screenshots/06-lista-ricoveri.png) |
| ![Dettaglio](docs/screenshots/07-dettaglio-ricovero.png) | ![Nuovo ingresso](docs/screenshots/08-nuovo-ingresso.png) |
| ![Centri](docs/screenshots/02-centri.png) | ![Statistiche](docs/screenshots/03-statistiche.png) |

---

## 4. Sicurezza

| Minaccia | Protezione |
|---|---|
| SQL injection | ORM di Django; parametri GET validati da form |
| XSS | escape automatico nei template, `json_script`, popup con `textContent`, **Content-Security-Policy** senza script inline né CDN |
| CSRF | token su ogni form, logout solo POST |
| Brute force | django-axes: 5 tentativi → blocco 30 min |
| Password | Argon2, minimo 12 caratteri |
| Accessi | login + permesso specifico per ogni vista; gli operatori non cancellano |
| Fuga di dati pubblici | le viste pubbliche scelgono campo per campo cosa mostrare |
| SSRF verso Nominatim | URL fisso, coordinate validate, risposta troncata e trattata come dato |
| Container | utente non-root, `cap_drop: ALL`, `no-new-privileges`, DB non esposto |
| Segreti | solo nel `.env`; l'app non parte con i valori di esempio |

I test (`python manage.py test`, 32 test) verificano queste protezioni.

---

## 5. Sviluppo senza Docker (Linux o Windows con Git Bash)

Utile per modificare il codice velocemente: usa SQLite invece di PostgreSQL e il server di
sviluppo di Django, che si ricarica da solo a ogni modifica. Serve Python 3.12 o 3.13.

**1. Ambiente virtuale.** Il comando cambia un po' tra i sistemi:

```bash
# Linux / Raspberry
python3 -m venv venv
source venv/bin/activate

# Windows (Git Bash, ad esempio il terminale bash di VS Code)
py -m venv venv
source venv/Scripts/activate
```

**2. Da qui in poi i comandi sono identici** (con il venv attivo, `python` è quello giusto ovunque):

```bash
pip install -r requirements.txt

bash setup.sh                                               # se non l'hai già lanciato
sed -i "s/^DJANGO_DEBUG=.*/DJANGO_DEBUG=True/" .env      # modalità sviluppo

python manage.py migrate
python manage.py createcachetable
python manage.py prepara_demo        # dati di prova + utenti (credenziali in secrets/credenziali.txt)
python manage.py runserver           # http://127.0.0.1:8000/
```

Le volte successive bastano `source venv/bin/activate` (o `source venv/Scripts/activate` su
Windows) e `python manage.py runserver`. Per i test: `python manage.py test`.

> Senza Docker la password del database non serve: l'app usa PostgreSQL solo quando `DB_HOST`
> è impostato, cosa che fa `docker-compose.yml`.

---

## 6. Sviluppi futuri

- Foto degli animali (upload sicuro: controllo del tipo, ridimensionamento, nomi casuali)
- Esportazione CSV e report PDF
- Autenticazione a due fattori per gli operatori (`django-otp`)
- HTTPS con reverse proxy (Caddy o Nginx) davanti a gunicorn
- Backup automatico del database (`pg_dump` programmato)
- Modulo pubblico "ho trovato un animale" con protezione anti-spam
- PWA installabile per l'area operatori

---

## 7. Riferimenti

- Django 5.2: https://docs.djangoproject.com/en/5.2/ e checklist di produzione: https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/
- Docker Compose: https://docs.docker.com/compose/
- Immagine PostgreSQL: https://hub.docker.com/_/postgres
- Docker su Raspberry Pi OS 64 bit (procedura Debian): https://docs.docker.com/engine/install/debian/
- psycopg 3: https://www.psycopg.org/psycopg3/docs/
- gunicorn: https://docs.gunicorn.org/
- WhiteNoise: https://whitenoise.readthedocs.io/
- django-axes: https://django-axes.readthedocs.io/
- Leaflet: https://leafletjs.com/
- Regole d'uso delle tessere OSM: https://operations.osmfoundation.org/policies/tiles/
- Nominatim, API reverse: https://nominatim.org/release-docs/latest/api/Reverse/ e regole d'uso: https://operations.osmfoundation.org/policies/nominatim/
- Diagrammi Mermaid: https://mermaid.js.org/syntax/entityRelationshipDiagram.html
- OWASP Top 10: https://owasp.org/www-project-top-ten/
- Content-Security-Policy (MDN): https://developer.mozilla.org/it/docs/Web/HTTP/CSP
- Legge 157/1992 sulla fauna selvatica: https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:legge:1992-02-11;157

I centri nei dati di prova ("Centro Demo …") sono fittizi. Dati cartografici © OpenStreetMap contributors.
