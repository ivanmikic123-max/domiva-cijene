#!/bin/bash
# =============================================================================
# Kućna pomoćnica — dnevni posao: GitHub Actions (.github/workflows/cijene.yml); pokreće ga cron-job.org u 09:05 i
# 12:30 po zagrebačkom vremenu (zakazana pokretanja u cijene.yml su rezerva). Radi na macOS-u i Linuxu.
#   1) crawler (~/domiva/alati/crawler) povuče cjenike svih lanaca u ~/domiva/alati/cjenici/raw/<datum>/
#   2) posalji_cijene.py pošalje promjene na svaki cilj iz ciljevi.json → "dnevno" (live)
#   3) čišćenje: sirovi cjenici stariji od 7 dana, dnevnici veći od 5 MB, stari backupi baze
# Pad crawlera za pojedine lance nije greška ovog posla — ti lanci se javljaju kao „pad".
# Ručno:  bash ~/domiva/alati/pomocnica/dnevno.sh
# =============================================================================
set -u
OVDJE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ALATI="$(cd "$OVDJE/.." && pwd)"
CRAWLER="$ALATI/crawler"
CJENICI="$ALATI/cjenici"
DATUM="$(date +%F)"
RUCNO="${DOMIVA_CHAINS:-}"   # lanci zadani ručno (polje „lanci" u Run workflow) — idu uvijek, bez odgađanja
mkdir -p "$CJENICI/raw"

