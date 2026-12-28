"""Testovi za pakiranje.py — stvarni nazivi i podaci iz cjenika 22.12.2026. Pokretanje: python3 pomocnica/test_pakiranje.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pakiranje import faktor_cijene, pakiranje  # noqa: E402

# (naziv, upisana količina, upisana jedinica, cijena €, cijena po jedinici €) → očekivano
SLUCAJEVI = [
    # Kaufland/Tommy: količina u kg/l uz „kom"
    (("KLC Kava instant Mocca 200g", 0.2, "kom", 3.99, 19.95), (200, "g")),
    (("Bodul ex. dj. maslinovo ulje 1 l", 1, "kom", 7.19, 7.19), (1000, "ml")),
    (("Jana Ledeni čaj mango 1,5 L PET", 1.542, "kom", 1.75, 1.1), (1500, "ml")),
    # Lidl/Kaufland: jaja bez broja u nazivu, cijena po jedinici = cijena jednog jajeta (bilo 9,7 kg; 27.12.2026.)
    (("Svježa jaja M", 0.59, None, 1.85, 0.19), (10, "kom")),
    (("Jaja iz podnog uzgoja, razred M", 1.044, None, 4.39, 0.24), (18, "kom")),
    (("Jaja iz podnog uzgoja XXL, razred L", 1.02, None, 2.79, 0.19), (15, "kom")),
    (("Jaja iz slobodnog uzgoja, raz. vel.", 0.65, None, 3.19, 0.32), (10, "kom")),
    (('BIO "Perfa Najsretnija jaja"', 0.39, None, 2.79, 0.47), (6, "kom")),
    (("KLC.NMNP Svj. jaja iz pod.uzg.M Omega 10", 0.58, "kom", 3.49, 0.35), (10, "kom")),
    (("Oregon Jaja iz kaveznog uzgoja", 1.9, None, 4.49, 4.49), (1900, "g")),   # cijena = cijena po jedinici
    (("JAJE ČOKOLADNO ROCHER FLAME EGGS T3x20", None, None, 10.49, 2.47), (4247, "g")),   # nije jaje (čokolada)
    (("HARMONI USK.SALV.SAR.JAJA 33X33/20 3 SL", None, "kom", 1.06, 0.05), (None, None)),   # uskrsne salvete
    (("BATAK-ZAB. I DIO LEĐ A RINFUZA", None, "kg", 3.09, 0.49, "PILETINA KOMADI", "studenac"), (1000, "g")),   # bilo 6,3 kg
    (("PASKA SKUTA RINFUZO PASKA SIRANA", None, "kg", 12.99, 18.56, None, "plodine"), (700, "g")),   # komad 0,7 kg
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
    # 27.12.2026.: ocijeđena masa kao druga masa u nazivu, potvrđena cijenom po kg
    (("FEFERONI LJUTI 620G/OC.MASA 300G (6) VITAMINKA", None, "kom", 2.79, 9.3), (300, "g")),
    (("MASLINE ZELENE OTKOŠT 330g/160 g POD", None, None, 3.19, 19.94), (160, "g")),
    # raspon mase → sredina; pelene: masa djeteta, ne pakiranja
    (("ORADA 330-500G, OČIŠĆENA", None, "kg", 12.59, 12.59), (415, "g")),
    (("Mowi Losos filet ca. 0,8-1,4 kg, svježi", 1.0, "kg", 12.49, 12.49), (1100, "g")),
    (("PELENE MINI 3-6kg 24kom", None, None, 3.59, 3.59), (24, "kom")),
    # riba nema litre („2L", „C4 l" su klase veličine)
    (("LUBIN (BRANCIN) 2L SVJ.", 1.0, "kg", 12.39, 12.39), (1000, "g")),
    (("LIGNJA PATAGONIKA C4 l", None, None, 8.79, 8.79), (1000, "g")),
    (("LIGNJA PAT. C4 l OČIŠĆENA 1 kg N.O.M.900 g", None, None, 16.99, 16.99), (1000, "g")),
    # višepakiranja: Metroov karton, „4+1", „DUO"; 11,3 × nije višepak nego kriva cijena po kg
    (("1,0L JANA VODA PET", None, "l", 5.1, 0.85, None, "metro"), (6000, "ml")),
    (("0,5L JANA VODA PET", None, "l", 0.8, 1.6, None, "metro"), (500, "ml")),
    (("340G GIANA KUKURUZ ŠEĆERAC", None, "kg", 14.10, 3.46, None, "metro"), (4080, "g")),
    # Metroova paleta / karton > 60 komada (27.12.2026.): bila je cijena palete uz količinu jedne boce
    (("1,5L JAMNICA VODA GAZ PET", None, "l", 438.38, 0.58, None, "metro"), (756000, "ml")),
    (("20G KINDER SURPRISE ORG", None, "kg", 117.81, 81.81, None, "metro"), (1440, "g")),
    (("96G MILKA IGRAČKA", None, "kg", 1119.0, 145.7, None, "metro"), (7680, "g")),
    # ~1000 × i ~100 × je kriva jedinica cijene po kg (po g, po 100 g), ne paleta; drugi lanci nemaju palete
    (("0,12G KOTANYI ŠAFRAN", None, "kg", 2.06, 17.17, None, "metro"), (0.12, "g")),
    (("1,5L JAMNICA VODA GAZ PET", None, "l", 438.38, 0.58, None, "konzum"), (1500, "ml")),
    (("PRAŠAK ZA PECIVO 4+1 GRAT. FINETA 10 g", None, "kom", 0.40, 10.0), (40, "g")),
    (("ŠAMPON SCHAUMA ZA MUŠK 400ml DUO", None, None, 5.49, 6.86), (800, "ml")),
    (("KUMIN CIJELI 46G STAKLO KOTANYI", None, "kom", 1.19, 2.29), (46, "g")),
    # „4/1" uz povrće = 4 kg, osim kad cijena po kg kaže drugo
    (("LUK LJUBIČASTI 4/1", None, None, 1.29, 2.58), (500, "g")),
    (("BRAŠNO PŠENIČNO T-550 GLATKO 50/1 PODRAVKA", None, "kom", 48.99, 1.96), (50000, "g")),
    # „3x55ml" nije 55 komada; „9-15kg 11/1" uz pelene je 11 komada
    (("Denkmit WC gel Fruty-Trio 3x55ml+koš T", None, None, 1.15, 0.38), (165, "ml")),
    (("Pampers Pelene Splashers 4-5 9-15kg 11/1", None, "kom", 7.89, 0.72), (11, "kom")),
    (("PELENE DJEČJE DC AIR DRY MAXI 4 (7-18KG) 60kom", None, None, 10.8, 10.8), (60, "kom")),
    # godine djeteta, masa djeteta uz broj komada i mjere nisu masa pakiranja (27.12.)
    (("ÈETK. KIDS 3-8 g SOFT", None, "kom", 0.59, 0.59), (None, None)),
    (("KOSTIM 4-14g NINJA", None, None, 20.99, 20.99), (None, None)),
    (("PAMPERS PREMIUM CARE 4-8KG 68KOM", None, "kom", 15.99, 15.99), (68, "kom")),
    (("POPLUN 200x200-400g", None, None, 19.99, 19.99), (400, "g")),
    # krmivo i žitarice u vreći: „N/1" = vreća od N kg (27.12.)
    (("PŠENIČNO KRMNO BRAŠNO 30/1 (PAL810)", 30, "kom", 0.25, 0.25, None, "trgocentar"), (30000, "g")),
    (("MEKINJE 30/1 - PŠ.KRMNO BRAŠNO", None, "kg", 0.28, 0.28, "ZEMLJA", "studenac"), (30000, "g")),
    (("STOČNO BRAŠNO 35/1 PODRAVSKI MLIN", None, "kom", 7.03, 0.2, None, "studenac"), (35000, "g")),
    (("PŠENICA SJEMENSKA ANICA 25/1", None, "kg", 0.54, 0.54, None, "trgocentar"), (25000, "g")),
    (("BRAŠNO KRMNO FARINA PŠEN. GRANOLIO 30 kg", None, "kom", 0.33, 11.0, None, "studenac"), (30000, "g")),
    (("JAJA SVJEŽA 30/1 KLASA A", 30, "kom", 4.99, 0.17, None, "konzum"), (30, "kom")),
]


# (naziv, lanac, pakiranje, jedinica, cijena €, cijena po jedinici €, jedinica iz cjenika) → faktor cijene
FAKTORI = [
    # Konzum GASTRO: cijena po kg; jaja po komadu (21 jaje bilo je 0,42 €)
    (("JAJA K PLUS M 10/1 GASTRO", "konzum", 10, "kom", 0.14, 0.14, None), 10),
    (("MASLAC 250g GASTRO", "konzum", 250, "g", 9.82, 9.82, "kg"), 0.25),
    (("MASLAC 250g GASTRO", "spar", 250, "g", 9.82, 9.82, "kg"), 1),
    (("JAJA SVJEŽA 30/1 KLASA A, RAZRED S", "jadranka_trgovina", 30, "kom", 0.12, 1.71, "kom"), 30),
    (("KUHINJA JAJA M 10/1", "ktc", 10, "kom", 1.11, 0.11, "kom"), 1),
    (("JAJA U JAJU 12/1 4B", "konzum", 12, "kom", 0.01, 0.01, None), 1),
    # promjenjiva masa i prodaja na vagu
    (("Panceta, cca. 350g", "lidl", 350, "g", 11.90, 11.90, None), 0.35),
    (("Panceta, cca. 350g", "lidl", 350, "g", 6.82, 19.49, None), 1),
    (("ORADA 330-500G, OČIŠĆENA", "metro", 415, "g", 12.59, 12.59, "kg"), 0.415),
    (("ĆEVAPČIĆI SVJEŽI 30g RFS PIK", "ktc", 30, "g", 7.99, 7.99, "kg"), 0.03),
    (("KOBASICA PARIŠKA (1300 g) kg GAVRILOVIĆ", "ntl", 1300, "g", 10.99, 10.99, "kg"), 1.3),
    (("Pata Negra Pršut cca 7kg", "kaufland", 7000, "g", 299.99, 299.99, "kg"), 1),
    (("VINO TENUTA ROCCA 0,75 L", "spar", 750, "ml", 9.99, 9.99, "l"), 1),
    (("PELENE MINI 3-6kg 24kom", "eurospin", 24, "kom", 3.59, 3.59, None), 1),
    # velika kocka uz jedinicu kg/l; malo pakiranje i višepak ostaju
    (("ŠUNKA ZA PIZZU 3,6 KG T!", "tommy", 3600, "g", 3.99, 3.99, "kg"), 3.6),
    (("MAJONEZA DELIKATES 260 gr", "trgovina-krk", 260, "g", 3.99, 3.99, "kg"), 1),
    (("PIVO PAN RADLER LIMUN 4*0,5 l", "studenac", 2000, "ml", 5.69, 5.69, "l"), 1),
    (("VINO GRAŠEVINA 1L * 12/1 KG Zelina", "trgovina-krk", 12000, "ml", 3.09, 3.09, "kg"), 12),
    (("BETONTON SIVI 5L", "trgocentar", 5000, "ml", 38.49, 38.49, "l"), 1),
    # jedinica kom = cijena komada; raspon u godinama; pakiranje ispod 10 g (27.12.)
    (("S&S. Šalica cca. 350 ml, plava", "kaufland", 350, "ml", 1.29, 1.29, "kom"), 1),
    (("SIR SVJEŽI POLUMASNI RFS. 5 kg VINDIJA", "stridon", 5000, "g", 28.51, 28.51, "kom"), 1),
    (("KOSTIM 4-14g NINJA", "konzum", 9, "g", 20.99, 20.99, None), 1),
    (("CCA1,5G KETTYLE JUN.RIBEYE SMR", "metro", 1.5, "g", 62.49, 62.49, "kg"), 1),
    (("ĆEVAPČIĆI SVJEŽI 30g RFS PIK", "ktc", 30, "g", 7.99, 7.99, "kg"), 0.03),
    (("Panceta, cca. 350g", "lidl", 350, "g", 11.9, 11.9, None), 0.35),
    # bez jedinice: samo lanci koji je nikad ne daju, i iznad 100 g
    (("NOSAČ ZIDNI ZA TV 22-55 KG-1026, ZGLOBNI, KINGMOUNT", "trgocentar", 38500, "g", 21.99, 21.99, None), 1),
    (("PLOSKA 9.5x2x13.5cm RF cca.230ml", "konzum", 230, "ml", 3.0, 3.0, None), 1),
    (("Vrgorački pršut rezani cca 100 gr", "zabac", 100, "g", 2.69, 2.69, None), 1),
    (("Vrgoračka buđola narezana cca 250 gr", "zabac", 250, "g", 25.99, 25.99, None), 0.25),
    (("SIR GOUDA BLOK CCA. 3,2 kg BAYERNLAND", "stanic", 3200, "g", 6.49, 6.49, None), 3.2),
    # krmivo, žitarice i brašno u vreći (5–60 kg): cijena po kg upisana kao cijena vreće (27.12.)
    (("BRAŠNO KRMNO FARINA PŠEN. GRANOLIO 30 kg", "studenac", 30000, "g", 0.33, 11.0, "kom"), 30),
    (("BRAŠNO KRMNO KUKURUZČAKOVEČKI M. 40 kg", "studenac", 40000, "g", 0.40, 0.40, "kom"), 40),
    (("KUKURUZ 25KG, TSH", "trgocentar", 25000, "g", 0.50, 0.50, None), 25),
    (("KUKURUZ ZRNO 25 kg", "studenac", 25000, "g", 0.52, 0.02, "kom"), 25),
    (("STOČNO BRAŠNO 25 KG ČAK. MLIN", "trgocentar", 25000, "g", 0.19, 0.19, "kg"), 25),
    (("MEKINJE 30/1 - PŠ.KRMNO BRAŠNO", "studenac", 30000, "g", 0.28, 0.28, "kg"), 30),
    (("BRAŠNO PŠENIČNO KRMNO 25 kg ČAKOV", "trgovina-krk", 25000, "g", 7.19, 0.29, "kg"), 1),
    (("STOČNO BRAŠNO 35/1 PODRAVSKI MLIN", "studenac", 35000, "g", 7.03, 0.2, "kom"), 1),
    (("STOČNA SOL 25 KG MORSKA KRUPNA , SOLANA PAG", "trgocentar", 25000, "g", 2.25, 2.25, None), 1),
    (("VREČA PP BEZ RUBA 50KG", "trgocentar", 50000, "g", 0.29, 0.29, "kom"), 1),
    (("VAGA POTEZNA DIGITALNA DO 50kg", "studenac", 50000, "g", 0.5, 0.5, "kom"), 1),
    (("BRAŠNO T-550 GLATKO 5 kg", "trgocentar", 5000, "g", 1.2, 1.2, "kg"), 5),
    (("BRAŠNO T-550 GLATKO 5 kg", "konzum", 5000, "g", 3.99, 0.80, "kg"), 1),
]


def main():
    greske = 0
    for ulaz, ocekivano in FAKTORI:
        dobiveno = faktor_cijene(*ulaz)
        if abs(dobiveno - ocekivano) > 1e-6:
            greske += 1
            print(f"KRIVO (faktor): {ulaz[0]} ({ulaz[1]}) → {dobiveno}, očekivano {ocekivano}")
    for ulaz, ocekivano in SLUCAJEVI:
        dobiveno = pakiranje(*ulaz)
        if ocekivano[0] is None:
            ok = dobiveno == (None, None)
        else:
            ok = dobiveno[1] == ocekivano[1] and dobiveno[0] is not None and abs(dobiveno[0] - ocekivano[0]) <= 0.01 * ocekivano[0]
        if not ok:
            greske += 1
            print(f"KRIVO: {ulaz[0]} → {dobiveno}, očekivano {ocekivano}")
    print(f"{len(SLUCAJEVI) + len(FAKTORI) - greske}/{len(SLUCAJEVI) + len(FAKTORI)} točno")
    return 1 if greske else 0


if __name__ == "__main__":
    sys.exit(main())
