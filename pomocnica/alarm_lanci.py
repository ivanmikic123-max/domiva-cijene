"""Alarm na kraju dnevnog posla: jesu li danas stigli svi lanci, i ako nisu — zašto.

Posao PADNE (GitHub pošalje mail) kad lanac fali, a poruka kaže razlog:
  - trgovac još nije objavio današnji cjenik (ništa nije pokvareno, kasniji prolaz ga pokupi), ili
  - cjenik postoji, ali ga nismo uspjeli pročitati (promijenjen format, blokada…) — to treba popraviti.
Razlog se čita iz dnevnika crawlera (cjenici/cjenici.log).

Od 26.12.2026. (Ivan: „brže, jednostavnije, sigurnije"):
  - pokretanje prije 12 h je tolerantno (do 3 lanca smiju kasniti) i kad ga pokrene cron-job.org
    (workflow_dispatch bez polja „lanci"); uvijek strogo je samo ručno pokretanje sa zadanim lancima;
  - lanci iz KASNE (objavljuju postupno ujutro) prije 12 h se ne povlače (dnevno.sh) pa se ni ne očekuju;
  - na državni blagdan „trgovac nije objavio" nije alarm (dućani ne rade); greška pri čitanju i dalje jest;
  - isti lanac javlja se najviše jednom dnevno (tablica alarmi u stanju), pa kasniji prolazi ne šalju isti mail.

Pokretanje: python3 -I pomocnica/alarm_lanci.py <stanje-live.sqlite> <cjenici.log>
Okolina: DOMIVA_CHAINS_RUCNO (zarezom; lanci zadani ručno u Run workflow).
"""
from __future__ import annotations

import datetime as dt
import os
import re
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

NAZIVI = {
    "boso": "Boso", "branka": "Branka", "dukat": "Dukat", "eurospin": "Eurospin", "gavranovic": "Gavranović",
    "jadranka_trgovina": "Jadranka trgovina", "kaufland": "Kaufland", "konzum": "Konzum", "ktc": "KTC",
    "lidl": "Lidl", "metro": "Metro", "ntl": "NTL", "plodine": "Plodine", "ribola": "Ribola", "spar": "Spar",
    "stanic": "Stanić", "stridon": "Stridon", "studenac": "Studenac", "tommy": "Tommy", "trgocentar": "Trgocentar",
    "trgovina-krk": "Trgovina Krk", "vrutak": "Vrutak", "zabac": "Žabac", "dm": "dm",
}

# Objavljuju cjenike postupno ujutro (Gavranović 3.12. u 10 h: 152 od 179 poslovnica, u 11 h svih 179), a lanac
# poslan jednom u danu isti dan se više ne šalje → prije 12 h se ne povlače. Isti popis je KASNE u dnevno.sh.
KASNE = ("gavranovic",)

# Državni blagdani s fiksnim datumom (Zakon o blagdanima, NN 110/2019); uz njih Uskrs, Uskrsni ponedjeljak i Tijelovo.
_BLAGDANI = {(1, 1), (1, 6), (5, 1), (5, 30), (6, 22), (8, 5), (8, 15), (11, 1), (11, 18), (12, 25), (12, 26)}

# Crawler javlja da za taj dan nema datoteka (trgovac ih nije objavio).
_NEMA = re.compile(r"No .*(found|available)|Found 0 |nema izlaza|No stores imported|nema cjenika", re.I)
# Prava greška pri dohvaćanju ili čitanju.
_GRESKA = re.compile(r"Error processing|Traceback|CrawlerBlocked|blokira|HTTP/1\.1 (4\d\d|5\d\d)|Exception|timed out|Timeout", re.I)


