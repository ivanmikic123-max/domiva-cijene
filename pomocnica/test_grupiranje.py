"""Test grupiranja istih proizvoda među lancima (grupiranje.py). Pokretanje: python3 test_grupiranje.py

Primjeri su pravi nazivi iz cjenika 22.12.2026.; svaki je bio problem ili zamka.
"""
import sys

from grupiranje import Grupiranje, kljuc_eana

# (lanac, k, ean, naziv, marka, q, u)
P = [
    # Gavrilović zimska salama 300 g: tri lanca s EAN-om
    ("konzum", "1", "3858892720011", "SALAMA ZIMSKA 300G SR GAVRILOVIĆ", "GAVRILOVIĆ", 300, "g"),
    ("spar", "1", "3858892720011", "ZIMSKA SALAMA GAVRILOVIĆ 300 g", "GAVRILOVIĆ", 300, "g"),
    ("plodine", "1", "3858892720011", "SALAMA ZIMSKA GAVRILOVIC 300 G", "GAVRILOVIC", 300, "g"),
    # Vileda rukavice: M ima EAN, S je drugi proizvod
    ("konzum", "2", "4023103111111", "RUKAVICE VILEDA SENSITIVE M", "VILEDA", 1, "kom"),
    ("spar", "2", "4023103111111", "RUKAVICE GUMENE SENSITIVE VEL M VILEDA", "VILEDA", 1, "kom"),
    ("plodine", "2", "4023103111111", "VILEDA RUKAVICE SENSITIVE VEL.M", "VILEDA", 1, "kom"),
    # Garnier deo za muškarce
    ("konzum", "3", "3600542222222", "DEO GARNIER MAGNESIUM MEN SPRAY 150ml", "GARNIER", 150, "ml"),
    ("spar", "3", "3600542222222", "GARNIER DEO MEN MAGNESIUM ULTRA DRY 150 ml", "GARNIER", 150, "ml"),
    # Dukat mlijeko 3,2 %
    ("konzum", "4", "3850108033333", "MLIJEKO TRAJNO 3,2% 1L DUKAT", "DUKAT", 1000, "ml"),
    ("spar", "4", "3850108033333", "DUKAT TRAJNO MLIJEKO 3,2 % 1 L", "DUKAT", 1000, "ml"),
    # Coccolino 925 ml (nova formula, 943 ml je drugi proizvod)
    ("konzum", "5", "8720181444444", "COCCOLINO KONC.925 ML BLUE BOOST", "COCCOLINO", 925, "ml"),
    ("spar", "5", "8720181444444", "Coccolino omekšivač 925 ml Blue Boost", "COCCOLINO", 925, "ml"),
    # Pakiranje: igračka (kom), sir na vagu, dm, bez jedinice
    ("spar", "6", "5900000555555", "LUTKA BARBIE 9522", "MATTEL", 1, "kom"),
    ("plodine", "6", "5900000555555", "BARBIE LUTKA 9522 1/1", "MATTEL", 1, "kom"),
    ("konzum", "6", "5900000555555", "LUTKA BARBIE 9522", "MATTEL", 1000, "g"),          # lažnih 1000 g
    ("spar", "7", "3850100666666", "SIR POLUTVRDI SPORT 45% 600 g ZDENKA", "ZDENKA", 600, "g"),
    ("plodine", "7", "3850100666666", "SIR SPORT 600G ZDENKA", "ZDENKA", 600, "g"),
    ("konzum", "7", "3850100666666", "SIR POLUTV SPORT 45% ZDENKA", "ZDENKA", 1000, "g"),  # na vagu, po kg
    ("spar", "8", "3337875777777", "LA ROCHE-POSAY EFFACLAR GEL 200ml", "LA ROCHE-POSAY", 200, "ml"),
    ("plodine", "8", "3337875777777", "LA ROCHE POSAY EFFACLAR GEL ZA LICE 200 ML", "LA ROCHE-POSAY", 200, "ml"),
    ("dm", "8", "3337875777777", "La Roche-Posay Effa.gel čišć. lica", "LA ROCHE-POSAY", 300, "ml"),  # službeni podatak
    ("spar", "9", "3850151888888", "TRAVARICA ŠIBENSKA 0,70 L", "BADEL", 700, "ml"),
    ("plodine", "9", "3850151888888", "RAKIJA TRAVARICA ŠIBENSKA 0.7L BADEL", "BADEL", 700, "ml"),
    ("ribola", "9", "3850151888888", "TRAVARICA ŠIBENSKA 0,70", "BADEL", 699.97, "g"),    # bez jedinice → g
    ("studenac", "9", "3850151888888", "TRAVARICA ŠIBENSKA BADEL", "BADEL", None, None),   # bez pakiranja
    # Coca-Cola 2 l: glavni EAN u četiri lanca, uvozna/promo boca (drugi EAN) u dva; Zero i višepak su drugo
    ("konzum", "10", "5449000000286", "GAZ PIĆE COCA COLA 2L", "COCA COLA", 2000, "ml"),
    ("spar", "10", "5449000000286", "GAZIRANO PIĆE COCA-COLA 2 L", "Coca-Cola", 2000, "ml"),
    ("plodine", "10", "5449000000286", "COCA COLA 2 L PET", "COCA COLA", 2000, "ml"),
    ("studenac", "10", "5449000000286", "COCA COLA 2 l", "COCA COLA", 2000, "ml"),
    ("kaufland", "10", "5449000000286", "Coca Cola 2 l PET", "Coca-Cola", 2000, "ml"),
    ("plodine", "11", "5000112602487", "COCA COLA 2L PET PROMO", "COCA COLA", 2000, "ml"),
    ("ribola", "11", "5000112602487", "COCA COLA 2l", None, 2000, "ml"),
    ("konzum", "12", "5449000133311", "GAZ PIĆE COCA COLA ZERO 2L", "COCA COLA", 2000, "ml"),
    ("spar", "12", "5449000133311", "GAZ.PIĆE COCA-COLA ZERO 2 L", "Coca-Cola", 2000, "ml"),
    ("lidl", "13", "5000112619324", "Coca Cola 5+1 gratis, 6x0,33l", "Coca-Cola", 1980, "ml"),
    ("kaufland", "13", "5000112619324", "Coca-Cola 6x0,33 l", "Coca-Cola", 1980, "ml"),
    # LEGO: ista linija, druga šifra = drugi set
    ("konzum", "14", "5702017400001", "LEGO MINECRAFT 21592", "LEGO", 1, "kom"),
    ("spar", "14", "5702017400001", "LEGO MINECRAFT PUSTINJSKI NAPAD 21592", "LEGO", 1, "kom"),
    ("tommy", "15", "5702017400002", "LEGO MINECRAFT 21181", "LEGO", 1, "kom"),
    # Dove Men Charcoal: jedan lanac ga skraćeno upiše; kratki „Dove gel za tuš" drugog EAN-a nije on
    ("konzum", "16", "8720181500001", "DOVE MEN GEL ZA TUŠIRANJE CHARCOAL CLAY 250 ML", "DOVE", 250, "ml"),
    ("spar", "16", "8720181500001", "DOVE MEN GEL 250 ML CHARCOAL CLAY", "DOVE", 250, "ml"),
    ("plodine", "16", "8720181500001", "GEL TUŠ DOVE 250ml", "DOVE", 250, "ml"),
    ("tommy", "17", "8720181500002", "DOVE GEL ZA TUŠ 250 ML", "DOVE", 250, "ml"),
    # Heineken 0,0 % nije obični Heineken; tuna 4×80 g nije 2×160 g
    ("konzum", "18", "8714800000001", "PIVO HEINEKEN 0,0% 0,33L LIMENKA", "HEINEKEN", 330, "ml"),
    ("spar", "18", "8714800000001", "Heineken 0,0% limenka 0,33l", "HEINEKEN", 330, "ml"),
    ("plodine", "18", "8714800000001", "PIVO HEINEKEN 330 ml 0,0 LIMENKA", "HEINEKEN", 330, "ml"),
    ("tommy", "19", "8714800000002", "0,33L HEINEKEN PIVO LIM", "HEINEKEN", 330, "ml"),
    ("konzum", "20", "8004030000001", "TUNA RIO MARE MASLINOVO ULJE 2*160G", "RIO MARE", 320, "g"),
    ("spar", "20", "8004030000001", "TUNA MASL.ULJE 2*160g RIO MARE", "RIO MARE", 320, "g"),
    ("tommy", "21", "8004030000002", "TUNA MASL.ULJE 4*80g RIO MARE", "RIO MARE", 320, "g"),
    # dodatni proizvodi da marke budu „prave marke" (≥3 proizvoda) i da riječi imaju težinu
    ("tommy", "x1", "3858892799999", "PAŠTETA GAVRILOVIĆ 100 g", "GAVRILOVIĆ", 100, "g"),
    ("tommy", "x2", "4023103199999", "KRPA VILEDA ACTIFIBRE", "VILEDA", 1, "kom"),
    ("tommy", "x3", "3600542299999", "GARNIER FRUCTIS ŠAMPON 400 ml", "GARNIER", 400, "ml"),
    ("tommy", "x4", "3850108099999", "DUKAT JOGURT 1 kg", "DUKAT", 1000, "g"),
    ("tommy", "x5", "8720181499999", "COCCOLINO SENSITIVE 1,05 L", "COCCOLINO", 1050, "ml"),
    ("tommy", "x6", "3850151899999", "BADEL PELINKOVAC 0,7 L", "BADEL", 700, "ml"),
    ("tommy", "x7", None, "KRASTAVAC", "NO BRAND", 1000, "g"),
    ("tommy", "x8", None, "KRASTAVAC SALATAR", "NO BRAND", 1000, "g"),
    ("tommy", "x9", None, "KRASTAVAC KISELI", "NO BRAND", 1000, "g"),
]

