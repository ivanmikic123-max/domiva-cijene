#!/usr/bin/env python3
"""
Kućna pomoćnica — šalje dnevne promjene cjenika s Maca na domiva.hr.

Crawler (~/domiva/alati/crawler) svako jutro zapiše cijeli cjenik svakog lanca u
  <sirovo>/<datum>/<lanac>/{prices,stores}.ndjson.gz   (~5–7 milijuna redaka dnevno).
Toliko se ne može slati na hosting svaki dan, pa ova skripta drži lokalnu kopiju
onoga što server već ima (stanje-<cilj>.sqlite), izračuna razliku i pošalje samo nju,
u gzip paketima, na /cron/pomocnica-uvoz.php.

Ako se išta prekine, lokalna kopija se ne mijenja; sljedeće pokretanje pošalje iste
promjene ponovno (sve operacije na serveru su idempotentne). Ako se brojevi na serveru
ne slažu s lokalnom kopijom, lanac ide punim uvozom.

  python3 alati/pomocnica/posalji_cijene.py --cilj lokalno [--datum 2026-10-13] [--lanci konzum,spar] [--puni]

Ciljevi i ključevi su u alati/pomocnica/ciljevi.json (NE dizati na server).
Bez vanjskih biblioteka — samo standardni Python 3.9.
"""

import argparse
import csv
import datetime as dt
import gc
import gzip
import itertools
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from decimal import Decimal, ROUND_HALF_UP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pakiranje import pakiranje, pravilo_cijene, faktor_retka  # noqa: E402  (pakiranje u g / ml / kom, vidi pakiranje.py)
from grupiranje import Grupiranje, kljuc_eana  # noqa: E402  (isti proizvod u svim lancima, vidi grupiranje.py)
from pravila_uparivanja import (odbij, srodni_sastojci, uzi_sastojak, preradjeni_parovi, preradjeni_za,  # noqa: E402
                                 ista_kategorija, istovrsni_za, po_masnoci, bez_glutena, je_sjemenje,  # noqa: E402  (kad alias ipak nije taj sastojak)
                                 NEPREHRANA, SVJEZE)  # noqa: E402

OVDJE = os.path.dirname(os.path.abspath(__file__))
ALATI = os.path.dirname(OVDJE)                       # ~/domiva/alati
CRAWLER = os.path.join(ALATI, "crawler")
SIROVO = os.path.join(ALATI, "cjenici", "raw")
LOG_CRAWLERA = os.path.join(ALATI, "cjenici", "cjenici.log")
KOORDINATE = os.path.join(CRAWLER, "enrichment", "stores.csv")

# Lorenco, Brodokomerc, Bure i Djelo Vodice namjerno izostavljeni (Ivan 16.10.2026.; Bure i Djelo Vodice blokiraju GitHub). Roto izbačen 23.12.2026. (Ivan): od 26.11. šalje barkodove pokvarene u Excelu („3,85889E+12"), pa se ne može usporediti s drugim lancima. dm je zadnji — cjenik objavi tek ~08:30–09:00.
LANCI = [
    "boso", "branka", "dukat", "eurospin",
    "gavranovic", "jadranka_trgovina", "kaufland", "konzum", "ktc", "lidl", "metro",
    "ntl", "plodine", "ribola", "spar", "stanic", "stridon", "studenac", "tommy",
    "trgocentar", "trgovina-krk", "vrutak", "zabac", "dm",
]
OPERACIJA_PO_PAKETU = 20000
JEDINICE = {"g", "kg", "ml", "l", "kom"}


def ispis(poruka):
    print(f"{dt.datetime.now():%H:%M:%S} {poruka}", flush=True)


