"""Test za posalji_cijene.ucitaj_dan na malom izmišljenom cjeniku (bez mreže i bez prave baze).
Pokretanje: python3 pomocnica/test_ucitaj_dan.py
Provjerava: cijena po kg/komadu → cijena pakiranja (pakiranje.py, 27.12.2026.), 0,01 € se ne sprema
(web ga briše, pa bi se broj cijena razlikovao i svaki dan išao puni uvoz)."""
import gzip
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import posalji_cijene as pc  # noqa: E402

pc.geokodiraj = lambda *a, **k: (None, None)
pc.ispis = lambda *a: None

REDOVI = [
    # (poslovnica, šifra, naziv, jedinica, cijena, cijena po jedinici, akcijska, najniža 30 dana)
    ("P1", "1", "MASLAC 250g GASTRO", "kg", 9.82, 9.82, None, 9.82),
    ("P1", "2", "JAJA K PLUS M 10/1 GASTRO", None, 0.14, 0.14, None, None),
    ("P1", "3", "PIDŽAMA MUŠKA", None, 0.01, 0.01, None, None),           # oznaka „ne prodaje se"
    ("P1", "4", "MLIJEKO 1 L", "kom", 1.29, 1.29, 0.01, None),           # akcija 0,01 € nije akcija
    ("P2", "1", "MASLAC 250g GASTRO", "kg", 9.99, 9.99, 7.99, 9.82),
    ("P2", "5", "Panceta, cca. 350g", None, 6.82, 19.49, None, None),    # već cijena komada
    ("P1", "6", "SIR GAUDA cca 3 kg", "kg", 19.99, 6.66, None, None),    # prva poslovnica: cijena komada
    ("P2", "6", "SIR GAUDA cca 3 kg", "kg", 6.49, 6.49, None, None),     # druga: cijena po kg
]
OCEKIVANO = {   # (poslovnica, šifra) → (cijena, akcijska, po jedinici, najniža 30) u centima
    ("P1", "1"): (246, None, 982, 246),
    ("P1", "2"): (140, None, 14, None),
    ("P1", "4"): (129, None, 129, None),
    ("P2", "1"): (250, 200, 999, 246),
    ("P2", "5"): (682, None, 1949, None),
    ("P1", "6"): (1999, None, 666, None),
    ("P2", "6"): (1947, None, 649, None),
}


class LazniServer:
    """Pamti operacije poslane webu (pocni/paket/zavrsi), bez mreže."""
    def __init__(self):
        self.ops = []

    def zahtjev(self, korak, tijelo=None, gzip_tijelo=None, upit=None):
        if korak == "paket":
            self.ops += [json.loads(r) for r in gzip.decompress(gzip_tijelo).decode().splitlines()]
            return {"gresaka": 0}
        return {"uvoz": 1, "cijena": 0}


def zapisi_cjenik(mapa, redovi):
    os.makedirs(mapa, exist_ok=True)
    with gzip.open(os.path.join(mapa, "prices.ndjson.gz"), "wt", encoding="utf-8") as f:
        for s, k, n, u, p, up, sp, b30 in redovi:
            f.write(json.dumps({"store_code": s, "external_code": k, "name": n, "unit": u, "price": p,
                                "unit_price": up, "special_price": sp, "best_price_30": b30}) + "\n")


def test_povijest():
    """Puni uvoz (svaki dan dok se 0,01 € nije preskakao) mora poslati „h": 2 kad je stara povijest u drugoj mjeri."""
    greske = 0
    with tempfile.TemporaryDirectory() as sirovo:
        pc.SIROVO = sirovo
        db = pc.otvori_stanje(":memory:")
        zapisi_cjenik(os.path.join(sirovo, "2026-12-26", "konzum"), REDOVI)
        pc.obradi_lanac(db, LazniServer(), "konzum", "2026-12-26", True, {}, {})
        # stanje kakvo je ostavio stari kod: meta bez faktora
        for k, m in db.execute("SELECT k, meta FROM proizvodi").fetchall():
            db.execute("UPDATE proizvodi SET meta = ? WHERE k = ?", (json.dumps(json.loads(m)[:6], ensure_ascii=False), k))
        for puni, datum, ocekivano in ((True, "2026-12-27", {"1", "2", "6"}), (False, "2026-12-28", set())):
            zapisi_cjenik(os.path.join(sirovo, datum, "konzum"), REDOVI)
            srv = LazniServer()
            pc.obradi_lanac(db, srv, "konzum", datum, puni, {}, {"konzum": {"cijena": 7, "datum_cijena": "2026-12-26"}})
            h2 = {o["k"] for o in srv.ops if o.get("t") == "p" and o.get("h") == 2}
            if h2 != ocekivano:
                greske += 1
                print(f"KRIVO: {datum} {'puni' if puni else 'razlika'} h=2 za {sorted(h2)}, očekivano {sorted(ocekivano)}")
    return greske


def main():
    with tempfile.TemporaryDirectory() as mapa:
        with gzip.open(os.path.join(mapa, "prices.ndjson.gz"), "wt", encoding="utf-8") as f:
            for s, k, n, u, p, up, sp, b30 in REDOVI:
                f.write(json.dumps({"store_code": s, "external_code": k, "name": n, "unit": u, "price": p,
                                    "unit_price": up, "special_price": sp, "best_price_30": b30}) + "\n")
        db = pc.otvori_stanje(":memory:")
        pc.ucitaj_dan(db, "konzum", mapa, {})
        dobiveno = {(s, k): (p, sp, up, b30) for s, k, p, sp, up, b30, _ in db.execute("SELECT * FROM t_c")}
        meta = {k: json.loads(m) for k, m in db.execute("SELECT k, meta FROM t_p")}
    greske = 0
    for kljuc, oc in OCEKIVANO.items():
        if dobiveno.get(kljuc) != oc:
            greske += 1
            print(f"KRIVO: {kljuc} → {dobiveno.get(kljuc)}, očekivano {oc}")
    if ("P1", "3") in dobiveno:
        greske += 1
        print("KRIVO: cijena 0,01 € je spremljena")
    if (pc.faktor_iz_mete(meta["1"]) != 0.25 or pc.faktor_iz_mete(meta["4"]) is not None
            or pc.faktor_iz_mete(meta["6"]) != 3.0 or len(meta["5"]) != 6):
        greske += 1
        print(f"KRIVO: faktor u metapodacima {meta['1']} / {meta['4']} / {meta['5']} / {meta['6']}")
    greske += test_povijest()
    ukupno = len(OCEKIVANO) + 3
    print(f"{ukupno - greske}/{ukupno} točno")
    return 1 if greske else 0


if __name__ == "__main__":
    sys.exit(main())
