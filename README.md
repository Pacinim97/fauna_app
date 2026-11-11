# Fauna Selvatica – V1

Web app per registrare gli animali selvatici feriti soccorsi dai centri di recupero:
ingresso, causa del ferimento, tipo di ferita, luogo di ritrovamento su mappa,
percorso riabilitativo ed esito (rilascio, trasferimento, decesso).

Ha due interfacce separate:

| Interfaccia | Indirizzo | Chi la usa | Cosa vede |
|---|---|---|---|
| **Pubblica** | `/` | chiunque, senza login | mappa con posizioni **sfumate**, centri, statistiche aggregate |
| **Gestione** | `/gestione/` | operatori con login | schede complete, coordinate esatte, inserimento e modifica |
| **Admin** | `/amministrazione-riservata/` (configurabile) | solo amministratori | specie, centri, utenti, cancellazioni |

---

## 1. Installazione su Windows (prima volta)

Serve **Python 3.12 o 3.13** da [python.org](https://www.python.org/downloads/windows/).
Durante l'installazione spunta **"Add python.exe to PATH"**.

Apri **PowerShell** nella cartella del progetto (in Esplora file: tasto destro dentro
la cartella → *Apri nel terminale*) ed esegui un comando alla volta:

```powershell
# 1. Crea l'ambiente virtuale (una cartella "venv" isolata per le librerie)
py -m venv venv

# 2. Attivalo. Se PowerShell lo blocca, vedi "Problemi comuni" in fondo.
.\venv\Scripts\Activate.ps1

# 3. Installa le dipendenze
pip install -r requirements.txt

# 4. Crea il file di configurazione
copy .env.example .env
```

Ora genera una chiave segreta e incollala nel file `.env` al posto di
`cambiami-con-una-chiave-lunga-e-casuale`:

```powershell
py -c "import secrets; print(secrets.token_urlsafe(50))"
```

Poi crea il database, i dati di prova e il tuo utente amministratore:

```powershell
# 5. Crea le tabelle (e il gruppo "Operatori" con i suoi permessi)
py manage.py migrate

# 6. Carica 180 ricoveri di prova in Toscana, con un operatore di prova
py manage.py popola_demo --crea-operatore operatore1

# 7. Crea l'amministratore (ti chiede nome, email e password)
py manage.py createsuperuser
```

## 2. Avvio (ogni volta)

```powershell
.\venv\Scripts\Activate.ps1
py manage.py runserver
```

Apri il browser su:

- http://127.0.0.1:8000/ → sito pubblico
- http://127.0.0.1:8000/gestione/ → area operatori (entra con `operatore1`)
- http://127.0.0.1:8000/amministrazione-riservata/ → admin (entra con il superuser)

Per fermare il server: `Ctrl + C` nel terminale.

## 3. Comandi utili

```powershell
py manage.py test                              # 21 test automatici (sicurezza e regole)
py manage.py popola_demo --azzera              # ricrea i dati di prova da zero
py manage.py popola_demo --numero 500          # più dati
py manage.py check --deploy                    # controlla la configurazione di produzione
pip install pip-audit; pip-audit -r requirements.txt   # vulnerabilità note nelle dipendenze
```

---

## 4. Struttura del progetto

```
fauna_app/
├── manage.py                 comando principale di Django
├── requirements.txt          dipendenze con versioni bloccate
├── .env.example              modello della configurazione (il vero .env non va su git)
├── config/
│   ├── settings.py           impostazioni: tutte le scelte di sicurezza sono commentate qui
│   └── urls.py               collega pubblico, gestione e admin
├── core/                     IL CUORE: dati e regole, condivisi dalle due interfacce
│   ├── models.py             tabelle Specie, CentroRiabilitazione, Ricovero, Trattamento + validazioni
│   ├── admin.py              pannello di amministrazione
│   ├── middleware.py         intestazioni di sicurezza (Content-Security-Policy…)
│   ├── statistiche.py        conteggi aggregati
│   ├── tests.py              test automatici
│   ├── migrations/           storia dello schema del database (+ creazione gruppo Operatori)
│   └── management/commands/popola_demo.py   generatore dei dati di prova
├── gestione/                 interfaccia INTERNA (login obbligatorio)
│   ├── views.py, forms.py, urls.py
│   └── templates/gestione/
├── pubblico/                 interfaccia PUBBLICA (sola lettura)
│   ├── views.py, urls.py
│   └── templates/pubblico/
├── templates/                pagine comuni (base, login)
└── static/
    ├── css/app.css           unico foglio di stile
    ├── js/                   script delle mappe (nessuno script dentro l'HTML)
    └── vendor/leaflet/       libreria mappe, copiata in locale (niente CDN)
```

### Il modello dati

- **Specie**: nome comune e scientifico, classe, flag *sensibile* (rapaci, lupo, testuggini…).
- **CentroRiabilitazione**: nome, indirizzo, coordinate, contatti.
- **Ricovero**: la tabella centrale. Specie, età, sesso, data e luogo di ritrovamento (lat/lon),
  causa, tipo di ferita, note cliniche, centro, data di ingresso, esito, data di uscita.
  Il codice (es. `2026-0042`) è generato in automatico. I giorni di degenza si calcolano, non si inseriscono.
- **Trattamento**: le fasi del percorso riabilitativo di un ricovero (visita, chirurgia, voliera…).

Le **regole** stanno nel modello (`clean()`), così valgono ovunque, admin compreso:
nessuna data nel futuro, ingresso non prima del ritrovamento, uscita obbligatoria se l'esito
non è "in cura", coordinate solo dentro l'Italia.

Non esiste l'esito "adozione": la fauna selvatica è patrimonio indisponibile dello Stato
(L. 157/92). Un animale non rilasciabile si registra come *trasferito*.

---

## 5. Sicurezza: cosa è attivo e dove

| Minaccia | Protezione | Dove |
|---|---|---|
| SQL injection | ORM di Django (query parametrizzate); i filtri passano da form validati | ovunque |
| XSS | escape automatico nei template; dati alle mappe via `json_script`; popup creati con `textContent` | template, `static/js/` |
| XSS (difesa in profondità) | **Content-Security-Policy**: solo script e CSS del sito stesso, niente inline, niente CDN | `core/middleware.py` |
| CSRF | token obbligatorio su ogni form; logout solo via POST | Django |
| Password deboli | Argon2 + minimo 12 caratteri + blocco password comuni | `settings.py` |
| Brute force sul login | **django-axes**: 5 tentativi falliti → blocco di 30 minuti per utente+IP | `settings.py` |
| Accessi non autorizzati | login + **permesso specifico** per ogni vista; gli operatori non possono cancellare | `gestione/views.py` |
| Fuga di dati verso il pubblico | le viste pubbliche scelgono campo per campo cosa mostrare; coordinate arrotondate (~1 km, ~10 km per specie sensibili); data solo mese/anno; niente note né codici | `pubblico/views.py`, `Ricovero.coordinate_pubbliche()` |
| Clickjacking | `X-Frame-Options: DENY` e `frame-ancestors 'none'` | `settings.py`, middleware |
| Dati riservati in cache | `Cache-Control: no-store` su tutta l'area `/gestione/` | `core/middleware.py` |
| Segreti nel codice | `SECRET_KEY` letta da `.env`; senza chiave e con DEBUG spento l'app **non parte** | `settings.py` |
| Tracciabilità | chi crea e modifica ogni ricovero; log degli eventi in `sicurezza.log` | modelli, `settings.py` |
| Admin esposto | percorso non standard, configurabile da `.env` | `DJANGO_ADMIN_URL` |
| Upload malevoli | nessun upload di file nella V1 | – |

I test in `core/tests.py` verificano tutte queste protezioni: accesso negato agli anonimi,
403 senza permessi, CSRF, blocco brute force, assenza di coordinate esatte e note nelle pagine
pubbliche, escape di HTML malevolo.

---

## 6. Gestire gli utenti

- **Nuovo operatore**: nell'admin → *Utenti* → *Aggiungi*, poi aggiungilo al gruppo **Operatori**.
- Gli operatori **vedono, creano e modificano** ricoveri e trattamenti. **Non** cancellano e non toccano specie, centri o utenti.
- Un utente bloccato da troppi tentativi si sblocca dall'admin (sezione *Axes*) o con
  `py manage.py axes_reset`.

## 7. Provare la modalità "produzione" sul PC

```powershell
# nel .env metti DJANGO_DEBUG=False e una SECRET_KEY vera, poi:
py manage.py collectstatic
waitress-serve --listen=127.0.0.1:8000 config.wsgi:application
```

Per metterla davvero online servono HTTPS (poi `DJANGO_HTTPS=True` nel `.env`), un dominio in
`DJANGO_ALLOWED_HOSTS` e, con più utenti, PostgreSQL al posto di SQLite. Sono i passi della V2.

## 8. Problemi comuni

**PowerShell dice che l'esecuzione di script è disabilitata** quando attivi il venv:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

In alternativa usa il Prompt dei comandi (`cmd`) con `venv\Scripts\activate.bat`.

**`py` non è riconosciuto**: reinstalla Python spuntando "Add python.exe to PATH", oppure usa `python` al posto di `py`.

**La mappa è grigia**: le tessere arrivano da OpenStreetMap, quindi serve la connessione a internet.

---

## Idee per la V2

- Foto degli animali (upload sicuro: controllo del tipo, ridimensionamento, nomi casuali)
- Esportazione CSV e report PDF
- Autenticazione a due fattori per gli operatori (`django-otp`)
- PostgreSQL e messa online con HTTPS
- Avviso pubblico "ho trovato un animale" con modulo protetto da anti-spam
- PWA installabile per l'area operatori; app Windows nativa solo se serve davvero

I nomi dei centri nei dati di prova ("Centro Demo …") sono **fittizi**.