def uskrs(godina: int) -> dt.date:
    """Datum Uskrsa (gregorijanski kalendar; algoritam Meeus/Jones/Butcher)."""
    a = godina % 19
    b, c = divmod(godina, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mjesec, dan = divmod(h + l - 7 * m + 114, 31)
    return dt.date(godina, mjesec, dan + 1)


def blagdan(d: dt.date) -> bool:
    """Državni blagdan u Hrvatskoj: dućani ne rade, pa dio lanaca taj dan ne objavi cjenik."""
    if (d.month, d.day) in _BLAGDANI:
        return True
    u = uskrs(d.year)
    return d in (u, u + dt.timedelta(days=1), u + dt.timedelta(days=60))


def razlog(lanac: str, dnevnik: list[str]) -> str:
    """'nije_objavio', 'greska' ili 'nepoznato' za lanac koji danas fali."""
    modul = lanac.replace("-", "_")
    redovi = [r for r in dnevnik if f"store.{modul}:" in r or f" {lanac} on " in r or f":{lanac}:" in r
              or f" {lanac}: " in r or re.search(rf"\b{re.escape(lanac)}\b.*PAD", r)]
    if not redovi:
        return "nepoznato"
    if any(_GRESKA.search(r) for r in redovi):
        return "greska"
    if any(_NEMA.search(r) for r in redovi):
        return "nije_objavio"
    return "nepoznato"


def zadnji_datum(stanje: str, lanac: str) -> str | None:
    try:
        d = sqlite3.connect(stanje).execute("SELECT MAX(datum) FROM lanci WHERE lanac = ?", (lanac,)).fetchone()[0]
    except Exception:
        return None
    return dt.date.fromisoformat(d).strftime("%d.%m.") if d else None


def vec_javljeni(stanje: str, danas: dt.date) -> set[str]:
    """Lanci za koje je danas već poslan alarm (da kasniji prolazi ne šalju isti mail)."""
    if not os.path.exists(stanje):
        return set()
    try:
        c = sqlite3.connect(stanje)
        return {l for (l,) in c.execute("SELECT lanac FROM alarmi WHERE datum = ?", (danas.isoformat(),))}
    except Exception:
        return set()


def zapisi_javljene(stanje: str, danas: dt.date, lanci: list[str]) -> None:
    if not os.path.exists(stanje):
        return
    try:
        c = sqlite3.connect(stanje)
        with c:
            c.execute("CREATE TABLE IF NOT EXISTS alarmi (datum TEXT, lanac TEXT, PRIMARY KEY (datum, lanac))")
            c.executemany("INSERT OR IGNORE INTO alarmi VALUES (?, ?)", [(danas.isoformat(), l) for l in lanci])
            c.execute("DELETE FROM alarmi WHERE datum < ?", ((danas - dt.timedelta(days=30)).isoformat(),))
        c.close()
    except Exception as e:
        print(f"(alarm nije zapisan u stanje: {e})")


def main(argv: list[str] | None = None, sada: dt.datetime | None = None, svi: list[str] | None = None) -> int:
    stanje, log = (sys.argv[1:] if argv is None else argv)[:2]
    sada = sada or dt.datetime.now()
    danas = sada.date()
    if svi is None:
        svi = list(__import__("posalji_cijene").LANCI)
    rucno = [l for l in os.environ.get("DOMIVA_CHAINS_RUCNO", "").split(",") if l]
    konacno = bool(rucno) or sada.hour >= 12
    trazeni = rucno or list(svi)
    if danas.weekday() >= 5:
        trazeni = [l for l in trazeni if l != "dm"]  # dm vikend cjenik objavi u ponedjeljak
    if not konacno:
        trazeni = [l for l in trazeni if l not in KASNE]  # povlače se tek od 12 h
    try:
        gotovi = {l for (l,) in sqlite3.connect(stanje).execute("SELECT lanac FROM lanci WHERE datum = ?", (danas.isoformat(),))}
    except Exception:
        gotovi = set()
    fale = [l for l in trazeni if l not in gotovi]
    print(f"Stiglo danas: {len(trazeni) - len(fale)}/{len(trazeni)} lanaca")
    if not fale:
        return 0

    try:
        with open(log, encoding="utf-8", errors="replace") as f:
            dnevnik = [r for r in f if danas.isoformat() in r[:10] or not re.match(r"\d{4}-\d\d-\d\d", r)]
    except OSError:
        dnevnik = []

    def opis(l: str) -> str:
        z = zadnji_datum(stanje, l)
        return NAZIVI.get(l, l) + (f" (zadnje cijene {z})" if z else "")

    po_razlogu: dict[str, list[str]] = {"nije_objavio": [], "greska": [], "nepoznato": []}
    for l in fale:
        po_razlogu[razlog(l, dnevnik)].append(l)
    for k, v in po_razlogu.items():
        if v:
            print(f"  {k}: {', '.join(v)}")

    if not konacno and len(fale) <= 3:
        print("Jutarnje pokretanje — kasniji pokušaj ih pokupi; alarm tek ako i tada fale.")
        return 0

    if blagdan(danas) and po_razlogu["nije_objavio"]:
        print(f"Blagdan {danas:%d.%m.}: {', '.join(NAZIVI.get(l, l) for l in po_razlogu['nije_objavio'])} "
              f"nisu objavili cjenik — dućani ne rade, to nije alarm.")
        po_razlogu["nije_objavio"] = []

    javljeni = vec_javljeni(stanje, danas)
    stari = [l for v in po_razlogu.values() for l in v if l in javljeni]
    if stari:
        print(f"Već javljeno danas, bez novog maila: {', '.join(NAZIVI.get(l, l) for l in stari)}")
    po_razlogu = {k: [l for l in v if l not in javljeni] for k, v in po_razlogu.items()}
    novi = [l for v in po_razlogu.values() for l in v]
    if not novi:
        return 0

    if po_razlogu["nije_objavio"]:
        lanci = ", ".join(opis(l) for l in po_razlogu["nije_objavio"])
        print(f"::error title=Trgovac nije objavio današnji cjenik::{lanci} — na stranici trgovca još nema cjenika "
              f"za {danas:%d.%m.} (nisu stavili nove cijene). Kod nas ništa nije pokvareno; u pomoćnici ostaju zadnje cijene, a kasniji prolaz ih pokupi kad ih objavi.")
    if po_razlogu["greska"]:
        lanci = ", ".join(opis(l) for l in po_razlogu["greska"])
        print(f"::error title=Greška pri čitanju cjenika::{lanci} — cjenik postoji, ali ga nismo uspjeli pročitati "
              f"(vjerojatno promijenjen format ili blokada). Ovo treba popraviti — dnevnik crawlera je u Artifacts.")
    if po_razlogu["nepoznato"]:
        lanci = ", ".join(opis(l) for l in po_razlogu["nepoznato"])
        print(f"::error title=Cijene nisu stigle::{lanci} — razlog nije jasan iz dnevnika; pogledaj dnevnik crawlera (Artifacts).")
    zapisi_javljene(stanje, danas, novi)
    return 1


if __name__ == "__main__":
    sys.exit(main())
