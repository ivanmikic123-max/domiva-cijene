"""Provjera uparivanja proizvoda sa sastojcima na stvarnim nazivima iz cjenika (prosinac 2026.).

Pokretanje:  python3 pomocnica/test_pravila_uparivanja.py
Prolazi cijeli upari() iz posalji_cijene.py (sa snimkom aliasa sa servera u test_aliasi.json),
bez mreže i bez prave baze. Očekivano None = proizvod ne smije dobiti sastojak.
"""
import gzip
import json
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import posalji_cijene as pc  # noqa: E402

# (naziv proizvoda, kategorija lanca ili None, očekivani kod sastojka ili None)
SLUCAJEVI = [
    # prave namirnice ostaju
    ("JABUKA ZLATNI DELIŠES 1 kg", None, "jabuka"),
    ("KRUMPIR ZA PEČENJE 2 kg", None, "krumpir"),
    ("VRHNJE ZA KUHANJE 200 ml ČAŠA", None, "zaprsko_vrhnje"),
    ("BRAŠNO GLATKO T-550 1 kg PODRAVKA", None, "brasno_glatko"),
    ("BRAŠNO TIP 00 1 kg", None, "brasno_glatko"),
    ("SOL MORSKA KRUPNA 1 kg SOLANA PAG", None, "sol_krupna"),
    ("RAMSTEK JUNEĆI SUHO ODLEŽANI kg", None, "junetina_ramstek"),
    ("ČOKOLADA ZA KUHANJE 200 g DORINA", None, "cokolada_za_kuhanje"),
    ("BADEM JEZGRA 200 G FARMERS SNACK", None, "badem"),
    ("RAJČICA CHERRY SNACK 250 g", None, "rajcica_cherry"),
    ("SJEMENKE SUNCOKRETA 50 g", "Sjemenke", "suncokretove_sjemenke"),
    # prosinac 2026.: popis za kupnju
    ("SMOKVA SUHA PREMIUM PERFECT DAY 400 G", None, None),
    ("MARELICA SUHA 300 grama", None, None),
    ("PEČENICA DALM NAR 100g MAP PIVAC", None, None),
    ("DAGNJE DIMLJ.U ULJU BEK 100 g", None, None),
    ("Kozice u hrskavom tijestu SK1", None, None),
    ("DAGNJE 300 g", None, "dagnje"),
    ("INĆUNI U ULJU 50 g", None, "incuni"),
    ("KUMIN MLJEVENI 15 g KOTANYI", None, "kumin"),
    ("GRAH S KOBASICOM 400g CARNEX", None, None),
    ("ORAH INDIJSKI 100G", None, None),
    ("NAR.SPAR VEGGIE TOAST 80 g", None, None),
    ("HREN 345 g PODRAVKA", None, "ren"),
    ("ZAČIN KUMIN MLJEV.KOTANYI 15g", None, "kumin"),
    ("SP.FK ŠPAGETI CARBONARA 450 g", None, None),
    ("PATKA ZVECKA MOJA PRVA KNJIGA", None, None),
    ("KBio.Brašno od lana 300g", None, None),
    ("Hipp bio teletina s rižom i mrkvom 190 g", None, None),
    ("SVINJSKA KOLJENICA I DINSTANI KISELI KUPUS", None, None),
    ("KLC.Špageti sa sirom i vrhnjem 59 g", None, None),
    ("FANT ZA LAZANJE 70g", None, None),
    ("GRAH SA DIM SVINJ REBRICAMA 300G GAVRILOVIĆ", None, None),
    ("N-KRUMPIR LIČKI 2.5KG", None, "krumpir"),
    ("DODATAK JELIMA S POVRĆEM 500g SPICE CHEF", None, "vegeta"),
    # prosinac 2026.: novi sastojci za izbor u obrascu recepta
    ("RUM DOMAĆI 0,5L", None, "rum"),
    ("RUM BACARDI CARTA BLANCA 0,7 L", None, "rum"),
    ("Malibu Rum cola mix 5% 250ml LIM", None, None),
    ("RUM CREAM BUMBU 0.7 l", None, None),
    ("RUM KOKOS 100g DRAŽEJE CASALI", None, None),
    ("RUM AROM.ŠEĆ.10 g DR.OETKER", None, None),
    ("MAK MLJEVENI 200 g ULTRA", None, "mak"),
    ("MAK ZRNO 200g ŠAFRAM", None, "mak"),
    ("MAK NADJEV 200 g ŠAFRAM", None, None),
    ("MAK GIBANICA 430 g MLINAR", None, None),
    ("Croco kreker sam i mak 400 g", None, None),
    ("PINJOLI 80 g NATURA", None, "pinjoli"),
    ("PIŠKOTE 400g MARSLI", None, "piskote"),
    ("ČVARCI 250 g DOMAĆI", None, "cvarci"),
    ("NAMAZ OD ČVARAKA 200 G MESO-RAD", None, None),
    ("ZAČIN KARDAMOM KOTANYI 33 g", None, "kardamom"),
    ("HEDONA ML.ČOKOLADA S KARDAMOMOM 100g", None, None),
    ("MLIJEKO KONDENZIRANO ZASLAĐENO 397g", None, "kondenzirano_mlijeko"),
    ("KISELA REPA 660G", None, "kisela_repa"),
    ("TELEĆA JETRA", None, "teleca_jetra"),
    ("LIKER MARASCHINO 0,7L MARASKA", None, "maraschino"),
    ("VINO PROŠEK HEKTOROVIĆ 0,5L", None, "prosek"),
    # tjestenina / kruh bez glutena nisu obična tjestenina / kruh
    ("Druid Tjestenina Penne bez glutena 400g", None, "tjestenina_bez_glutena"),
    ("ŠPAGETI BEZ GLUTENA 500 g BARILLA", None, "tjestenina_bez_glutena"),
    ("PENNE RIGATE 500 g BARILLA", None, "penne"),
    # nije hrana
    ("ČAŠA ZA BIJELO VINO 295 ml 6/1", None, None),
    ("VRELKO ZA BIJELO VINO 10 g", None, None),
    ("POSIPAČ ZA ŠEĆER U PRAHU", None, None),
    ("PALETTE ICC G3 TAMNA ČOKOLADA", None, None),
    ("BRAŠNO PŠENIČNO KRMNO 25 kg", None, None),
    ("KOBASICA ZA PSE GOLDEN DOG 500 g", None, None),
    ("SJEME KUKURUZ ŠEĆERAC 100 g", None, None),
    ("MLINAC ZA PAPAR ILI SOL CRNI 14X5CM", None, None),
    # druga vrsta proizvoda
    ("JABUKA NEKTAR 1 l", None, None),
    ("CAPPY NARANČA NEKTAR 50%", None, None),
    ("FANTA NARANČA 2X2 l PET GAZIRANI SOK", None, None),
    ("KRUMPIR ŠTAPIĆI PAPR. 85 g LOR", None, None),
    ("FLIPS CLIPSY 25g KISELO VRHNJE", None, None),
    ("KEKS CRICH TAMNA ČOKOLADA 250 g", None, None),
    ("PRALINE TAMNA ČOKOLADA 200 g", None, None),
    ("SAVIJAČA TAMNA ČOKOLADA I VIŠNJA 500 g LEDO", None, None),
    ("MASLAC OD PISTACIJA 200 g", None, None),
    ("BANANA CHIPS 100 g", None, None),
    ("SNACK MARELICA-JOGURT 30 g FRUTABELA", None, None),
    ("MASLINOVO ULJE 0,1 L S AROMOM LIMUNA", None, None),
    # prerađeno meso
    ("VRATINA DIMLJENA U OVITKU 1/2 VAK", None, None),
    ("PEČENI SVINJSKI VRAT", None, None),
    # brašno: nije glatko
    ("BRAŠNO CRNO T-1100 1 kg PODRAVKA", None, None),
    ("BRAŠNO GRAHAM 1 kg PODRAVKA", None, None),
    ("BRAŠNO POLUBIJELO T-850 1 kg", None, None),
    ("BRAŠNO KUKURUZN 1 kg PODRAVKA", None, "kukuruzno_brasno"),
    # pripada užem ili prerađenom sastojku
    ("SIR SVJEŽI KREM 100 g VIVIS", None, "sir_krem"),
    ("RAJČICA PASIR 400 g STAKLO PODRAVKA", None, "pasirana_rajcica"),
    ("RAJČICA KONC. 190 g PODRAVKA", None, "koncentrat_rajcice"),
    ("RAJČICA SJECKANA 390 g PODRAVKA", None, "rajcica_u_kockama"),
    ("PAPRIKA SLATKA MLJEVENA 100 g ŠAFRAM", None, "crvena_paprika_zacin"),
    ("Aleva crvena ljuta mlj. paprika 100g", None, "ljuta_paprika"),
    ("7G KOTANYI PERŠIN", None, "persin_susen"),
    ("ŠAMPINJONI REZANI 400 G PODRAVKA LIMENKA", None, "gljive_konzerva"),
    ("ŠPINAT 400 g LEDO", "Smrznuto povrće", "spinat_smrznuti"),
    ("LEDOLETTA SIR ŠPINAT 800 g", "Smrznuto", None),
    ("PAPRIKA SLATKA 400 g VEGETA MAESTRO", None, "crvena_paprika_zacin"),
    ("PEČENA PAPRIKA 680 g", None, None),
    ("ANANAS SUŠENI KOLUTI 120 g", None, None),
    ("DORINA ČOK EXTRA MLIJEKO 220G", None, None),
    ("KRUMPIR KOCKA ZAMRZNUTA 2,5 kg", None, None),
    # mlijeko po postotku masti (recepti traže punomasno 3,2 %)
    ("MLIJEKO TRAJNO 3,8% 1 L LAGANO JUTRO DUKAT", None, "mlijeko_punomasno"),
    ("MLIJEKO TRAJNO 2,8% 1 L", None, "mlijeko_trajno_28"),
    ("MLIJEKO 0,5% MM 1L TRAJNO DUKAT", None, "mlijeko_obrano"),
    ("MLIJEKO ALPSKO 3,5% BEZ LAKTOZE 1 L", None, "mlijeko_bez_laktoze"),
    # čokolada za kuhanje: obična tamna da, s dodacima / okusom / druga vrsta ne (Torta od lješnjaka, 26.12.)
    ("ČOKOLADA TAMNA S LJEŠNJACIMA 100g", None, None),
    ("TAMNA ČOKOLADA S DUMBIROM 100g", None, None),
    ("KRAŠ ČOKOLADA ZA KUHANJE 200g RUM", None, None),
    ("VRUĆA ČOKOLADA SPECIAL M TAMNA 200 g", None, None),
    ("Toblerone čokolada tamna 100 g", None, None),
    ("Nippon Čokolada tamna s rižom200g", None, None),
    ("TAMNA ČOKOLADA 72% KAKAO 100g", None, "cokolada_za_kuhanje"),
    ("Schogetten čokolada tamna 100 g", None, "cokolada_za_kuhanje"),
    ("ČOKOLADA ZA KUHANJE 43% 200g", None, "cokolada_za_kuhanje"),
    ("ČOKOLADA ANIDOR TAM.NARAN.85 g", None, None),
    ("Tamna čokolada s mentom", None, None),
    ("Mozart kugle tamna čokolada", None, None),
    ("USKRSNJA JAJA TAMNA COKOLADA 150 G WITOR'S", None, None),
    ("TOPLA COKOLADA TAMNA 250 G FRANCK", None, None),
    ("COKOLADA ZA KUHANJE MLIJECNA 150 G DR.OETKER", None, "cokolada_mlijecna"),
    ("COKOLADA TAMNA COKOLADA RIZA 26 G DORINA", None, None),
    ("COKOLADA ZA KUHANJE 200 G DORINA", None, "cokolada_za_kuhanje"),
    # maslac: igračka, kozmetika, tost, kokice, kikiriki-maslac, light
    ("EPIC SQUISH Maslac", None, None),
    ("Maslac za usne SK10", None, None),
    ("CHIO KUKURUZ MASLAC 80g", None, None),
    ("TOAST MASLAC S-BUDGET 500 g", None, None),
    ("Go On proteinski maslac kikir.karam.350g", None, None),
    ("MASLAC LIGHT 250g PRESIDENT", None, None),
    ("MASLAC BAVARSKI 250g", None, "maslac"),
    ("MASLAC S MORSKOM SOLI 250g PRESIDENT", None, "maslac"),
    # najjeftiniji u cijeloj Hrvatskoj (cijena jela): krivi proizvodi pod istim imenom
    ("JAJA STIROPOR 60mm 10/1", None, None),
    ("JAJA DE ZL/BIJ MIX FI 4x6 cm12/1 SE", None, None),
    ("SVJEŽA JAJA M 10/1", None, "jaja"),
    ("JAJA DEKO FI 2x4.5 cm 9/1 SET SORT", None, None),
    ("KAKAO CHOCOMILK 200g", None, None),
    ("ŠAMPINJONI KOMADI PETELJKE 2550 g GIANA 6/1", None, None),
    # pregled svih 508 recepata na live (26.12. navečer): krivi proizvodi …
    ("WHISKAS SM JANJETINA 300G", None, None),
    ("FELIX SENSATIONS LOSOS I Pastrva 4X85g", None, None),
    ("HOBOTNICA DEK.ZA AUTO 20 CM", None, None),
    ("SADNICA JABUKA BAGGY", None, None),
    ("JUICY BOROVNICA 0.195 (12)", None, None),
    ("JANA JAGODA-GUAVA 0.5 (6) RAVNI ČEP", None, None),
    ("TARTUFI I VRGANJI 130 g ZIGAN", None, None),
    ("PAPRIKA PEPPADEW LJUTA ZUTA RINFUZO 3 KG", None, None),
    ("LAYS LJUTA PAPRIKA 60G", None, None),
    ("PAŠTE HAME 100 g DIMLJENI LOSOS", None, None),
    ("ZELENA SALATA SA RAJČICOM 1 kg TK", None, None),
    ("KLC.Korijandar u zrnu 15g", None, None),
    ("KFav.Aceto Balsamico krema Bianco 250ml", None, None),
    ("LIKER AMARO ZARA MARASKA 1 l", None, None),
    ("RUM MALIBU 0.7L", None, None),
    ("MOTO KAKAO 576 g", "KEKSI PUNJENI", None),
    ("KAVA INSTANT 3U1 170 g (10*17g) VREĆICA MOKATE", None, None),
    ("BAKALAR ORLY KONZUM", None, None),
    ("CHIO TORTILLA ORIGINAL 110g", None, None),
    ("SIR SVJEŽI 200 g ZRNATI VLASAC", None, "sir_svjezi"),   # sir, ne svježi vlasac
    ("VRGANJI SPECIAL DESPAR 20 g", None, None),          # sušeni, a naziv to ne kaže
    ("BOSILJAK 10G KONZUM", None, None),
    ("ZAČ.VLASAC SJEC.S-BUDG. 12,5 g", None, None),
    ("PERSIN LIST BOC.10 G PLODINE", None, None),
    ("LIKER BOROVNICHKA ELEGANCE 0.7 MARASKA (6)", None, None),
    ("VLASAC 30 g", None, "vlasac"),
    ("ZAČ.PAPRIKA SLAT.VEG.POD.200 g", None, "crvena_paprika_zacin"),   # mljevena → začin, ne svježa paprika
    ("RAJČICA SITNO SJEC. 400 g COOP", None, None),
    ("BOSILJAK 30 g", None, "bosiljak"),
    ("MAZURAN 5 G PLODINE", None, "mazuran_svjezi"),      # svježi se ne prodaje
    ("ŠAMPINJONI 500 g", None, "gljive_sampinjoni"),
    # … i pravi proizvodi koji ostaju (Felix kečap, Chio pistacije, Dr. Oetker DEK, istarske lazanjice…)
    ("RAVIOLI AURELIA KOZJI SIR/MAS.250 G NASE KLASJE", None, "ravioli"),
    ("KLC.Bosiljak usitnjeni 10g", None, "bosiljak_susen"),
    ("NARANČA ZA SOKOVNIK", None, "naranca"),
    ("JABUKA ZELENA 2 kg VOĆARNA STUDENAC", None, "jabuka_zelena"),
    ("NEKTARINA 1 KG", None, "nektarina"),
    ("KETCHUP MINI FELIX 20 g PAGO", None, "kecap"),
    ("PISTACIJA CHIO 125 g", None, "pistacije"),
    ("TAGLIATELLE NO 5 ISTARSKE LAZANJICE 500 G KLARA MARIC", None, "tagliatelle"),
    ("BADEM LISTIĆI DEK 100g DR OETKER", None, "badem"),
    ("256ML TABASCO SALSA PICANTE", None, "tabasco"),
    ("PAPRIKA LJUTA 100 g PODRA", None, "ljuta_paprika"),
    ("INSTANT KAVA NESCAFE CLASSIC 200 g", None, "instant_kava"),
    ("SET ZA SOL I PAPAR 10.5 cm HOME CRNI", None, None),
    ("PAPAR CRNI MLJEVENI 50g", None, "papar_crni"),
    ("KOZLOVIĆ MUŠKAT MOMJANSKI 0.5 (12)", None, None),
    ("DB ptica Exq. sjemenke suncokreta 1 kg", None, None),
    ("ŠAMPINJONI U PANKO PANADI 4kg", None, None),
    ("ŠAMPINJONI 400 g", None, "gljive_sampinjoni"),
    ("JUNEĆI GULAŠ SA NOKLICAMA kg", None, None),
    ("PUDING 175g ČOKOLADA SA ŠLAGOM ULTRA", None, None),
    ("LJEŠNJAK ČOKOLINO 1 kg PODRAVKA (4)", None, None),
    ("LJEŠNJAK JEZGRA 100 g", None, "lesnjak"),
    ("ORAH KOKOSOV", None, None),
    ("ORAH JEZGRA 200 g", None, "orah"),
    ("ECOVER LIMUN 24 TAB", None, None),
    ("RADENSKA LIMUN 1,5 (6)", None, None),
    ("PAGO JABUKA 100% 0,2STAKLO 12/1", None, None),
    ("JABUKA ZLATNI DELIŠES 0,75 kg", None, "jabuka"),
    ("KAKAO LUMPI VREĆICA 350g", None, None),
    ("KAKAO PRAH 100 g", None, "kakao"),
    ("JOGURT JOGOBELLA ZOTT 150", None, None),
    ("JOGURT 2,8% 1 kg", None, "jogurt"),
]


