#!/usr/bin/env bash
# =============================================================================
# setup.sh — prepara configurazione, segreti e certificati di Recupero Fauna.
#
#   bash setup.sh                      prima installazione
#   bash setup.sh --host 192.168.1.50  indica a mano l'IP/nome con cui verrà raggiunta
#   bash setup.sh --aggiorna-host      l'IP della macchina è cambiato: aggiorna host
#                                   ammessi e certificato del server (CA e password restano)
#
# Cosa genera (tutto con valori casuali, niente è scritto nel repository):
#   .env                       configurazione con segreti         (permessi 600)
#   secrets/credenziali.txt    utenti e password di prova          (permessi 600)
#   secrets/postgres_password  password del database (Docker secret)
#   secrets/ca.crt|key         piccola autorità di certificazione privata
#   secrets/server.crt|key     certificato HTTPS del server
#   secrets/admin-client.p12   certificato client per accedere al pannello admin
#
# Requisiti: bash + openssl (Linux, Raspberry Pi OS, oppure Git Bash su Windows).
# =============================================================================
set -euo pipefail

# Git Bash su Windows converte gli argomenti che iniziano con "/" in percorsi
# (es. "/CN=..." -> "C:/Program Files/Git/CN=..."): lo disattiviamo.
export MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL="*"

cd "$(dirname "$0")"
umask 077                       # ogni file creato da qui in poi è leggibile solo da noi

DIR=secrets
HOST_EXTRA=()
MODALITA=installa

uso() { sed -n '3,9p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }
errore() { echo "ERRORE: $*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --host) [ $# -ge 2 ] || errore "--host vuole un valore"; HOST_EXTRA+=("$2"); shift 2 ;;
    --aggiorna-host) MODALITA=aggiorna; shift ;;
    -h|--help) uso 0 ;;
    *) echo "Opzione sconosciuta: $1" >&2; uso 1 ;;
  esac
done

command -v openssl >/dev/null || errore "openssl non trovato. Su Windows usa Git Bash."

# --- Funzioni di supporto -----------------------------------------------------

# Stringa casuale alfanumerica di lunghezza $1 (niente simboli: sicura in .env e sed).
casuale() {
  local s=""
  while [ "${#s}" -lt "$1" ]; do
    s="$s$(openssl rand -base64 48 | tr -dc 'A-Za-z0-9')"
  done
  printf '%s' "${s:0:$1}"
}

# Imposta CHIAVE=valore nel .env (i valori generati non contengono "|").
imposta() { sed -i "s|^$1=.*|$1=$2|" .env; }

# IP principale della macchina (Linux/Raspberry). Su Windows può non esserci: si usa --host.
ip_locale() {
  if hostname -I >/dev/null 2>&1; then
    hostname -I | awk '{print $1}'
  elif command -v ip >/dev/null 2>&1; then
    ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i=1;i<NF;i++) if ($i=="src") print $(i+1)}'
  fi
}

# Elenco host: localhost + IP rilevato + quelli passati con --host (senza doppioni).
calcola_host() {
  local rilevato; rilevato="$(ip_locale || true)"
  HOSTS=(localhost 127.0.0.1)
  for h in "$rilevato" "${HOST_EXTRA[@]+"${HOST_EXTRA[@]}"}"; do
    [ -n "$h" ] || continue
    case " ${HOSTS[*]} " in *" $h "*) ;; *) HOSTS+=("$h") ;; esac
  done
}

