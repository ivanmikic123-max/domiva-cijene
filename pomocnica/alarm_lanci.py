"""Alarm na kraju dnevnog posla: jesu li danas stigli svi lanci, i ako nisu — zašto.

Posao PADNE (GitHub pošalje mail) kad lanac fali, a poruka kaže razlog:
  - trgovac još nije objavio današnji cjenik (ništa nije pokvareno, kasniji prolaz ga pokupi), ili
  - cjenik postoji, ali ga nismo uspjeli pročitati (promijenjen format, blokada…) — to treba popraviti.
Razlog se čita iz dnevnika crawlera (cjenici/cjenici.log).

Pokretanje: python3 -I pomocnica/alarm_lanci.py <stanje-live.sqlite> <cjenici.log>
Okolina: DOGADAJ (schedule / workflow_dispatch), DOMIVA_CHAINS_RUCNO (zarezom).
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

# Crawler javlja da za taj dan nema datoteka (trgovac ih nije objavio).
_NEMA = re.compile(r"No .*(found|available)|Found 0 |nema izlaza|No stores imported|nema cjenika", re.I)
# Prava greška pri dohvaćanju ili čitanju.
_GRESKA = re.compile(r"Error processing|Traceback|CrawlerBlocked|blokira|HTTP/1\.1 (4\d\d|5\d\d)|Exception|timed out|Timeout", re.I)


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


def main() -> int:
    stanje, log = sys.argv[1], sys.argv[2]
    danas = dt.date.today()
    svi = __import__("posalji_cijene").LANCI
    trazeni = [l for l in os.environ.get("DOMIVA_CHAINS_RUCNO", "").split(",") if l] or list(svi)
    if danas.weekday() >= 5:
        trazeni = [l for l in trazeni if l != "dm"]  # dm vikend cjenik objavi u ponedjeljak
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

    konacno = dt.datetime.now().hour >= 12 or os.environ.get("DOGADAJ") != "schedule"
    if not konacno and len(fale) <= 3:
        print("Jutarnje pokretanje — kasniji pokušaj ih pokuplja; alarm tek ako i tada fale.")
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
    return 1


if __name__ == "__main__":
    sys.exit(main())
