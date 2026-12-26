"""Provjera alarma dnevnog posla (alarm_lanci.py): blagdani, jutarnja tolerancija, kasni lanci, jedan mail dnevno.

Pokretanje: python3 -I pomocnica/test_alarm_lanci.py   (bez mreže; radi na privremenoj bazi stanja)
"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import os
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alarm_lanci as A  # noqa: E402

SVI = ["boso", "gavranovic", "ribola", "lidl", "kaufland", "konzum", "dm"]
rezultati: list[tuple[str, bool]] = []


def provjeri(opis: str, uvjet: bool) -> None:
    rezultati.append((opis, bool(uvjet)))
    if not uvjet:
        print("PAD:", opis)


def stanje_s(mapa: str, datum: str, poslani: list[str]) -> str:
    put = os.path.join(mapa, f"stanje-{len(os.listdir(mapa))}.sqlite")
    c = sqlite3.connect(put)
    c.execute("CREATE TABLE lanci (lanac TEXT, datum TEXT)")
    c.executemany("INSERT INTO lanci VALUES (?, ?)", [(l, datum) for l in poslani] + [(l, "2026-12-01") for l in SVI])
    c.commit()
    c.close()
    return put


def pokreni(stanje: str, dnevnik: list[str], sada: dt.datetime, rucno: str = "") -> tuple[int, str]:
    log = stanje + ".log"
    with open(log, "w", encoding="utf-8") as f:
        f.write("\n".join(dnevnik) + "\n")
    os.environ["DOMIVA_CHAINS_RUCNO"] = rucno
    izlaz = io.StringIO()
    with contextlib.redirect_stdout(izlaz):
        kod = A.main([stanje, log], sada=sada, svi=SVI)
    return kod, izlaz.getvalue()


def nema(lanac: str, datum: str) -> str:
    return f"{datum} 10:00:00,000:crawler.crawl:ERROR:No stores imported for {lanac} on {datum}"


def greska(lanac: str, datum: str) -> str:
    return f"{datum} 10:00:00,000:crawler.store.{lanac}:ERROR:Error processing CSV file https://x/{lanac}.csv: 404"


# --- Uskrs i blagdani ---
for g, d in [(2024, "2024-03-31"), (2025, "2025-04-20"), (2026, "2026-04-05"), (2027, "2027-03-28"), (2028, "2028-04-16")]:
    provjeri(f"Uskrs {g}", A.uskrs(g) == dt.date.fromisoformat(d))
for d, ocekivano in [("2026-12-25", True), ("2026-12-26", True), ("2026-12-24", False), ("2026-12-27", False),
                     ("2027-01-01", True), ("2027-01-06", True), ("2027-03-29", True), ("2027-05-27", True),
                     ("2026-06-04", True), ("2026-11-18", True), ("2026-11-19", False), ("2026-08-05", True)]:
    provjeri(f"blagdan {d} = {ocekivano}", A.blagdan(dt.date.fromisoformat(d)) is ocekivano)

with tempfile.TemporaryDirectory() as m:
    pon = "2026-12-28"   # ponedjeljak, radni dan
    jutro, podne, popodne = (dt.datetime.fromisoformat(f"{pon} {s}") for s in ("10:30", "12:40", "17:00"))

    # Jutro: Gavranović se prije 12 h ne povlači pa ni ne očekuje
    s = stanje_s(m, pon, [l for l in SVI if l != "gavranovic"])
    kod, out = pokreni(s, [], jutro)
    provjeri("jutro bez Gavranovića = sve stiglo", kod == 0 and "Stiglo danas: 6/6" in out)

    # Jutro (i cron-job.org = workflow_dispatch bez lanaca): do 3 lanca smiju kasniti
    s = stanje_s(m, pon, ["boso", "kaufland", "konzum", "dm"])
    kod, out = pokreni(s, [nema("ribola", pon), nema("lidl", pon)], jutro)
    provjeri("jutro, 2 lanca kasne → bez alarma", kod == 0 and "Jutarnje pokretanje" in out)

    s = stanje_s(m, pon, ["boso", "dm"])
    kod, out = pokreni(s, [nema(l, pon) for l in ("ribola", "lidl", "kaufland", "konzum")], jutro)
    provjeri("jutro, 4 lanca fale → alarm", kod == 1 and "::error" in out)

    # Podne: konačno; isti lanac samo jednom dnevno
    s = stanje_s(m, pon, [l for l in SVI if l != "ribola"])
    kod, out = pokreni(s, [nema("ribola", pon)], podne)
    provjeri("podne, Ribola nije objavila → alarm", kod == 1 and "Trgovac nije objavio" in out and "Ribola" in out)
    kod, out = pokreni(s, [nema("ribola", pon)], popodne)
    provjeri("popodne, ista Ribola → bez novog maila", kod == 0 and "Već javljeno" in out)
    with sqlite3.connect(s) as c:
        c.execute("DELETE FROM lanci WHERE lanac = 'lidl' AND datum = ?", (pon,))
    kod, out = pokreni(s, [nema("ribola", pon), greska("lidl", pon)], popodne)
    provjeri("popodne, nova greška Lidl → alarm samo za Lidl",
             kod == 1 and "Greška pri čitanju cjenika::Lidl" in out and "Trgovac nije objavio" not in out)

    # Podne: Gavranović se sad očekuje
    s = stanje_s(m, pon, [l for l in SVI if l != "gavranovic"])
    kod, out = pokreni(s, [nema("gavranovic", pon)], podne)
    provjeri("podne, Gavranović fali → alarm", kod == 1 and "Gavranović" in out)

    # Blagdan: „nije objavio" nije alarm, greška pri čitanju jest
    bozic = "2026-12-25"
    s = stanje_s(m, bozic, ["boso", "gavranovic", "ribola"])
    kod, out = pokreni(s, [nema(l, bozic) for l in ("lidl", "kaufland", "konzum", "dm")], dt.datetime.fromisoformat(f"{bozic} 15:39"))
    provjeri("Božić, 4 lanca nisu objavila → bez alarma", kod == 0 and "Blagdan 25.12." in out)
    s = stanje_s(m, bozic, ["boso", "gavranovic", "ribola", "dm"])
    kod, out = pokreni(s, [nema("lidl", bozic), nema("kaufland", bozic), greska("konzum", bozic)],
                       dt.datetime.fromisoformat(f"{bozic} 15:39"))
    provjeri("Božić, greška pri čitanju Konzuma → alarm", kod == 1 and "Greška pri čitanju cjenika::Konzum" in out)

    # Ručno pokretanje sa zadanim lancima je uvijek strogo
    s = stanje_s(m, pon, [])
    kod, out = pokreni(s, [nema("dm", pon)], dt.datetime.fromisoformat(f"{pon} 10:00"), rucno="dm")
    provjeri("ručno dm ujutro, fali → alarm", kod == 1 and "Stiglo danas: 0/1" in out)
    kod, out = pokreni(s, [], dt.datetime.fromisoformat(f"{pon} 10:00"), rucno="gavranovic")
    provjeri("ručno Gavranović ujutro se očekuje", kod == 1 and "Stiglo danas: 0/1" in out)

    # Vikend: dm se ne očekuje
    sub = "2027-01-02"
    s = stanje_s(m, sub, [l for l in SVI if l != "dm"])
    kod, out = pokreni(s, [], dt.datetime.fromisoformat(f"{sub} 13:00"))
    provjeri("subota bez dm-a = sve stiglo", kod == 0 and "Stiglo danas: 6/6" in out)

    # Bez datoteke stanja: ne ruši se i ne stvara praznu bazu
    nema_baze = os.path.join(m, "nema.sqlite")
    A.zapisi_javljene(nema_baze, dt.date(2026, 12, 28), ["ribola"])
    provjeri("bez stanja nema nove datoteke", not os.path.exists(nema_baze) and A.vec_javljeni(nema_baze, dt.date(2026, 12, 28)) == set())

ok = sum(1 for _, u in rezultati if u)
print(f"test_alarm_lanci: {ok}/{len(rezultati)}")
sys.exit(0 if ok == len(rezultati) else 1)