def main():
    aliasi = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_aliasi.json")))
    pc.ispis = lambda *a: None
    db = sqlite3.connect(":memory:", isolation_level=None)
    db.execute("CREATE TABLE proizvodi (lanac TEXT, k TEXT, meta TEXT, PRIMARY KEY (lanac, k))")
    db.execute("CREATE TABLE mapirano (lanac TEXT, k TEXT, PRIMARY KEY (lanac, k))")
    for i, (naziv, kat, _) in enumerate(SLUCAJEVI):
        db.execute("INSERT INTO proizvodi VALUES ('t', ?, ?)",
                   (str(i), json.dumps([None, naziv, None, None, None, kat], ensure_ascii=False)))
    ops = []

    class Srv:
        def zahtjev(self, korak, gzip_tijelo=None, **_):
            if korak == "aliasi":
                return {"aliasi": aliasi}
            ops.extend(json.loads(r) for r in gzip.decompress(gzip_tijelo).decode().split("\n") if r)
            return {"novih": 0}

    pc.upari(db, Srv(), [])
    dobiveno = {int(o["k"]): (o["s"] if o["c"] >= 0.85 else None) for o in ops}  # „pregled" se ne koristi
    krivo = 0
    for i, (naziv, _, ocekivano) in enumerate(SLUCAJEVI):
        d = dobiveno.get(i)
        if d != ocekivano:
            krivo += 1
            print(f"KRIVO  {naziv!r}: dobiveno {d}, očekivano {ocekivano}")
    print(f"{len(SLUCAJEVI) - krivo}/{len(SLUCAJEVI)} točno")
    sys.exit(1 if krivo else 0)


if __name__ == "__main__":
    main()