nuova_chiave() { openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$1" 2>/dev/null; }
seriale() { echo "0x$(openssl rand -hex 16)"; }

# Certificato del server firmato dalla CA, valido per tutti gli host calcolati.
crea_cert_server() {
  local san="" h
  for h in "${HOSTS[@]}"; do
    if [[ "$h" =~ ^[0-9]+(\.[0-9]+){3}$ ]]; then san+="IP:$h,"; else san+="DNS:$h,"; fi
  done
  cat > "$DIR/server.ext" <<EOF
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature
extendedKeyUsage = serverAuth
subjectAltName = ${san%,}
EOF
  nuova_chiave "$DIR/server.key"
  openssl req -new -key "$DIR/server.key" -subj "/CN=recupero-fauna" -out "$DIR/server.csr"
  openssl x509 -req -in "$DIR/server.csr" -CA "$DIR/ca.crt" -CAkey "$DIR/ca.key" \
    -set_serial "$(seriale)" -days 397 -sha256 -extfile "$DIR/server.ext" \
    -out "$DIR/server.crt" 2>/dev/null
  rm -f "$DIR/server.csr" "$DIR/server.ext"
}

# --- Modalità: aggiorna solo host e certificato del server ---------------------
if [ "$MODALITA" = aggiorna ]; then
  [ -f .env ] && [ -f "$DIR/ca.key" ] || errore "manca la configurazione: lancia prima bash setup.sh"
  calcola_host
  imposta DJANGO_ALLOWED_HOSTS "$(IFS=,; echo "${HOSTS[*]}")"
  crea_cert_server
  echo "Host aggiornati: ${HOSTS[*]}"
  echo "Riavvia i servizi:  docker compose up -d --force-recreate"
  exit 0
fi

# --- Modalità: prima installazione --------------------------------------------
if [ -e .env ] || [ -e "$DIR" ]; then
  errore ".env o $DIR/ esistono già: non li sovrascrivo (perderesti password e certificati).
Per cambiare solo l'IP:            bash setup.sh --aggiorna-host
Per ripartire da zero (CANCELLA il database):
  docker compose down -v && rm -rf .env $DIR && bash setup.sh"
fi

[ -f .env.example ] || errore ".env.example non trovato"
mkdir -p "$DIR"
chmod 700 "$DIR"
calcola_host

# 1. Segreti e utenti casuali -> .env
cp .env.example .env
chmod 600 .env
ADMIN_USER="admin-$(casuale 4 | tr 'A-Z' 'a-z')"
OPER_USER="operatore-$(casuale 4 | tr 'A-Z' 'a-z')"
ADMIN_PASS="$(casuale 24)"
OPER_PASS="$(casuale 24)"
ADMIN_URL="gestione-$(casuale 12 | tr 'A-Z' 'a-z')/"
P12_PASS="$(casuale 16)"

imposta DJANGO_SECRET_KEY        "$(casuale 64)"
imposta DJANGO_ADMIN_URL         "$ADMIN_URL"
imposta DJANGO_ALLOWED_HOSTS     "$(IFS=,; echo "${HOSTS[*]}")"
imposta DEMO_ADMIN_USER          "$ADMIN_USER"
imposta DEMO_ADMIN_PASSWORD      "$ADMIN_PASS"
imposta DEMO_OPERATORE_USER      "$OPER_USER"
imposta DEMO_OPERATORE_PASSWORD  "$OPER_PASS"

grep -q '=cambiami' .env && errore "qualche valore non è stato generato (vedi .env)"

# 2. Autorità di certificazione privata (CA)
nuova_chiave "$DIR/ca.key"
openssl req -x509 -new -key "$DIR/ca.key" -sha256 -days 825 \
  -subj "/CN=Recupero Fauna - CA privata" \
  -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -out "$DIR/ca.crt"

# 3. Certificato HTTPS del server
crea_cert_server

# 4. Certificato client per il pannello admin (da installare solo sul portatile dell'admin)
cat > "$DIR/client.ext" <<EOF
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature
extendedKeyUsage = clientAuth
EOF
nuova_chiave "$DIR/admin-client.key"
openssl req -new -key "$DIR/admin-client.key" -subj "/CN=$ADMIN_USER" -out "$DIR/admin-client.csr"
openssl x509 -req -in "$DIR/admin-client.csr" -CA "$DIR/ca.crt" -CAkey "$DIR/ca.key" \
  -set_serial "$(seriale)" -days 365 -sha256 -extfile "$DIR/client.ext" \
  -out "$DIR/admin-client.crt" 2>/dev/null
openssl pkcs12 -export -inkey "$DIR/admin-client.key" -in "$DIR/admin-client.crt" \
  -certfile "$DIR/ca.crt" -name "Recupero Fauna - admin" \
  -passout "pass:$P12_PASS" -out "$DIR/admin-client.p12"
rm -f "$DIR/admin-client.csr" "$DIR/client.ext"

# Password del database come Docker secret (file senza "a capo").
# 644: dentro il container la legge l'utente "postgres", che non è il proprietario.
# Sul computer resta protetta dalla cartella secrets/ (700).
printf '%s' "$(casuale 32)" > "$DIR/postgres_password"
chmod 644 "$DIR/postgres_password"

# I file letti da nginx (prossimo passo) devono essere leggibili dentro il container.
chmod 644 "$DIR/ca.crt" "$DIR/server.crt"

# 5. Riepilogo credenziali (solo in locale, permessi 600)
IMPRONTA_CA="$(openssl x509 -in "$DIR/ca.crt" -noout -fingerprint -sha256 | cut -d= -f2)"
cat > "$DIR/credenziali.txt" <<EOF
RECUPERO FAUNA - credenziali generate il $(date '+%d/%m/%Y %H:%M')
Conserva questo file in modo sicuro. NON metterlo su git.

Operatore        utente: $OPER_USER
                 password: $OPER_PASS
Amministratore   utente: $ADMIN_USER
                 password: $ADMIN_PASS
Pannello admin   percorso: /$ADMIN_URL
Certificato admin  file: $DIR/admin-client.p12
                 password del file: $P12_PASS

Host ammessi: ${HOSTS[*]}
Impronta SHA-256 della CA (per verificare il certificato nel browser):
  $IMPRONTA_CA
EOF
chmod 600 "$DIR/credenziali.txt" .env

echo
cat "$DIR/credenziali.txt"
echo
echo "Fatto. Le credenziali sono anche in $DIR/credenziali.txt"
echo "Avvia con:  docker compose up -d --build"
if [ "${#HOSTS[@]}" -le 2 ]; then
  echo
  echo "ATTENZIONE: IP della macchina non rilevato. Se l'app va raggiunta da altri PC:"
  echo "  bash setup.sh --aggiorna-host --host <IP-di-questa-macchina>"
fi