g = Grupiranje(P)
ZIMSKA, VILEDA_M, GARNIER_M, DUKAT, COCC = "3858892720011", "4023103111111", "3600542222222", "3850108033333", "8720181444444"


def grupa(lanac, naziv, marka, q, u, ean=None):
    return g.odredi(lanac, "t", ean, naziv, marka, q, u)[0]


SLUCAJEVI = [
    # --- EAN ---
    ("EAN bez vodećih nula", kljuc_eana("03858892720011"), "3858892720011"),
    ("interni kod (2…) nema grupu", kljuc_eana("2000042739072"), None),
    ("interni EAN-8 (2…) nema grupu", kljuc_eana("20487652"), None),
    ("pravi EAN-8", kljuc_eana("40084015"), "40084015"),
    # --- po nazivu (Roto bez EAN-a) ---
    ("Roto zimska salama → grupa", grupa("novi", "ZIMSKA SALAMA 300G GAVRILOVIĆ (10)", "GAVRILOVIĆ", 300, "g"), ZIMSKA),
    ("interni kod → po nazivu", grupa("novi", "ZIMSKA SALAMA 300G GAVRILOVIĆ (10)", "GAVRILOVIĆ", 300, "g", ean="2000042739072"), ZIMSKA),
    ("druga gramaža nije isti proizvod", grupa("novi", "ZIMSKA SALAMA 500G GAVRILOVIĆ", "GAVRILOVIĆ", 500, "g"), None),
    ("rukavice S nisu M", grupa("novi", "RUKAVICE VILEDA VEL.S -SENSITIVE", "VILEDA", 1, "kom"), None),
    ("rukavice M jesu M", grupa("novi", "RUKAVICE VILEDA VEL.M SENSITIVE", "VILEDA", 1, "kom"), VILEDA_M),
    ("deo za žene nije za muškarce", grupa("novi", "GARNIER DEO W MAGNESIUM ULTRA DRY 150mL", "GARNIER", 150, "ml"), None),
    ("deo za muškarce", grupa("novi", "DEO GARNIER MAGNESIUM MEN SPRAY 150 ML (6)", "GARNIER", 150, "ml"), GARNIER_M),
    ("mlijeko 2,8 % nije 3,2 %", grupa("novi", "MLIJEKO TRAJNO 2,8% 1L DUKAT", "DUKAT", 1000, "ml"), None),
    ("mlijeko 3,2 %", grupa("novi", "MLIJEKO TRAJNO 3,2% 1L DUKAT (12)", "DUKAT", 1000, "ml"), DUKAT),
    ("943 ml nije 925 ml", grupa("novi", "COCCOLINO KONC.BLUE BOOST 943mL", "COCCOLINO", 943, "ml"), None),
    ("bez marke nema spajanja", grupa("novi", "KRASTAVAC", "NO BRAND", 1000, "g"), None),
    ("bez gramaže nema spajanja", grupa("novi", "ZIMSKA SALAMA GAVRILOVIĆ", "GAVRILOVIĆ", None, None), None),
    # --- isti proizvod pod dva EAN-a ---
    ("Coca-Cola 2 l promo EAN → glavna grupa", g.odredi("plodine", "11", "5000112602487", "COCA COLA 2L PET PROMO", "COCA COLA", 2000, "ml")[0], "5449000000286"),
    ("Coca-Cola 2 l bez marke → glavna grupa", g.odredi("ribola", "11", "5000112602487", "COCA COLA 2l", None, 2000, "ml")[0], "5449000000286"),
    ("Coca-Cola Zero 2 l ostaje svoja", g.odredi("konzum", "12", "5449000133311", "GAZ PIĆE COCA COLA ZERO 2L", "COCA COLA", 2000, "ml")[0], "5449000133311"),
    ("višepak 6x0,33 l nije boca od 2 l", g.odredi("lidl", "13", "5000112619324", "Coca Cola 5+1 gratis, 6x0,33l", "Coca-Cola", 1980, "ml")[0], "5000112619324"),
    ("glavna grupa ostaje", g.odredi("konzum", "10", "5449000000286", "GAZ PIĆE COCA COLA 2L", "COCA COLA", 2000, "ml")[0], "5449000000286"),
    ("bez EAN-a → glavna grupa", grupa("novi", "COCA COLA 2L PET", "COCA COLA", 2000, "ml"), "5449000000286"),
    ("LEGO 21181 nije 21592", g.odredi("tommy", "15", "5702017400002", "LEGO MINECRAFT 21181", "LEGO", 1, "kom")[0], "5702017400002"),
    ("kratki Dove gel nije Dove Men Charcoal", g.odredi("tommy", "17", "8720181500002", "DOVE GEL ZA TUŠ 250 ML", "DOVE", 250, "ml")[0], "8720181500002"),
    ("obični Heineken nije 0,0 %", g.odredi("tommy", "19", "8714800000002", "0,33L HEINEKEN PIVO LIM", "HEINEKEN", 330, "ml")[0], "8714800000002"),
    ("tuna 4×80 g nije 2×160 g", g.odredi("tommy", "21", "8004030000002", "TUNA MASL.ULJE 4*80g RIO MARE", "RIO MARE", 320, "g")[0], "8004030000002"),
    # --- gramaža po većini lanaca ---
    ("lažnih 1000 g → 1 kom", g.odredi("konzum", "6", "5900000555555", "LUTKA BARBIE 9522", "MATTEL", 1000, "g")[1:], (1.0, "kom")),
    ("sir na vagu ostaje 1000 g", g.odredi("konzum", "7", "3850100666666", "SIR POLUTV SPORT 45% ZDENKA", "ZDENKA", 1000, "g")[1:], (1000, "g")),
    ("službeni podatak dm-a ostaje", g.odredi("dm", "8", "3337875777777", "La Roche-Posay Effa.gel čišć. lica", "LA ROCHE-POSAY", 300, "ml")[1:], (300, "ml")),
    ("„0,70\" bez jedinice → 700 ml", g.odredi("ribola", "9", "3850151888888", "TRAVARICA ŠIBENSKA 0,70", "BADEL", 699.97, "g")[1:], (700.0, "ml")),
    ("bez pakiranja → od drugih lanaca", g.odredi("studenac", "9", "3850151888888", "TRAVARICA ŠIBENSKA BADEL", "BADEL", None, None)[1:], (700.0, "ml")),
    ("potvrđeno nazivom ostaje", g.odredi("spar", "1", ZIMSKA, "ZIMSKA SALAMA GAVRILOVIĆ 300 g", "GAVRILOVIĆ", 300, "g")[1:], (300, "g")),
]

krivo = 0
for opis, dobiveno, ocekivano in SLUCAJEVI:
    if dobiveno != ocekivano:
        krivo += 1
        print(f"KRIVO: {opis}: dobiveno {dobiveno!r}, očekivano {ocekivano!r}")
print(f"{len(SLUCAJEVI) - krivo}/{len(SLUCAJEVI)} točno")
sys.exit(1 if krivo else 0)
