#!/usr/bin/env bash
# Instalacja / aktualizacja Gońca na serwerze (Ubuntu/Debian, root):
#   curl -fsSL https://raw.githubusercontent.com/lewym90/typer/main/goniec/serwer/install.sh | sudo bash
# Dotyka WYŁĄCZNIE swoich rzeczy: /opt/goniec, /var/lib/goniec, /etc/goniec.env, /etc/systemd/system/goniec.service,
# /usr/local/bin/goniec i (opcjonalnie) /etc/caddy/conf.d/goniec.caddy. Nie zmienia Caddyfile ani plików innych aplikacji.
set -euo pipefail
ZRODLO="${GONIEC_ZRODLO:-https://raw.githubusercontent.com/lewym90/typer/main/goniec}"
APP=/opt/goniec/app; NODE_DIR=/opt/goniec/node; DANE=/var/lib/goniec
[ "$(id -u)" = 0 ] || { echo "Uruchom jako root (sudo)."; exit 1; }
echo "== Goniec: instalacja / aktualizacja"

# 1. Node.js – własna kopia w /opt/goniec/node (nie rusza Node innych aplikacji)
case "$(uname -m)" in x86_64) ARCH=x64;; aarch64|arm64) ARCH=arm64;; *) echo "Nieobsługiwany procesor $(uname -m)"; exit 1;; esac
if [ ! -x "$NODE_DIR/bin/node" ] || ! "$NODE_DIR/bin/node" -e 'process.exit(+process.versions.node.split(".")[0] >= 22 ? 0 : 1)'; then
  echo "-- pobieram Node.js (LTS 24)"
  PLIK=$(curl -fsSL https://nodejs.org/dist/latest-v24.x/SHASUMS256.txt | grep -o "node-v[0-9.]*-linux-$ARCH.tar.xz" | head -1)
  TMP=$(mktemp -d); curl -fsSL "https://nodejs.org/dist/latest-v24.x/$PLIK" -o "$TMP/node.tar.xz"
  (cd "$TMP" && curl -fsSL https://nodejs.org/dist/latest-v24.x/SHASUMS256.txt | grep " $PLIK\$" | sha256sum -c - >/dev/null)
  rm -rf "$NODE_DIR"; mkdir -p "$NODE_DIR"; tar -xJf "$TMP/node.tar.xz" -C "$NODE_DIR" --strip-components=1; rm -rf "$TMP"
fi
echo "-- Node $("$NODE_DIR/bin/node" -v)"

# 2. użytkownik i katalogi
id goniec >/dev/null 2>&1 || useradd --system --home "$DANE" --shell /usr/sbin/nologin goniec
mkdir -p "$APP" "$DANE"; chown goniec:goniec "$DANE"; chmod 700 "$DANE"

# 3. kod
TMP=$(mktemp -d)
for f in goniec.mjs package.json package-lock.json goniec.sh; do curl -fsSL "$ZRODLO/serwer/$f" -o "$TMP/$f"; done
install -m 644 "$TMP/goniec.mjs" "$TMP/package.json" "$TMP/package-lock.json" "$APP/"
install -m 755 "$TMP/goniec.sh" /usr/local/bin/goniec; rm -rf "$TMP"
echo "-- biblioteki"
(cd "$APP" && PATH="$NODE_DIR/bin:$PATH" npm ci --omit=dev --omit=optional --no-audit --no-fund --loglevel=error)

# 4. porty (raz wybrane zostają w /etc/goniec.env)
if [ ! -f /etc/goniec.env ]; then
  wolny() { local p=$1; while ss -ltnH "( sport = :$p )" 2>/dev/null | grep -q .; do p=$((p+1)); done; echo $p; }
  P=$(wolny 18930); PA=$(wolny $((P+1)))
  printf 'GONIEC_PORT=%s\nGONIEC_PORT_ADMIN=%s\nGONIEC_DANE=%s\n' "$P" "$PA" "$DANE" > /etc/goniec.env
fi
. /etc/goniec.env
echo "-- porty: $GONIEC_PORT (publiczny przez Caddy), $GONIEC_PORT_ADMIN (tylko serwer)"

# 5. usługa systemd
cat > /etc/systemd/system/goniec.service <<UNIT
[Unit]
Description=Goniec – bot WhatsApp właściciela
After=network-online.target
Wants=network-online.target

[Service]
User=goniec
Group=goniec
EnvironmentFile=/etc/goniec.env
WorkingDirectory=$APP
ExecStart=$NODE_DIR/bin/node $APP/goniec.mjs
Restart=always
RestartSec=5
MemoryMax=400M
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=$DANE

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable goniec >/dev/null 2>&1
systemctl restart goniec

# 6. Caddy – adres publiczny …/goniec-api (wzór z trasy Łącznika; bez ruszania Caddyfile i cudzych plików)
if command -v caddy >/dev/null && [ -d /etc/caddy/conf.d ]; then
  if [ ! -f /etc/caddy/conf.d/goniec.caddy ]; then
    LP=$(grep -oE '(127\.0\.0\.1|localhost):[0-9]+' /etc/caddy/conf.d/lacznik.caddy 2>/dev/null | head -1 | cut -d: -f2 || true)
    if [ -n "$LP" ] && grep -q 'lacznik-api' /etc/caddy/conf.d/lacznik.caddy; then
      sed -e 's/lacznik-api/goniec-api/g' -e "s/:${LP}\b/:${GONIEC_PORT}/g" -e '/flush_interval/d' \
        /etc/caddy/conf.d/lacznik.caddy > /etc/caddy/conf.d/goniec.caddy
      if caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1; then
        systemctl reload caddy && echo "-- Caddy: dodana trasa /goniec-api"
      else
        rm -f /etc/caddy/conf.d/goniec.caddy; echo "!! Caddy: wzorzec nie przeszedł sprawdzenia – trasa NIE dodana (inne aplikacje bez zmian)."
      fi
    else
      echo "!! Caddy: nie znalazłem wzorca (lacznik.caddy) – dodaj trasę /goniec-api → 127.0.0.1:${GONIEC_PORT} ręcznie."
    fi
  else
    sed -i -E "s/(127\.0\.0\.1|localhost):[0-9]+/127.0.0.1:${GONIEC_PORT}/" /etc/caddy/conf.d/goniec.caddy
    caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1 && systemctl reload caddy || true
  fi
fi

sleep 4
if systemctl is-active --quiet goniec; then echo "== Goniec działa ($(goniec stan 2>/dev/null | grep -o '"wersja": "[^"]*"' || true))"
else echo "!! Goniec nie wystartował – zobacz: goniec dziennik"; fi
cat <<'DALEJ'

Dalej (tylko za pierwszym razem):
  sudo goniec paruj 48NUMER_BOTA        → kod wpisz w WhatsAppie BOTA (Połączone urządzenia → Połącz numerem telefonu)
  sudo goniec wlasciciel 48TWOJ_NUMER
  sudo goniec kanal typer "Typer"       → klucz dla aplikacji Typer
  sudo goniec test typer
DALEJ