echo "=== $(date '+%F %T') dnevni posao pomoćnice"
# Ponovljeno pokretanje istog dana (ručno): samo lanci koji danas još nisu poslani.
# Prvo pokretanje u danu ide na sve lance iz LANCI (dolje) — dm zadnji jer objavi tek ~08:30–09:00.
DANAS_POSLANO=$(python3 -I -c "import sqlite3,sys
try: print(sqlite3.connect(sys.argv[1]).execute('SELECT COUNT(*) FROM lanci WHERE datum = ?', (sys.argv[2],)).fetchone()[0])
except Exception: print(0)" "$OVDJE/stanje-live.sqlite" "$DATUM")
if [ "${DANAS_POSLANO:-0}" -gt 0 ] && [ -z "${DOMIVA_CHAINS:-}" ]; then
  NEDOSTAJU=$(python3 -I - "$OVDJE/stanje-live.sqlite" "$DATUM" <<'PY'
import sqlite3, sys
svi = "boso branka dukat eurospin gavranovic jadranka_trgovina kaufland konzum ktc lidl metro ntl plodine ribola spar stanic stridon studenac tommy trgocentar trgovina-krk vrutak zabac dm".split()
try:
    gotovi = {l for (l,) in sqlite3.connect(sys.argv[1]).execute("SELECT lanac FROM lanci WHERE datum = ?", (sys.argv[2],))}
except Exception:
    gotovi = set()
print(",".join(l for l in svi if l not in gotovi))
PY
)
  if [ -z "$NEDOSTAJU" ]; then echo "→ svi lanci su već poslani za $DATUM"; exit 0; fi
  echo "→ ponovno: samo $NEDOSTAJU"
  export DOMIVA_CHAINS="$NEDOSTAJU"
fi

# Lanci redom (bez Lorenca, Brodokomerca, Bure i Djelo Vodice — Ivan 16.10.2026.; bez Rota — Ivan 23.12.2026., pokvareni barkodovi); isti popis je LANCI u posalji_cijene.py.
LANCI="boso,branka,dukat,eurospin,gavranovic,jadranka_trgovina,kaufland,konzum,ktc,lidl,metro,ntl,plodine,ribola,spar,stanic,stridon,studenac,tommy,trgocentar,trgovina-krk,vrutak,zabac,dm"
[ -z "${DOMIVA_CHAINS:-}" ] && export DOMIVA_CHAINS="$LANCI"

# Lanci koji cjenike objavljuju postupno ujutro (Gavranović 3.12. u 10 h: 152 od 179 poslovnica, u 11 h svih 179):
# lanac poslan jednom u danu isti dan se više ne šalje, pa ih prije 12 h preskačemo — pokupi ih podnevno pokretanje.
# Isti popis je KASNE u alarm_lanci.py.
KASNE="gavranovic"
if [ -z "$RUCNO" ] && [ "$(date +%-H)" -lt 12 ]; then
  PRIJE="$DOMIVA_CHAINS"
  for L in $KASNE; do
    DOMIVA_CHAINS=$(echo ",${DOMIVA_CHAINS}," | sed -e "s/,${L},/,/" -e 's/^,//' -e 's/,$//')
  done
  export DOMIVA_CHAINS
  if [ -z "$DOMIVA_CHAINS" ]; then echo "→ prije podneva nema što povući ($KASNE čeka 12 h)"; exit 0; fi
  [ "$PRIJE" != "$DOMIVA_CHAINS" ] && echo "→ prije podneva bez: $KASNE (objavljuje postupno, ide u podnevnom pokretanju)"
fi

# --- 1) Crawler -----------------------------------------------------------
if [ "${PRESKOCI_CRAWLER:-0}" != "1" ]; then
  BRAVA="/tmp/domiva-cjenici.lock.d"
  if mkdir "$BRAVA" 2>/dev/null; then
    trap 'rmdir "$BRAVA" 2>/dev/null || true' EXIT
    # Crawler najviše 90 min (timeout na Linuxu, gtimeout iz coreutils na Macu; bez njih bez ograničenja).
    T=""; command -v timeout >/dev/null 2>&1 && T="timeout 90m"; command -v gtimeout >/dev/null 2>&1 && T="gtimeout 90m"
    # Boso traži ~14 s razmaka po poslovnici (inače blokira na sat vremena) → ~283 poslovnice ≈ 66 min.
    # Zato ide USPOREDNO s ostalim lancima, u zasebnom procesu (svaki lanac piše u svoju mapu).
    GLAVNI=$(echo ",${DOMIVA_CHAINS}," | sed 's/,boso,/,/; s/^,//; s/,$//')
    BOSO_PID=""
    if [ "$GLAVNI" != "$DOMIVA_CHAINS" ]; then
      echo "→ $(date '+%F %T') crawler boso (usporedno)" | tee -a "$CJENICI/cjenici.log"
      ( cd "$CRAWLER" && DOMIVA_API_URL="" $T .venv/bin/python -m domiva_export --out "$CJENICI" --chains boso ) >>"$CJENICI/cjenici.log" 2>&1 &
      BOSO_PID=$!
    fi
    if [ -n "$GLAVNI" ]; then
      echo "→ $(date '+%F %T') crawler $GLAVNI" | tee -a "$CJENICI/cjenici.log"
      ( cd "$CRAWLER" && DOMIVA_API_URL="" $T .venv/bin/python -m domiva_export --out "$CJENICI" --chains "$GLAVNI" ) >>"$CJENICI/cjenici.log" 2>&1 \
        || echo "crawler je završio s greškom (izlazni kod $?) — šaljem što postoji"
    fi
    if [ -n "$BOSO_PID" ]; then
      wait "$BOSO_PID" || echo "crawler za boso je završio s greškom — šaljem što postoji"
    fi
  else
    echo "→ prethodno povlačenje još traje — preskačem crawler"
  fi
fi

# --- 2) Slanje na ciljeve ---------------------------------------------------
CILJEVI=$(python3 -I -c "import json,sys; print(' '.join(json.load(open(sys.argv[1])).get('dnevno', [])))" "$OVDJE/ciljevi.json")
ISHOD=0
for CILJ in $CILJEVI; do
  URL=$(python3 -I -c "import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]['url'])" "$OVDJE/ciljevi.json" "$CILJ")
  KOD=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$URL?korak=status")
  if [ "$KOD" != "403" ] && [ "$KOD" != "200" ]; then
    echo "→ $CILJ: $URL nije dostupan (HTTP $KOD) — preskačem"
    continue
  fi
  python3 -I "$OVDJE/posalji_cijene.py" --cilj "$CILJ" --datum "$DATUM" ${DOMIVA_CHAINS:+--lanci "$DOMIVA_CHAINS"} || ISHOD=1
done

# --- 3) Čišćenje --------------------------------------------------------------
# Sirovi cjenici trebaju samo za današnje slanje (stanje je u stanje-live.sqlite) — čuvaju se 7 dana
# (dnevno ~250 MB; 15.10.2026. su napunili disk).
GRANICA=$(date -v-7d +%Y-%m-%d 2>/dev/null || date -d '7 days ago' +%Y-%m-%d)
for D in "$CJENICI"/raw/20*; do
  [ -d "$D" ] && [[ "$(basename "$D")" < "$GRANICA" ]] && rm -rf "$D" && echo "obrisan stari cjenik $(basename "$D")"
done
# Dnevnici: iznad 5 MB ostaje samo zadnjih 2000 redaka.
for L in "$CJENICI/cjenici.log" "$HOME/Library/Logs/domiva-crawler.log"; do
  if [ -f "$L" ] && [ "$(stat -f%z "$L" 2>/dev/null || stat -c%s "$L")" -gt 5242880 ]; then tail -n 2000 "$L" > "$L.tmp" && mv "$L.tmp" "$L"; fi
done
# Backupi live baze iz deploya: zadnja 3.
ls -t "$ALATI/../deploy"/backup-prod-*.sql 2>/dev/null | tail -n +4 | while read -r F; do rm -f "$F" && echo "obrisan stari backup $(basename "$F")"; done

echo "=== $(date '+%F %T') kraj"
exit $ISHOD