def centi(v):
    """Decimalni euri iz crawlera → cijeli centi (bez grešaka plutajućeg zareza).
    0 nije cijena: KTC i Eurospin upisuju 0 u akcijsku kad akcije nema, a poneki artikl ima i
    redovnu 0 — sve to je „nepoznato" (None), inače bi artikl ispao besplatan."""
    if v is None or v == "":
        return None
    try:
        c = int((Decimal(str(v)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except Exception:
        return None
    return c if c > 0 else None


def faktor_iz_mete(m):
    """Faktor cijene zapisan u metapodacima proizvoda (7. element, vidi ucitaj_dan) ili None."""
    return m[6] if len(m) > 6 else None


def centi_puta(v, faktor):
    """Kao centi(), ali cijena pomnožena faktorom (cijena po kg/l/komadu → cijena pakiranja, pakiranje.py)."""
    if v is None or v == "":
        return None
    try:
        c = int((Decimal(str(v)) * Decimal(str(faktor)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except Exception:
        return None
    return c if c > 0 else None


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

class Server:
    def __init__(self, url, kljuc):
        self.url = url
        self.kljuc = kljuc

    def zahtjev(self, korak, tijelo=None, gzip_tijelo=None, upit=None, pokusaja=4):
        q = {"korak": korak}
        q.update(upit or {})
        url = self.url + "?" + "&".join(f"{k}={v}" for k, v in q.items())
        zaglavlja = {"X-Kljuc": self.kljuc, "User-Agent": "domiva-pomocnica-uvoz/1"}
        podaci = None
        if gzip_tijelo is not None:
            podaci = gzip_tijelo
            zaglavlja["Content-Type"] = "application/octet-stream"
        elif tijelo is not None:
            podaci = json.dumps(tijelo).encode()
            zaglavlja["Content-Type"] = "application/json"
        zadnja = None
        for p in range(pokusaja):
            try:
                req = urllib.request.Request(url, data=podaci, headers=zaglavlja,
                                             method="POST" if podaci is not None else "GET")
                with urllib.request.urlopen(req, timeout=180) as r:
                    return json.loads(r.read().decode())
            except urllib.error.HTTPError as e:
                tekst = e.read().decode(errors="replace")[:300]
                zadnja = f"HTTP {e.code}: {tekst}"
                if e.code in (400, 403, 404, 409):
                    break  # ponavljanje ne pomaže
            except Exception as e:  # mreža, timeout
                zadnja = str(e)
            time.sleep(3 * (p + 1))
        raise RuntimeError(f"{korak}: {zadnja}")


# ---------------------------------------------------------------------------
# Lokalno stanje (= ono što server ima)
# ---------------------------------------------------------------------------

def otvori_stanje(put):
    db = sqlite3.connect(put, isolation_level=None)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=NORMAL")
    db.execute("PRAGMA temp_store=MEMORY")
    db.execute("PRAGMA cache_size=-200000")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS cijene (
      lanac TEXT, s TEXT, k TEXT, p INT, sp INT, up INT, b30 INT, a INT,
      PRIMARY KEY (lanac, s, k)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS proizvodi (
      lanac TEXT, k TEXT, meta TEXT, sazetak TEXT, cijena TEXT,
      PRIMARY KEY (lanac, k)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS poslovnice (
      lanac TEXT, k TEXT, meta TEXT, PRIMARY KEY (lanac, k)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS lanci (lanac TEXT PRIMARY KEY, datum TEXT);
    CREATE TABLE IF NOT EXISTS mapirano (lanac TEXT, k TEXT, PRIMARY KEY (lanac, k)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS grupirano (lanac TEXT, k TEXT, v TEXT, PRIMARY KEY (lanac, k)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS geokod (kljuc TEXT PRIMARY KEY, lat REAL, lng REAL) WITHOUT ROWID;
    """)
    return db


def ucitaj_koordinate():
    k = {}
    if not os.path.exists(KOORDINATE):
        return k
    with open(KOORDINATE, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                k[(r["chain_code"], r["code"])] = (float(r["lat"]), float(r["lon"]))
            except (ValueError, KeyError):
                pass
    return k


# Geokoder za poslovnice bez koordinata (samo nove, rijetko): na GitHubu javni photon.komoot.io (DOMIVA_PHOTON),
# na Macu lokalni Docker. Ako ne radi, preskače se.
PHOTON = os.environ.get("DOMIVA_PHOTON", "http://localhost:2322/api")
_photon_radi = None


def _photon(db, upit):
    """Jedan upit Photonu (s pamćenjem). Vraća (lat, lng) ili (None, None)."""
    global _photon_radi
    red = db.execute("SELECT lat, lng FROM geokod WHERE kljuc = ?", (upit,)).fetchone()
    if red:
        return red
    if _photon_radi is False:
        return (None, None)
    try:
        url = PHOTON + "?limit=1&lang=default&q=" + urllib.request.quote(upit + ", Hrvatska")
        zahtjev = urllib.request.Request(url, headers={"User-Agent": "domiva.hr kucna-pomocnica (info@domiva.hr)"})
        with urllib.request.urlopen(zahtjev, timeout=10) as r:
            f = (json.loads(r.read().decode()).get("features") or [None])[0]
        _photon_radi = True
    except Exception:
        _photon_radi = False
        return (None, None)
    lat = lng = None
    if f and (f.get("properties") or {}).get("countrycode") == "HR":
        lng, lat = f["geometry"]["coordinates"]
        if not (42 <= lat <= 47 and 13 <= lng <= 20):
            lat = lng = None
    db.execute("INSERT OR REPLACE INTO geokod VALUES (?,?,?)", (upit, lat, lng))
    return (lat, lng)


def _km(a, b):
    import math
    dlat = math.radians(b[0] - a[0])
    dlng = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371 * math.hypot(dlat, dlng)


def geokodiraj(db, adresa, grad, postanski):
    """
    Adresa poslovnice → (lat, lng) preko lokalnog Photona. Prvo se nađe samo mjesto;
    točna adresa vrijedi samo ako je unutar 25 km od njega (Photon zna naći istoimenu
    ulicu na drugom kraju Hrvatske). Inače poslovnica dobiva koordinate mjesta.
    """
    mjesto = (None, None)
    if grad:
        mjesto = _photon(db, f"{postanski or ''} {grad}".strip())
        if mjesto[0] is None and postanski:
            mjesto = _photon(db, grad)
    if adresa:
        tocno = _photon(db, ", ".join(x for x in (adresa, postanski, grad) if x))
        if tocno[0] is not None and (mjesto[0] is None and not grad or mjesto[0] is not None and _km(tocno, mjesto) <= 25):
            return (round(tocno[0], 6), round(tocno[1], 6))
    if mjesto[0] is not None:
        return (round(mjesto[0], 6), round(mjesto[1], 6))
    return (None, None)


def poruka_pada(lanac, datum):
    """Zadnja greška crawlera za lanac i datum iz cjenici.log (za prikaz u adminu)."""
    if not os.path.exists(LOG_CRAWLERA):
        return "nema cjenika"
    zadnja = None
    uzorak = re.compile(rf"^{datum} .*(ERROR|WARNING).*\b{re.escape(lanac)}\b")
    with open(LOG_CRAWLERA, encoding="utf-8", errors="replace") as f:
        for red in f:
            if uzorak.search(red) and "chain-ready" not in red and "nema izlaza" not in red:
                zadnja = red.strip()
    if not zadnja:
        return "nema cjenika"
    # makni vremensku oznaku i ime loggera
    return re.sub(r"^\S+ \S+:[^:]+:(ERROR|WARNING):", "", zadnja).strip()[:480]


# ---------------------------------------------------------------------------
# Jedan lanac
# ---------------------------------------------------------------------------

def ucitaj_dan(db, lanac, mapa, koord):
    """Novi dnevni cjenik → privremene tablice t_c, t_p, t_s. Vraća broj cijena."""
    # Pojedinačne naredbe, ne executescript — on bi potvrdio (COMMIT) otvorenu transakciju.
    for sql in ("DROP TABLE IF EXISTS t_c", "DROP TABLE IF EXISTS t_p", "DROP TABLE IF EXISTS t_s",
                "CREATE TEMP TABLE t_c (s TEXT, k TEXT, p INT, sp INT, up INT, b30 INT, a INT,"
                " PRIMARY KEY (s, k)) WITHOUT ROWID",
                "CREATE TEMP TABLE t_p (k TEXT PRIMARY KEY, meta TEXT) WITHOUT ROWID",
                "CREATE TEMP TABLE t_s (k TEXT PRIMARY KEY, meta TEXT) WITHOUT ROWID"):
        db.execute(sql)
    cijene_put = os.path.join(mapa, "prices.ndjson.gz")
    n = 0
    meta = {}
    pravila = {}   # k → pravilo_cijene ili None (cijena po kg/l/komadu umjesto cijene pakiranja, pakiranje.py)
    redovi = []
    with gzip.open(cijene_put, "rt", encoding="utf-8") as f:
        for red in f:
            r = json.loads(red)
            s, k, p = r.get("store_code"), r.get("external_code"), centi(r.get("price"))
            # 0,01 € je oznaka artikla koji se ne prodaje; web ga briše (pomObrisiLazneCijene), pa ga ni stanje
            # ne smije imati — inače se broj cijena nikad ne slaže i svaki dan ide puni uvoz (27.12.: 2 h umjesto ~1)
            if not s or not k or p is None or p <= 1:
                continue
            if k not in meta:
                # Lanci upisuju količinu svaki na svoj način (0,2 „kom" = 200 g, „1 l" = 1 kom, ništa…);
                # web dobiva jedno: pakiranje u g, ml ili kom (ili ništa, pa pogađa iz naziva).
                try:
                    q, u = pakiranje(r.get("name"), r.get("net_quantity"), r.get("unit"),
                                     r.get("price"), r.get("unit_price"), r.get("category_raw"), lanac)
                except Exception:  # jedan čudan naziv ne smije srušiti slanje
                    q, u = None, None
                try:
                    pravila[k] = pravilo_cijene(r.get("name"), lanac, q, u, r.get("unit"))
                except Exception:
                    pravila[k] = None
                meta[k] = [r.get("ean"), r.get("name"), r.get("brand"), q, u if u in JEDINICE else None, r.get("category_raw")]
            # „MASLAC 250g GASTRO" 9,82 € je cijena po kg → 2,46 €; „JAJA … 10/1" 0,14 € je jedno jaje → 1,40 €.
            # Akcijska, najniža u 30 dana i sidrena su u istoj mjeri; cijena po jedinici ostaje.
            fk = faktor_retka(pravila[k], r.get("price"), r.get("unit_price")) if pravila[k] else 1.0
            if fk == 1.0:
                sp = centi(r.get("special_price"))
                red_c = (s, k, p, sp, centi(r.get("unit_price")), centi(r.get("best_price_30")), centi(r.get("anchor_price")))
            else:
                p = centi_puta(r.get("price"), fk)
                if p is None or p <= 1:
                    continue
                if len(meta[k]) == 6:
                    # 7. element = faktor (ijedna cijena proizvoda preračunata); kad se promijeni, web briše staru
                    # povijest cijena proizvoda (obradi_lanac, „h": 2) jer je bila u drugoj mjeri
                    meta[k].append(round(fk, 4))
                sp = centi_puta(r.get("special_price"), fk)
                red_c = (s, k, p, sp, centi(r.get("unit_price")), centi_puta(r.get("best_price_30"), fk),
                         centi_puta(r.get("anchor_price"), fk))
            if sp is not None and sp <= 1:   # akcijska 0,01 € web također briše
                red_c = red_c[:3] + (None,) + red_c[4:]
            redovi.append(red_c)
            if len(redovi) >= 50000:
                db.executemany("INSERT OR REPLACE INTO t_c VALUES (?,?,?,?,?,?,?)", redovi)
                n += len(redovi)
                redovi = []
    db.executemany("INSERT OR REPLACE INTO t_c VALUES (?,?,?,?,?,?,?)", redovi)
    n += len(redovi)
    db.executemany("INSERT INTO t_p VALUES (?,?)", ((k, json.dumps(m, ensure_ascii=False)) for k, m in meta.items()))

    poslovnice_put = os.path.join(mapa, "stores.ndjson.gz")
    if os.path.exists(poslovnice_put):
        with gzip.open(poslovnice_put, "rt", encoding="utf-8") as f:
            for red in f:
                r = json.loads(red)
                s = r.get("store_code")
                if not s:
                    continue
                lat, lng = r.get("lat"), r.get("lng")
                if (lat is None or lng is None) and (lanac, s) in koord:
                    lat, lng = koord[(lanac, s)]
                if lat is None or lng is None:
                    lat, lng = geokodiraj(db, r.get("address"), r.get("city"), r.get("zip_code"))
                m = json.dumps([r.get("name"), r.get("address"), r.get("city"), r.get("zip_code"), lat, lng],
                               ensure_ascii=False)
                db.execute("INSERT OR REPLACE INTO t_s VALUES (?,?)", (s, m))
    # Poslovnice koje imaju cijene, a nema ih u stores.ndjson — barem šifra.
    db.execute("""INSERT OR IGNORE INTO t_s
                  SELECT DISTINCT s, json_array(s, NULL, NULL, NULL, NULL, NULL) FROM t_c""")
    return n


SAZETAK_SQL = """
WITH f AS (SELECT k, MIN(COALESCE(sp, p), p) AS e, a FROM cijene WHERE lanac = :l),
agg AS (SELECT k, MIN(e) mn, MAX(e) mx, COUNT(*) bp FROM f GROUP BY k),
mo AS (SELECT k, e, ROW_NUMBER() OVER (PARTITION BY k ORDER BY COUNT(*) DESC, e) rn FROM f GROUP BY k, e),
sa AS (SELECT k, a, ROW_NUMBER() OVER (PARTITION BY k ORDER BY COUNT(*) DESC, a) rn FROM f WHERE a IS NOT NULL GROUP BY k, a)
SELECT agg.k, agg.mn, mo.e, agg.mx, sa.a, agg.bp
FROM agg JOIN mo ON mo.k = agg.k AND mo.rn = 1
LEFT JOIN sa ON sa.k = agg.k AND sa.rn = 1
"""


def ucitaj_grupiranje(db):
    """Grupiranje iz zadnjeg poslanog stanja svih lanaca (proizvodi koji su danas novi grupiraju se prema njemu)."""
    t0 = time.time()
    redovi = []
    for lanac, k, meta, saz in db.execute("SELECT lanac, k, meta, sazetak FROM proizvodi"):
        e, naz, b, q, u = json.loads(meta)[:5]
        s = json.loads(saz) if saz else None
        # uobičajena cijena: gitara-kutija od 52 € nije boca od 22 €, Metroov karton nije limenka
        redovi.append((lanac, k, e, naz, b, q, u, s[1] if s else None))
    g = Grupiranje(redovi)
    ispis(f"grupiranje: {len(redovi)} proizvoda, {len(g.grupe)} EAN grupa, {time.time() - t0:.0f}s")
    # Grupe ostaju do kraja: Pythonov čistač ih više ne prolazi (milijuni objekata pri svakom
    # velikom čišćenju, a na runneru bi tako dirao i stranice prebačene u swap).
    del redovi
    gc.collect()
    gc.freeze()
    return g


def obradi_lanac(db, srv, lanac, datum, puni, koord, statusi, grupiranje=None):
    mapa = os.path.join(SIROVO, datum, lanac)
    cijene_put = os.path.join(mapa, "prices.ndjson.gz")
    if not os.path.exists(cijene_put):
        srv.zahtjev("pad", {"lanac": lanac, "datum": datum, "poruka": poruka_pada(lanac, datum)})
        ispis(f"{lanac:18} PAD (nema cjenika)")
        return "pad"

    poslano = db.execute("SELECT datum FROM lanci WHERE lanac = ?", (lanac,)).fetchone()
    na_serveru = statusi.get(lanac, {})
    if not puni and poslano and poslano[0] == datum and na_serveru.get("datum_cijena") == datum:
        ispis(f"{lanac:18} već poslano za {datum}")
        return "preskoceno"

    t0 = time.time()
    db.execute("BEGIN")
    try:
        n = ucitaj_dan(db, lanac, mapa, koord)
        if n == 0:
            db.execute("ROLLBACK")
            srv.zahtjev("pad", {"lanac": lanac, "datum": datum, "poruka": "cjenik je prazan"})
            ispis(f"{lanac:18} PAD (prazan cjenik)")
            return "pad"

        # Slaže li se server s lokalnom kopijom? Ako ne → puni uvoz.
        lok = db.execute("SELECT COUNT(*) FROM cijene WHERE lanac = ?", (lanac,)).fetchone()[0]
        if not puni and (lok == 0 or na_serveru.get("cijena") != lok):
            if lok or na_serveru.get("cijena"):
                ispis(f"{lanac:18} server ima {na_serveru.get('cijena')} cijena, lokalno {lok} → puni uvoz")
            puni = True

        ops = []
        # Faktori cijena od jučer (vidi ucitaj_dan) — pamte se i kad puni uvoz briše lokalno stanje
        stari_faktori = {}
        for k, m in db.execute("SELECT k, meta FROM proizvodi WHERE lanac = ? AND meta LIKE '%,%,%,%,%,%,%'", (lanac,)):
            f = faktor_iz_mete(json.loads(m))
            if f is not None:
                stari_faktori[k] = f
        if puni:
            db.execute("DELETE FROM cijene WHERE lanac = ?", (lanac,))
            db.execute("DELETE FROM proizvodi WHERE lanac = ?", (lanac,))
            db.execute("DELETE FROM poslovnice WHERE lanac = ?", (lanac,))
            db.execute("DELETE FROM grupirano WHERE lanac = ?", (lanac,))
        elif grupiranje is not None and "grupa" in na_serveru:
            # Server broji proizvode s grupom; ne slaže se s lokalnim (novi server, ručna izmjena) → pošalji sve grupe
            lok_g = db.execute("""SELECT COUNT(*) FROM grupirano g JOIN proizvodi p ON p.lanac = g.lanac AND p.k = g.k
                                  WHERE g.lanac = ? AND json_extract(g.v, '$[0]') IS NOT NULL""", (lanac,)).fetchone()[0]
            if lok_g != na_serveru["grupa"]:
                ispis(f"{lanac:18} server ima {na_serveru['grupa']} proizvoda s grupom, lokalno {lok_g} → šaljem sve grupe")
                db.execute("DELETE FROM grupirano WHERE lanac = ?", (lanac,))

        # Poslovnice: nove ili promijenjene
        for k, m in db.execute("""SELECT t.k, t.meta FROM t_s t
                                  LEFT JOIN poslovnice p ON p.lanac = ? AND p.k = t.k
                                  WHERE p.meta IS NULL OR p.meta <> t.meta""", (lanac,)).fetchall():
            n_, a, g, z, lat, lng = json.loads(m)
            ops.append({"t": "s", "k": k, "n": n_, "a": a, "g": g, "z": z, "lat": lat, "lng": lng})
            db.execute("INSERT OR REPLACE INTO poslovnice VALUES (?,?,?)", (lanac, k, m))

        # Cijene: brisanja samo u poslovnicama koje danas imaju cjenik (ostale zadržavaju
        # zadnje poznate cijene).
        brisanja = db.execute("""SELECT c.s, c.k FROM cijene c
                                 WHERE c.lanac = ? AND c.s IN (SELECT DISTINCT s FROM t_c)
                                 AND NOT EXISTS (SELECT 1 FROM t_c t WHERE t.s = c.s AND t.k = c.k)""",
                              (lanac,)).fetchall()
        nove = db.execute("""SELECT t.s, t.k, t.p, t.sp, t.up, t.b30, t.a FROM t_c t
                             LEFT JOIN cijene c ON c.lanac = ? AND c.s = t.s AND c.k = t.k
                             WHERE c.p IS NULL OR c.p IS NOT t.p OR c.sp IS NOT t.sp OR c.up IS NOT t.up
                                OR c.b30 IS NOT t.b30 OR c.a IS NOT t.a""", (lanac,)).fetchall()
        db.executemany("DELETE FROM cijene WHERE lanac = ? AND s = ? AND k = ?", [(lanac, s, k) for s, k in brisanja])
        db.executemany("INSERT OR REPLACE INTO cijene VALUES (?,?,?,?,?,?,?,?)", [(lanac,) + r for r in nove])

        # Proizvodi: metapodaci + sažetak cijena izračunat iz novog stanja
        meta = dict(db.execute("SELECT k, meta FROM t_p").fetchall())
        stari = {k: (m, s, c) for k, m, s, c in
                 db.execute("SELECT k, meta, sazetak, cijena FROM proizvodi WHERE lanac = ?", (lanac,))}
        grupe_stare = dict(db.execute("SELECT k, v FROM grupirano WHERE lanac = ?", (lanac,)).fetchall())
        p_ops = []
        imaju_cijenu = set()
        for k, mn, uob, mx, sid, bp in db.execute(SAZETAK_SQL, {"l": lanac}).fetchall():
            imaju_cijenu.add(k)
            m = meta.get(k) or (stari.get(k) or (None,))[0]
            if m is None:
                continue
            cij = json.dumps([mn, uob, mx])
            saz = json.dumps([mn, uob, mx, sid, bp])
            st = stari.get(k)
            mm = json.loads(m)
            e, naz, b, q, u, c = mm[:6]
            # Grupa (isti proizvod u drugim lancima) i gramaža po većini lanaca kad je vlastita očito kriva
            gr = None
            if grupiranje is not None:
                gr, q, u = grupiranje.odredi(lanac, k, e, naz, b, q, u, uob)
                v = json.dumps([gr, q, u])
            if st and st[0] == m and st[1] == saz and (grupiranje is None or grupe_stare.get(k) == v):
                continue
            o = {"t": "p", "k": k, "e": e, "n": naz, "b": b, "q": q, "u": u, "c": c,
                 "min": mn, "uob": uob, "max": mx, "sid": sid, "bp": bp}
            if grupiranje is not None:
                o["g"] = gr
                db.execute("INSERT OR REPLACE INTO grupirano VALUES (?,?,?)", (lanac, k, v))
            else:
                o["g"] = kljuc_eana(e)   # grupiranje nije uspjelo: barem isti EAN
            if not st or st[2] != cij:
                o["h"] = 1
            # cijena se od danas množi drukčije (npr. po kg → pakiranje): stara povijest na webu je u drugoj mjeri
            if faktor_iz_mete(mm) != stari_faktori.get(k):
                o["h"] = 2
            p_ops.append(o)
            db.execute("INSERT OR REPLACE INTO proizvodi VALUES (?,?,?,?,?)", (lanac, k, m, saz, cij))
        nestali = [k for k in stari if k not in imaju_cijenu]
        db.executemany("DELETE FROM proizvodi WHERE lanac = ? AND k = ?", [(lanac, k) for k in nestali])
        db.executemany("DELETE FROM grupirano WHERE lanac = ? AND k = ?", [(lanac, k) for k in nestali])

        ops += p_ops

        # Cijene i brisanja postaju operacije tek pri slanju, paket po paket (isti redoslijed kao prije):
        # Konzumovih ~4 mil. promjena odjednom kao rječnici bilo je ~1,3 GB više u vrhu memorije,
        # a grupiranje (25.12.2026.) samo drži ~4 GB na runneru od 7 GB.
        def sve_ops():
            yield from ops
            for s, k, p, sp, up, b30, a in nove:
                yield {"t": "c", "s": s, "k": k, "p": p, "sp": sp, "up": up, "b30": b30, "a": a}
            for s, k in brisanja:
                yield {"t": "x", "s": s, "k": k}
            for k in nestali:
                yield {"t": "xp", "k": k}
        n_ops = len(ops) + len(nove) + len(brisanja) + len(nestali)

        # Slanje
        uvoz = srv.zahtjev("pocni", {"lanac": lanac, "datum": datum, "nacin": "puni" if puni else "promjene"})["uvoz"]
        gresaka = 0
        izvor = sve_ops()
        while True:
            dio = list(itertools.islice(izvor, OPERACIJA_PO_PAKETU))
            if not dio:
                break
            tijelo = gzip.compress("\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in dio)
                                   .encode(), compresslevel=6)
            r = srv.zahtjev("paket", gzip_tijelo=tijelo, upit={"uvoz": uvoz})
            gresaka += r.get("gresaka", 0)
        r = srv.zahtjev("zavrsi", {"uvoz": uvoz})
        db.execute("INSERT OR REPLACE INTO lanci VALUES (?,?)", (lanac, datum))
        db.execute("COMMIT")
        ispis(f"{lanac:18} OK  {'PUNI ' if puni else ''}{n_ops:>8} promjena, "
              f"{r.get('cijena')} cijena na serveru, {gresaka} grešaka, {time.time() - t0:.0f}s")
        return "ok"
    except Exception:
        db.execute("ROLLBACK")
        raise


# ---------------------------------------------------------------------------
# Povezivanje proizvoda sa sastojcima (port iz pomoćnice: packages/shared/src/normalizacija.ts
# + MapiranjeServis.upariKatalogSaSastojcima). Bez modela, besplatno.
# ---------------------------------------------------------------------------

POUZDANOST_ALIASA = 0.95   # cijeli naziv == alias
POUZDANOST_FRAZE = 0.9     # naziv sadrži alias kao frazu / sve riječi aliasa
POUZDANOST_PREGLED = 0.7   # jednorječni alias usred naziva („TORTINA MLIJEKO") → admin pregled, ne koristi se

# Riječi koje kažu ŠTO je proizvod. Kad stoje ispred pronađenog aliasa, a nisu dio njega,
# alias je samo okus ili dodatak: „SOK JAGODA" nije jagoda, „VAFEL NARANČA" nije naranča.
# Trgovci kratice režu („BOMB.", „ČOKOL", „PUDIN"), pa se dulje riječi prepoznaju po
# POČETKU, a kratke (sok, čaj, gel…) samo cijele. (Pravilo PHP verzije; pomoćnica ga nema.)
VRSTE_CIJELE = set("sok caj gel pas psi pse bar ice tea jog guma zele deo vino pivo".split())
VRSTE_POCETCI = tuple("""
nekta napit sirup cedevit limunad cider liker rakij gazir energ smooth milksh
vafl vafel keks kolac torta kroas crois krafn muffin biskv strudl sendv pecivo peciv focac fokac
bomb lizal zvak karamel cokol plocic prali deser pudin rolad
sladol krem namaz jogur kefir musli pahulj zitar kasic
grick cips smoki kokic stapi kreke slanc
dzem marmel pekme umak prelj arom ekstr pasta
sampo sapun dezod losio balza regene omeks deter osvje svijec lucic mirisn parfe
hrana posla macke macak ljubim zacin dodat
""".split())


def vrsta_rijeci(rijec):
    if rijec in VRSTE_CIJELE:
        return rijec
    if len(rijec) >= 4:
        for p in VRSTE_POCETCI:
            if rijec.startswith(p):
                return p
    return None


# Uz jednorječni alias ove riječi bilo gdje u nazivu znače kozmetiku ili okus → pregled.
KOZMETIKA_OKUS = set("suncanje spf spray sprej body tijelo tijela lice kosu kose njegu sminku cok coko".split())
_TEZINA = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:g|gr|kg)\b", re.ASCII)
_TEKUCE = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:ml|l|lit)\b|\b[.,]\d+\s*l\b", re.ASCII)


# Proizvod „u prahu" nije svježi sastojak: „MLIJEKO U PRAHU" nije mlijeko, „ČOKOLADA PRAH" nije
# čokolada, „ČEŠNJAK PRAH" nije češnjak. Dopušteno samo kad je i sastojak prah (alias to kaže)
# ili je po naravi prah (kakao, kurkuma, cimet…).
_PRAH = re.compile(r"\bpra(h|hu|ha)\b")
PRAH_DOPUSTENO = tuple("prah mljeven granulir instant kakao kurkum cimet zelatin wasabi vanilin curry kari prasak papar sol".split())


def prah_nije_sastojak(naziv_norm, rijeci_aliasa):
    return bool(_PRAH.search(naziv_norm)) and not any(r.startswith(d) for r in rijeci_aliasa for d in PRAH_DOPUSTENO)


def je_okus(naziv_norm, pocetak_aliasa, rijeci_aliasa, kat=None):
    """Stoji li ispred aliasa riječ vrste proizvoda koja nije dio aliasa? („ZAČIN KUMIN" je začin kumin.)"""
    vrste_aliasa = {vrsta_rijeci(r) for r in rijeci_aliasa} - {None}
    if kat == "zacini":
        vrste_aliasa.add("zacin")
    for r in re.findall(r"[a-z]+", naziv_norm[:pocetak_aliasa]):
        v = vrsta_rijeci(r)
        if v is not None and v not in vrste_aliasa:
            return True
    return False


def normaliziraj(tekst):
    """normaliziraj(): bez dijakritika, đ→d, malim slovima, jedan razmak."""
    if not tekst:
        return ""
    t = unicodedata.normalize("NFD", tekst)
    t = "".join(c for c in t if not ("\u0300" <= c <= "\u036f"))
    t = t.replace("đ", "d").replace("Đ", "D").lower()
    return re.sub(r"\s+", " ", t).strip()


_JED = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:kg|g|ml|l|kom|kn|eur|€|%)\b", re.ASCII)
_BROJ = re.compile(r"\b\d+(?:[.,]\d+)?\b", re.ASCII)
_INTERP = re.compile(r"[.,;:!?()\[\]{}\"'`/\\|+*=<>~^&$#@%€]")


# Uz kratki alias na početku naziva znači da je to nešto drugo: gotovo jelo („GRAH S KOBASICOM",
# „SIPA SA SLANUTKOM PORCIJA"), drugi orah, igračka/čaj („JAJE IZNENAĐENJA", „JAJE ZA ČAJ"), napitak.
_KRATKA_NE = re.compile(r"\b(s|sa|i|u)\s+(?!ulju|ulje|vlastit|salamur|rasolu|soku|octu|kori|zrnu|ljusci|limenci)[a-z]{4,}|"
                        r"\bporcij|\biznenad|\bza caj|\bindijsk|\bbrazilsk|\bnap\b|\bnapit|\bdesert|\bza ceste|"
                        r"\bpanir|\bpohan|\bpecen|\bdinst|\bprzen|\bgotov|\bkinder\b|\bcok|\bploc|\btabl|"
                        r"\bbolog|\bcarb|\bposipav|\bza guranje|\bocj|\brezanc|\brezan[ai]\b|\blimenk|\bknjig|\bzveck|\bigrac|"
                        r"\brebric|\brebarc|\bkobas|\bslanin", re.ASCII)


# Alias odmah iza „u/sa/za/with/in/con" (a ispred je prava riječ) je medij, dodatak ili namjena, ne proizvod:
# „FILETI U MASLINOVO ULJE", „GRISSINI CLASSICO WITH OLIVE OIL", „BOCA ZA MASLINOVO ULJE" (Ivan 27.12.2026.:
# tuna nije maslinovo ulje). Bez „s": „S SALVETE" (Sparova marka), „H S ŠAMPON" (H&S).
_MEDIJ_ISPRED = re.compile(r"[a-z]{3,}.*(?<![a-z0-9])(?:u|sa|za|with|in|con)\s+$", re.ASCII)
_PRAH_ZA = re.compile(r"\b(?:prasak|prasek|prah)\s+za\s+$", re.ASCII)   # „PRAŠAK ZA PUDING" je puding u prahu
# Kategorije glavnog sastojka koje na početku naziva znače okus ili osnovu, a ne proizvod (glava_drugog).
GLAVA_NIJE = SVJEZE | {"zacini", "mahunarke"}


# Riječi koje smiju stajati ispred kratkog aliasa: „ZAČIN KUMIN 20 G", „Šafram Kumin cijeli", „Kotany Kumin".
_PREFIKSI_KRATKE = {"zacin", "zac", "zacini", "bio", "eko", "kotanyi", "kotany", "safram", "safra", "nadalina",
                    "derma", "podravka", "vegeta", "maestro", "hod", "natura", "ostmann", "aleva", "luxor", "spar",
                    "despar", "k", "plus", "klc", "kbio", "s", "budget"}


def _pocetak_bez_marke(n, marka="", alias=""):
    """Gdje počinje prava riječ naziva: preskače kratice („N-", „TJ.", „SV."), „začin" i marku (iz cjenika
    ili poznatu marku začina) — ali nikad samu riječ aliasa („VEGETA VREĆICA" je Vegeta)."""
    rijeci_marke = {w[:5] for w in re.findall(r"[a-z]{3,}", marka or "")}
    prva_aliasa = (alias.split() or [""])[0]
    for m in re.finditer(r"[a-z]{3,}", n):
        w = m.group(0)
        if w != prva_aliasa and (w in _PREFIKSI_KRATKE or w[:5] in rijeci_marke):
            continue
        if re.search(r"\b(za|od)\W*$", n[:m.start()]):
            return None     # „FANT ZA LAZANJE" je začin za lazanje, ne lazanje
        return m.start()
    return None


def normaliziraj_za_uparivanje(tekst):
    """normalizirajZaUparivanje(): još bez količina, brojeva i interpunkcije."""
    t = _JED.sub(" ", normaliziraj(tekst))
    t = _BROJ.sub(" ", t)
    t = _INTERP.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()


def upari(db, srv, lanci):
    """Za proizvode koji još nisu poslani na uparivanje traži sastojak i šalje nova povezivanja."""
    # [[kod_sastojka, alias_norm, bazna_jedinica, kategorija_kod], ...] — kategoriju šalje noviji server
    aliasi = srv.zahtjev("aliasi")["aliasi"]
    po_normu = {}
    jedinica = {}
    kategorija = {}
    for red in aliasi:
        kod, norm, jed = red[0], red[1], red[2]
        po_normu.setdefault(norm, set()).add(kod)
        jedinica[kod] = jed
        kategorija[kod] = red[3] if len(red) > 3 and red[3] else None
    s_kategorijom = all(len(r) > 3 for r in aliasi)
    srodni = srodni_sastojci([r[:4] for r in aliasi]) if s_kategorijom else {}
    parovi = preradjeni_parovi([r[:4] for r in aliasi]) if s_kategorijom else {}
    po_kategoriji = ista_kategorija([r[:4] for r in aliasi]) if s_kategorijom else {}
    tocni = {n: next(iter(k)) for n, k in po_normu.items() if len(k) == 1}
    # Kandidati za frazu (kao u pomoćnici): ≥2 riječi, ili jedna riječ koja pripada točno jednom
    # sastojku. Kratka jedna riječ (3–5 slova: „kumin", „hren", „grah", „sipa") smije samo kao PRVA
    # riječ naziva („KUMIN MLJEVENI 15 g KOTANYI") — usred naziva je prečesto okus ili dio druge riječi.
    fraze = []
    kratke = set()
    for norm, kod in tocni.items():
        rijeci = norm.split(" ")
        if len(rijeci) == 1 and len(norm) < 6:
            # samo glavni naziv sastojka („kumin", „grah", „hren"/ren), ne nadimak: „pita" nije Pita kruh,
            # „tunj" nije Tuna svježa, „pile" nije Pile cijelo
            glavni = kod.replace("_", " ")
            if len(norm) < 3 or not (norm == glavni or (" " not in glavni and abs(len(norm) - len(glavni)) <= 1
                                                        and (norm.endswith(glavni) or glavni.endswith(norm)))):
                continue
            kratke.add(norm)
        elif len(norm) < 4:
            continue
        fraze.append((norm, kod, rijeci))
    fraze.sort(key=lambda f: (-len(f[0]), f[1]))  # najdulji (najspecifičniji) prvi
    # Jednorječni aliasi → kod: „MLIJEKO FIT ČOKOLADA" sadrži i riječ drugog sastojka (okus).
    jednorjecni = {n: k for n, k in tocni.items() if " " not in n and len(n) >= 4}
    # Aliasi po prvoj riječi — glavna (prva) riječ naziva može biti drugi sastojak (glava_drugog).
    po_prvoj = {}
    for n_, k_ in tocni.items():
        po_prvoj.setdefault(n_.split(" ")[0], []).append((n_, k_))
    for v_ in po_prvoj.values():
        v_.sort(key=lambda x: -len(x[0]))

    upit = "SELECT p.lanac, p.k, p.meta FROM proizvodi p LEFT JOIN mapirano m ON m.lanac = p.lanac AND m.k = p.k WHERE m.k IS NULL"
    if lanci:
        upit += " AND p.lanac IN (%s)" % ",".join("?" * len(lanci))
    redovi = db.execute(upit, lanci or []).fetchall()
    if not redovi:
        ispis("uparivanje: nema novih proizvoda")
        return
    nazivi = []      # (lanac, k, norm, norm_upar, kategorija lanca)
    indeks = {}      # riječ → skup indeksa u `nazivi`
    sjemenje = []    # vrećice sjemena („MRKVA" 0,59 €) nisu sastojak; pamte se kao pregledane
    for lanac, k, meta in redovi:
        m = json.loads(meta)
        if je_sjemenje(m[0]):
            sjemenje.append((lanac, k))
            continue
        naziv = m[1] or ""
        n = normaliziraj(naziv)
        nazivi.append((lanac, k, n, normaliziraj_za_uparivanje(naziv), m[5] if len(m) > 5 else None,
                       normaliziraj(m[2] or "") if len(m) > 2 else ""))
        for r in set(re.findall(r"[a-z0-9]+", n)):
            indeks.setdefault(r, set()).add(len(nazivi) - 1)

    svi_aliasi = {}  # kod → svi aliasi sastojka u jednom tekstu: riječ bilo kojeg aliasa smije stajati u nazivu
    for red in aliasi:
        svi_aliasi[red[0]] = svi_aliasi.get(red[0], "") + " | " + red[1]

    def odbijeno(i, kod, norm):
        """None = proizvod jest taj sastojak; inače (razlog, kod sastojka kojem ipak pripada ili None,
        je li to pouzdano). Pouzdano je kad naziv jasno kaže prerađeni oblik („7G KOTANYI PERŠIN")."""
        n, kl = nazivi[i][2], nazivi[i][4]
        svi = svi_aliasi.get(kod, norm)
        r = odbij(n, svi, kategorija.get(kod), kl, kod)
        z, pouzdano = None, False
        if r:
            # svježi sastojak u prerađenom obliku („RAJČICA PASIR", „PAPRIKA SLATKA MLJ.") → sastojak tog oblika
            z = preradjeni_za(n, r, parovi.get(kod), kod, kl, jednorjecni)
            pouzdano = z is not None
            z = z or istovrsni_za(n, r, kod, kategorija.get(kod), po_kategoriji) \
                or (uzi_sastojak(n, svi, srodni.get((kod, norm)))[1]   # „BRAŠNO KUKURUZN" → Kukuruzno brašno
                    if r.startswith("drugi proizvod iste marke") else None)
        else:
            r, z = uzi_sastojak(n, svi, srodni.get((kod, norm)))
            if not r:
                return None
        if z and (odbij(n, svi_aliasi.get(z, ""), kategorija.get(z), kl, z)
                  or (jedinica.get(z) == "ml" and _TEZINA.search(n) and not _TEKUCE.search(n))):
            z, pouzdano = None, False   # „220G DORINA ČOK EXTRA MLIJEKO" nije Čokoladno mlijeko
        return r, z, pouzdano

    def glava_drugog(i, kod, pocetak):
        """Naziv počinje drugim sastojkom iz druge kategorije, a pronađeni alias dolazi tek iza njega:
        „TUNA 6X80 G MASLINOVO ULJE" je tuna, „SARDINA 105 g MASLINOVO ULJE" srdela, „GRISSINI CLASSICO
        WITH OLIVE OIL" grisini, „KOMPOT BRESKVA" kompot — ulje i breskva su samo medij, dodatak ili okus
        (Ivan 27.12.2026.). Vraća (alias, kod, gdje počinje) tog sastojka ili None.
        Ne broji se: riječ kraća od 4 slova ili kratica s točkom („MEĐ PILEĆI", „MED.KR."), ni voće, povrće,
        začin ili mahunarka na početku — to je okus ili osnova („PAPRIKA SALAMA", „BRESKVA … LEDENI ČAJ",
        „SOJA VRHNJE ZA KUHANJE")."""
        n = nazivi[i][2]
        g0 = _pocetak_bez_marke(n, nazivi[i][5])
        if g0 is None or g0 >= pocetak:
            return None
        # prvi sastojak u nazivu prije aliasa — i iza marke koju lanac ne šalje („RIO MARE TUNA MASLINOVO ULJE")
        for w in re.finditer(r"(?<![a-z0-9])[a-z]{4,}", n[:pocetak]):
            if w.start() < g0:
                continue
            g = w.start()
            if re.search(r"\bza\s+$", n[:g]):
                return None     # „SET ZA MLIJEKO I ŠEĆER": namjena, ne glavni proizvod
            for a, k2 in po_prvoj.get(w.group(0), ()):
                kraj = g + len(a)
                if kraj <= pocetak and n.startswith(a, g) and not re.match(r"[a-z0-9.]", n[kraj:kraj + 1]):
                    if (k2 != kod and kategorija.get(k2) != kategorija.get(kod) and kategorija.get(k2) not in GLAVA_NIJE
                            and not (a in kratke and _KRATKA_NE.search(n))):
                        return a, k2, g
                    return None
        return None

    pogodak = {}     # indeks → (kod, pouzdanost, izvor, razlog)

    def stavi(i, kod, norm, c, izvor, razlog, pocetak=None):
        """Pogodak nakon pravila_uparivanja.py: odbijen ostaje slobodan (kraći alias drugog sastojka
        ga još može uhvatiti), a proizvod užeg srodnog sastojka ide tom sastojku. True = postavljen.
        pocetak = gdje je alias u nazivu. Kad je alias samo dodatak, proizvod ide sastojku kojim naziv počinje
        (glava_drugog: „TUNA … MASLINOVO ULJE" → tuna; uz još jedan sastojak iza njega „GRISSINI … I SEZAM"
        samo pregled, kao jednorječni alias), a uz medij „u/sa/with" bez takvog sastojka ostaje slobodan."""
        o = odbijeno(i, kod, norm)
        # Samo hrana („COLGATE VODA ZA ISPIRANJE USTA" nije voda). Kad je pronađeni alias sam vrsta proizvoda,
        # to je on, ne dodatak: „KAKAO KREM NAMAZ" je namaz, „TORTILLA ČIPS" čips, „TEMPO KAKAO ČAJNO PECIVO" keks
        # — osim čokolade i vina, koji su često samo preljev ili osnova („MEDENJACI BIJELA ČOKOLADA",
        # „OCAT VIN CRNO VINO", „SALAMA-CRNO VINO").
        if (o is None and pocetak is not None and kategorija.get(kod) not in NEPREHRANA
                and not any(vrsta_rijeci(r) not in (None, "cokol", "vino") for r in norm.split())):
            g = glava_drugog(i, kod, pocetak)
            if g:
                # glavni sastojak (ili njegov prerađeni oblik), nikad pouzdanije od samog pogotka; kad ga njegova
                # pravila odbiju („SKUŠA FILETI MASLINOVO ULJE" nije svježa skuša), proizvod ostaje bez sastojka
                a, k2, od = g
                tudi = [r for r in re.findall(r"[a-z]+", nazivi[i][2][od + len(a):])
                        if r not in norm.split() and (jednorjecni.get(r, k2) != k2 or r in KOZMETIKA_OKUS)]
                okus = " " not in a and bool(tudi)
                return stavi(i, k2, a, min(c, POUZDANOST_PREGLED if okus else POUZDANOST_FRAZE), izvor,
                             f"Naziv počinje s „{a}\", a „{norm}\" je samo dodatak."
                             + (f" Uz „{a}\" stoji i „{tudi[0]}\" — možda je okus." if okus else ""))
            if _MEDIJ_ISPRED.search(nazivi[i][2][:pocetak]) and not _PRAH_ZA.search(nazivi[i][2][:pocetak]):
                return False
        if o is None:
            k2 = po_masnoci(nazivi[i][2], kod, jedinica)
            k2 = bez_glutena(nazivi[i][2], nazivi[i][5], k2, kategorija.get(k2), jedinica)
            pogodak[i] = (k2, c, izvor, razlog if k2 == kod else f"{razlog} Posebna vrsta → {k2}.")
        elif o[1]:
            pogodak[i] = (o[1], max(c, POUZDANOST_FRAZE) if o[2] else c, izvor,
                          f"{razlog} Pripada drugom sastojku: {o[0]}.")
        return i in pogodak

    for i, (_, _, _, nu, *_) in enumerate(nazivi):
        if nu in tocni:
            stavi(i, tocni[nu], nu, POUZDANOST_ALIASA, "alias", f"Naziv je alias „{nu}\".")
    for norm, kod, rijeci in fraze:
        kandidati = set.intersection(*[indeks.get(r, set()) for r in rijeci]) if rijeci else set()
        if not kandidati:
            continue
        fraza = re.compile(r"(?<![a-z0-9])" + re.escape(norm) + r"(?![a-z0-9])")
        sve_rijeci = 2 <= len(rijeci) <= 3 and all(len(r) >= 4 for r in rijeci)
        skup_rijeci = set(rijeci)
        cvrsto = jedinica.get(kod) in ("g", "kom")
        for i in kandidati:
            if i in pogodak:
                continue
            n = nazivi[i][2]
            if cvrsto and _TEKUCE.search(n):
                continue  # sastojak u g/kom, proizvod u litrama → piće s okusom
            if prah_nije_sastojak(n, skup_rijeci):
                continue  # bez pogotka — kraći alias („mlijeko u prahu") može ga još uhvatiti
            m = fraza.search(n)
            if m and norm in kratke:
                if _pocetak_bez_marke(n, nazivi[i][5], norm) != m.start() or _KRATKA_NE.search(n) or n[m.end():m.end() + 1] == ".":
                    continue    # kratka riječ usred naziva ili gotovo jelo / drugi proizvod — bez pogotka
            if m:
                if not je_okus(n, m.start(), skup_rijeci, kategorija.get(kod)):
                    if len(rijeci) == 1:
                        tudi = [r for r in re.findall(r"[a-z]+", n[m.end():])
                                if jednorjecni.get(r, kod) != kod or r in KOZMETIKA_OKUS]
                        if tudi:
                            stavi(i, kod, norm, POUZDANOST_PREGLED, "fraza",
                                          f"Uz „{norm}\" stoji i „{tudi[0]}\" — možda je okus.", m.start())
                            continue
                        if jedinica.get(kod) == "ml" and _TEZINA.search(n):
                            stavi(i, kod, norm, POUZDANOST_PREGLED, "fraza",
                                          f"„{norm}\" se mjeri u ml, a proizvod u gramima — provjeri.", m.start())
                            continue
                        if _pocetak_bez_marke(n, nazivi[i][5], norm) != m.start():
                            stavi(i, kod, norm, POUZDANOST_PREGLED, "fraza",
                                          f"Riječ „{norm}\" nije na početku naziva — provjeri.", m.start())
                            continue
                    stavi(i, kod, norm, POUZDANOST_FRAZE, "fraza", f"Naziv sadrži frazu „{norm}\".", m.start())
            elif sve_rijeci:
                prva = min(n.find(r) for r in rijeci)
                if not je_okus(n, prva, skup_rijeci):
                    stavi(i, kod, norm, POUZDANOST_FRAZE, "rijeci", f"Naziv sadrži sve riječi „{norm}\".", prva)

    ops = [{"l": nazivi[i][0], "k": nazivi[i][1], "s": kod, "c": c, "i": izvor, "r": razlog}
           for i, (kod, c, izvor, razlog) in pogodak.items()]
    novih = 0
    for i in range(0, len(ops), OPERACIJA_PO_PAKETU):
        dio = ops[i:i + OPERACIJA_PO_PAKETU]
        tijelo = gzip.compress("\n".join(json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in dio).encode())
        novih += srv.zahtjev("mapiranja", gzip_tijelo=tijelo).get("novih", 0)
    # Sve pregledane proizvode bilježimo — i one bez pogotka; novi alias iz admina
    # ponovno otvara pregled (vidi --ponovi-uparivanje).
    db.execute("BEGIN")
    db.executemany("INSERT OR IGNORE INTO mapirano VALUES (?,?)", [(l, k) for l, k, *_ in nazivi] + sjemenje)
    db.execute("COMMIT")
    ispis(f"uparivanje: pregledano {len(nazivi)} proizvoda, pogodaka {len(ops)}, novih na serveru {novih}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cilj", required=True, help="ključ iz ciljevi.json (lokalno / live)")
    ap.add_argument("--datum", default=dt.date.today().isoformat())
    ap.add_argument("--lanci", default="", help="zarezom odvojeni kodovi; prazno = svi")
    ap.add_argument("--puni", action="store_true", help="puni uvoz umjesto samo promjena")
    ap.add_argument("--samo-uparivanje", action="store_true", help="bez cjenika, samo povezivanje proizvoda sa sastojcima")
    ap.add_argument("--ponovi-uparivanje", action="store_true", help="ponovno pregledaj sve proizvode (npr. nakon novih aliasa)")
    a = ap.parse_args()

    with open(os.path.join(OVDJE, "ciljevi.json"), encoding="utf-8") as f:
        cilj = json.load(f)[a.cilj]
    srv = Server(cilj["url"], cilj["kljuc"])
    db = otvori_stanje(os.path.join(OVDJE, f"stanje-{a.cilj}.sqlite"))
    koord = ucitaj_koordinate()
    lanci = [l for l in a.lanci.split(",") if l] or LANCI

    ispis(f"→ {a.cilj}: {cilj['url']}, datum {a.datum}, lanaca {len(lanci)}")
    if a.ponovi_uparivanje:
        db.execute("DELETE FROM mapirano")
        ispis(f"poništeno automatskih povezivanja: {srv.zahtjev('ponisti_mapiranja', {})['obrisano']}")
    if a.samo_uparivanje:
        upari(db, srv, [l for l in a.lanci.split(",") if l])
        return 0
    statusi = srv.zahtjev("status")["lanci"]
    try:
        grupiranje = ucitaj_grupiranje(db)
    except Exception as e:   # bez grupiranja cijene ipak idu (kao prije), grupe se šalju sutra
        grupiranje = None
        ispis(f"grupiranje GREŠKA: {e}")
    ishodi = {}
    for lanac in lanci:
        try:
            ishodi[lanac] = obradi_lanac(db, srv, lanac, a.datum, a.puni, koord, statusi, grupiranje)
        except Exception as e:
            ishodi[lanac] = "greska"
            ispis(f"{lanac:18} GREŠKA: {e}")
    try:
        upari(db, srv, [])
    except Exception as e:
        ispis(f"uparivanje GREŠKA: {e}")
    db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    sazetak = {k: sum(1 for v in ishodi.values() if v == k) for k in ("ok", "preskoceno", "pad", "greska")}
    ispis(f"← gotovo: {sazetak}")
    return 1 if sazetak["greska"] else 0


if __name__ == "__main__":
    sys.exit(main())
