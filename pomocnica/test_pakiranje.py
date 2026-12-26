"""Testovi za pakiranje.py — stvarni nazivi i podaci iz cjenika 22.12.2026. Pokretanje: python3 pomocnica/test_pakiranje.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pakiranje import pakiranje  # noqa: E402

# (naziv, upisana količina, upisana jedinica, cijena €, cijena po jedinici €) → očekivano
SLUCAJEVI = [
    # Kaufland/Tommy: količina u kg/l uz „kom"
    (("KLC Kava instant Mocca 200g", 0.2, "kom", 3.99, 19.95), (200, "g")),
    (("Bodul ex. dj. maslinovo ulje 1 l", 1, "kom", 7.19, 7.19), (1000, "ml")),
    (("Jana Ledeni čaj mango 1,5 L PET", 1.542, "kom", 1.75, 1.1), (1500, "ml")),
    # Lidl: količina bez jedinice
    (("Mljeveno meso junetina", 0.45, None, 4.89, 10.87), (450, "g")),
    (("Javorov sirup", 0.25, None, 3.99, 15.96), (250, "ml")),
    # Konzum/Plodine/Studenac: bez količine → naziv ili omjer cijena
    (("PAPRIKA MIX", None, None, 3.69, 7.38), (500, "g")),
    (("AFRODITA GEL TUS.250 ML JOJOBA OIL", None, "kom", 2.99, 11.96), (250, "ml")),
    (("BRAŠNO PŠENIČNO 1 kgNARODNO INTEG", None, None, 1.92, 1.92), (1000, "g")),
    (("N-VRHNJE KISELO VINDIJA 900G24%MM KANTICA -6/1-", None, "kom", 4.59, 5.1), (900, "g")),
    (("N-ULJE MASLINOVO LA MASSERIA 1.L EX.DJEVIČANSKO -12/1-", None, "kom", 8.79, 8.79), (1000, "ml")),
    # višestruka pakiranja
    (("Pampers vlaž.maram. Aqua ST 3x60 kom.", 180, "kom", 11.3, 6.28), (180, "kom")),
    (("0,5L PILSNER URQ.PIVO LIM 4/1", None, "kg", 6.08, 3.04), (2000, "ml")),
    (("ČAJ K PLUS ĐUMBIR LIMUN 20x2 g", None, None, 1.45, 72.5), (40, "g")),
    (("ŠEĆER BARCAFFE BIJELI 2000X4g", None, "kom", 21.23, 2.65), (8000, "g")),
    (("MASLAC 10g MEGGLE 100/1 (1)", None, "kom", 16.86, 16.86), (1000, "g")),
    # „-12/1-" je karton, ne pakiranje
    (("TJESTENINA GO-TAN 250G MIE NOODLES -12/1-", None, "kom", 2.89, 11.56), (250, "g")),
    # staklenke: upisana ocijeđena masa koju potvrđuje cijena po kg
    (("MASLINE ZVIJEZDA ZEL.BK.700 g", 0.34, "kg", 3.99, 11.74), (340, "g")),
    (("SLANUTAK DESPAR 400 g", 0.25, "kg", 0.99, 3.96), (250, "g")),
    # lanac pogriješio jedinicu 10× → naziv
    (("SLADOLED BANANKO ŠTAPIĆ 85 ml", 0.85, "l", 1.49, 1.75), (85, "ml")),
    (("PECIVO SA SIROM PP ZAM 70g PODRAVKA", 0.7, "kg", 0.59, 0.84), (70, "g")),
    # komadi
    (("JAJA KONZ. 10/1 M NTL", None, "kom", 2.45, 0.25), (10, "kom")),
    (("SVJEŽA JAJA 10/1, RAZRED M", None, "kom", 2.19, None), (10, "kom")),
    (("JAJA SVJEŽA, A KLASA - VELIČINA L, (10) NUJIĆ", None, None, 2.79, 2.79), (10, "kom")),
    (("Jaja M 10/1", 0.6, "kom", 2.99, 4.98), (10, "kom")),
    (("Naturel šum.tablete Vitamin C 24 kom", 24, "kom", 1.85, 0.08), (24, "kom")),
    (("VREĆE ZA SMEĆE 60L 15/1", 15, "kom", 3.49, 0.23), (15, "kom")),
    (("Lor Kapsule za kavu Espresso Ristre.10/1", 0.052, "kom", 6.59, 0.66), (10, "kom")),
    (("KUKURUZ ŠEĆERAC 3/1 SVJEŽI", 1, "kom", 2.39, 2.39), (3, "kom")),
    # „N/1" kod namirnica na kg/l = N kg/l
    (("BRAŠNO GLATKO T-550 5/1 ČK. MLINOVI", None, "kom", 3.95, 0.79), (5000, "g")),
    (("BRAŠNO POLUBJELO T-850 1/1", None, "kom", 1.09, 1.09), (1000, "g")),
    (("MLIJEKO TRAJNO 2,8% BOCA 6/1", None, "kom", 4.99, 0.83), (6000, "ml")),
    (("KRUMPIR BIJELI 5/1 HR", None, "kom", 3.59, 0.72), (5000, "g")),
    (("ČEŠNJAK 10/1 RINFUZA", None, "kom", 4.49, 4.49), (500, "g")),
    # ne smije: „mlijeko" usred naziva, broj iza „L"
    (("MARAMICE VL. 72/1 BABY S KOZJIM MLIJEKOM", None, "kom", 2.39, 2.39), (72, "kom")),
    (("ALUFIX VRECE ZA SMECE 120 L10/1 70X100 C", None, "kom", 3.71, 3.71), (10, "kom")),
    (("KRASTAVCI I.KL (3-6CM) 1500ML1400G (NETO", None, "kom", 4.29, 5.36), (1400, "g")),
    (("POVRĆE SVJEŽE LUK ŽUTI 4/1 RUKAVAC", None, "kom", 1.04, 1.04), (4000, "g")),
    (("PELENE AB MAXI PACK S6+48 PAMPERS", 48, "kom", 14.4, 0.3), (48, "kom")),
    (("CVJETAČA 2,5 ARDO DS 30-60", 0.4, "kom", 4.99, 2.0), (2495, "g")),
    # Studenac rinfuza: cijena po kg koja ne odgovara cijeni → 1 kg (26.12.2026.)
    (("SVINJSKI VRAT BK", None, "kg", 5.69, 2.28, "RINFUZA SVINJETINA"), (1000, "g")),
    (("SVINJSKA KOLJENICA SK RFZ", None, None, 7.19, 1.80, "RINFUZA SVINJETINA"), (1000, "g")),
    (("TELEĆI BUT BK RFZ", None, "kg", 18.99, 6.33, "RINFUZA TELETINA"), (1000, "g")),
    (("ORAH JEZGRA RFZ 200G", None, None, 2.99, 14.95, "RINFUZA"), (200, "g")),     # naziv kaže količinu
    (("ČEŠNJAK 10/1 RINFUZA", None, "kom", 4.49, 4.49, "RINFUZA POVRĆE"), (500, "g")),   # 10 glavica
    (("SIR GAUDA 2,5", None, "kg", 11.58, 4.63), (2500, "g")),   # bez rinfuze omjer i dalje vrijedi
    (("Krastavac salatni komad", 0.25, "kom", 0.89, 0.89), (250, "g")),
    # svježe bilje / vezica bez količine = 1 komad, ne 1 kg na vagu (26.12.2026.)
    (("VLASAC SVJEŽI ZB BIO ZONE", None, None, 1.69, 1.69), (1, "kom")),
    (("PERŠIN", None, None, 0.59, 0.59), (1, "kom")),
    (("MLADI LUK VEZICA", None, None, 0.79, 0.79), (1, "kom")),
    (("VLASAC 30 g", None, None, 1.59, 53.0), (30, "g")),                      # naziv kaže količinu
    (("PERŠIN KORIJEN Š-24", None, "kg", 2.59, 2.59), (1000, "g")),            # korijen na vagu
    (("ĐUMBIR", None, None, 3.99, 3.99), (None, None)),                        # đumbir i dalje web
    (("POVRĆE SVJEŽE PERŠIN FRANCUSKI SVJEŽI", 1, "kg", 3.24, 3.24), (1000, "g")),   # lanac kaže kg
    # na vagu
    (("BANANA", 1, "kg", 1.45, 1.45), (1000, "g")),
    (("LUK SREBRENAC", None, "kg", 1.99, 0.0), (1000, "g")),
    (("CAJNA KOBASICA XXL1KOM MA PIK VRBOVEC", None, "kg", 17.69, 17.69), (1000, "g")),
    (("NEKTARINA AGROVIR", None, "kg", 2.33, 2.33), (1000, "g")),
    (("NARANCA ZA SOKOVNIK", None, "kg", 1.49, 1.49), (1000, "g")),
    (("PATLIĐAN", None, "kg", 2.49, 2.49), (1000, "g")),
    (("1 0L BADEL VINO PLAVAC", None, "l", 4.99, 4.99), (1000, "ml")),
    # cijena = cijena po jedinici, a jedinice nema: komadna roba, ne 1 kg (Trgocentar, Konzum, Eurospin, KTC)
    (("ŠARNIR 8/10 MAT-PROM", None, None, 2.12, 2.12), (None, None)),
    (("METLA SOBNA 320, ARIS", None, None, 3.49, 3.49), (None, None)),
    (("HULAHOPKE RELAX 50 DEN V.1/2 CRNE", 1, None, 2.99, 2.99), (None, None)),
    (("BRAŠNO PŠENIČNO T-550 1KG", None, None, 0.99, 0.99), (1000, "g")),
]


def main():
    greske = 0
    for ulaz, ocekivano in SLUCAJEVI:
        dobiveno = pakiranje(*ulaz)
        if ocekivano[0] is None:
            ok = dobiveno == (None, None)
        else:
            ok = dobiveno[1] == ocekivano[1] and dobiveno[0] is not None and abs(dobiveno[0] - ocekivano[0]) <= 0.01 * ocekivano[0]
        if not ok:
            greske += 1
            print(f"KRIVO: {ulaz[0]} → {dobiveno}, očekivano {ocekivano}")
    print(f"{len(SLUCAJEVI) - greske}/{len(SLUCAJEVI)} točno")
    return 1 if greske else 0


if __name__ == "__main__":
    sys.exit(main())
