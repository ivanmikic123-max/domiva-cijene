"""Isti proizvod u različitim lancima → zajednička grupa, za usporedbu cijena na profilu proizvoda.

Grupa je EAN (bez vodećih nula). Isti proizvod pod više EAN-ova (uvozna ili promo boca, novi barkod,
Lidlov vlastiti EAN) i proizvod bez EAN-a (ili s internim kodom trgovine: GS1 prefiks 2, 02, 04 — svaki
lanac ih dijeli po svome) pridružuju se grupi samo kad im naziv, pakiranje, marka i cijena STROGO
odgovaraju. U sumnji grupe nema: krivo spojen proizvod je gori od nespojenog.

Kako se nazivi uspoređuju (Profil, _razlika):
- Grupa ima profil: koliki udio njezinih lanaca piše koju riječ. Riječ koju pišu svi lanci (honey,
  apple, zero, gitara) dio je proizvoda; riječ koju piše jedan od dvadeset lanaca (strano, black, coca)
  nije. Kratice istog lanca se broje uz punu riječ (BAR. = BARREL, SB = Single Barrel, JD = Jack Daniels).
- Dosljednost riječi, naučena iz svih EAN grupa: kad jedan lanac napiše „tennessee" ili „whiskey",
  drugi za isti EAN to rijetko napišu (opisna riječ, smije faliti); „honey", „zero", „gitara" pišu
  gotovo svi (razlikuju proizvod). Riječ koja fali kažnjava se koliko je dosljedna.
- Riječ koja odgovara jednom od ozbiljnih suparnika (proizvod „JD SB" i grupa Single Barrel) vrijedi
  punu kaznu: tad nije opisna nego razlikuje proizvod.
- Poklon-pakiranja (kutija, tin box, gift box, uz čaše, uz kriglu) imaju oznaku koja uvijek razlikuje.
- Spojene riječi se razdvajaju („DANIELGITARA" = daniel + gitara); skraćenica vrijedi samo kad ostatak
  nije riječ („BLACK" nije „BLACKBERRY").
- Tvrdi uvjeti: isto pakiranje, spol, višepak, bez alkohola, postoci i brojevi, šifre i oznake, boje,
  veličine, limenka/boca, marka, cijena (medijan) najviše 2–2,5× različita.
- Najbolji kandidat mora imati razliku ≤ PRAG_RAZLIKE i biti jasno bolji od drugog (RAZMAK_DO_DRUGOG).

Spajanje EAN grupa (_spoji_grupe): od najveće prema najmanjoj, svaka se grupa pripaja najboljoj VEĆOJ
(već spojenoj) grupi. Višepak („6x0,33 l", „5+1") nikad nije isto što i jedno pakiranje.

Gramaža: u EAN grupi glasaju svi lanci — gramaža koju potvrđuje naziv („500 g") vrijedi 3 glasa,
ostala 1. Proizvod čiju gramažu naziv ne potvrđuje (npr. Konzum bez jedinice → lažnih 1000 g, pivo
„0,33" bez jedinice → 330 g) preuzima gramažu većine.
"""
from __future__ import annotations

import collections
import math
import re
import statistics
import unicodedata

from pakiranje import kandidati_iz_naziva, komada_iz_naziva

# Pragovi (vidi test_grupiranje.py i opis gore)
PRAG_RAZLIKE = 0.5             # najveća razlika naziva za isti proizvod
RAZMAK_DO_DRUGOG = 0.3         # drugi najbolji kandidat mora biti barem toliko lošiji
RAZMAK_BEZ_EANA = 0.5          # isto za proizvod bez EAN-a (skriveni EAN: uz razmak 0,3–0,5 svaki četvrti krivo)
KAZNA_TUDJEG_BROJA = 1.0       # broj iz naziva (NAN 4) piše druga grupa, a ova nijedan
PRAG_SUPARNIKA = 0.6           # kandidat s manjom razlikom je ozbiljan suparnik (njegove riječi razlikuju)
GAMA = 2.0                     # riječ koju piše udio u lanaca grupe teži u ** GAMA (pola lanaca → ¼)
DOSLJEDNOST_NEPOZNATE = 0.7    # riječ za koju nema dovoljno primjera (rijetka riječ ili tipfeler)
KAZNA_BROJA = 0.3             # broj koji piše samo jedna strana (NAN 4 prema NAN HA)
MALI_PROFILI = 50_000          # profili grupa s jednim proizvodom u memoriji (50k: ~3,9 GB, ~5 min; 100k: ~5 GB)
DOSLJEDNOST_OZNAKE = 0.8       # najmanja težina poklon-oznake (kutija, čaše, krigla)
MIN_PRIMJERA = 20              # dosljednost riječi vrijedi od toliko usporedbi
OMJER_CIJENE_PROIZVODA = 2.5   # jedan lanac zna imati i dvostruku cijenu istog EAN-a (5 % slučajeva)
OMJER_CIJENE_GRUPA = 2.0       # medijani dviju grupa istog proizvoda: 99 % unutar 2,2×
TOLERANCIJA_PAKIRANJA = 0.01   # 925 ml ≠ 943 ml (nova formula); 0,33 l = 330 ml
LANCI_KARTONA = {"metro"}       # karton pod istim nazivom kao komad prodaje samo veleprodaja
PODMARKA_LANACA = 5            # podmarku (NUTELLA, KINDER) barem toliko lanaca upisuje kao cijelu marku
PODMARKA_UDIO = 0.2            # … i kao marka je upisana u barem toliko proizvoda koji je imaju u nazivu


def _bez_kvacica(t: str | None) -> str:
    t = unicodedata.normalize("NFD", t or "")
    t = "".join(c for c in t if not "\u0300" <= c <= "\u036f")
    return t.replace("đ", "d").replace("Đ", "D").lower()


_VEL = re.compile(r"\d+(?:[.,]\d+)?\s*(?:x|×|\*)?\s*\d*(?:[.,]\d+)?\s*"
                  r"(?:kgr|kg|grama|gr|g|dag|dkg|ltr|lit|lt|l|dl|cl|ml|kom|kos|komada|pcs|mm|cm|m)?\b")
_STOP = set("n ne nep a i s sa od za u na kom pak vp pet pvc lim kut brik staklo st bez x vak vac "
            "mix new novo novi akcija gratis promo cca kg g l ml".split())
_BEZ_MARKE = {"", "-", "no brand", "nobrand", "nema branda", "bez branda", "bez marke", "nema",
              "nepoznato", "ostalo", "razno", "generic", "x"}
_TVRTKA = re.compile(r"\b(d\.?\s?o\.?\s?o|d\.?\s?d|j\.?d\.?o\.?o|jdoo|gmbh|s\.?p\.?a|ltd|inc|ag|s\.?r\.?l|kft|"
                     r"b\.?\s?v|n\.?\s?v|s\.a\.?(?:s|m)?|sas|llc|plc|corp|jap|export|import|"
                     r"hbc|hrvatska|croatia|trgovina|trading|distribucija|grupa|group|company|international|obrt)\b")
_MUSKO = {"men", "man", "muski", "muska", "musko", "homme", "male", "for men", "boy", "boys"}
_ZENSKO = {"women", "woman", "w", "zenski", "zenska", "zensko", "lady", "ladies", "femme", "female", "girl", "girls"}

_PAPIR = re.compile(r"\b(bilje\w*|kajdan\w*|blok\w*|tek[aei]|pisank\w*|bloc\w*|notes\w*)")

# Isti pojam, drukčije napisan (whisky/whiskey/viski)
_SINONIMI = {"whiskey": "whisky", "wiskey": "whisky", "wisky": "whisky", "viski": "whisky", "visky": "whisky",
             "whiskies": "whisky", "guitar": "gitara"}
# Poklon-pakiranja: svaki lanac ih piše svojim riječima (LIM.KUT, KUTIJA, TINBOX, UPR TIN, GIFT BOX, POK.PAK.)
_OZ_KUT = re.compile(r"\b(?:kutij\w*|kut|tin\s?box|tin|gift\s?box|giftbox|gift|poklon\w*|pokl)\b|"
                     r"\bpokl?\W*pak\w*|\+\s*gb\b")
# Čaše uz proizvod: „+2 ČAŠE", „S ČAŠOM", „+1GLASS"; bez kvačica samo uz broj/+/s („+ CASA", „2 CASE").
# Oznaka nosi broj čaša: zzcasajedna ili zzcasavise (dvije i više) — „+ ČAŠA" nije „+ 2 ČAŠE".
_OZ_CASA_KV = re.compile(r"(?:(\d+)\s*)?(?<![a-z])(cas(?:a|e|i|u|om|ama)?|(?<=\d)ca|(?<=\d\s)ca)(?![a-z])")
_OZ_CASA = re.compile(r"(?:(\d+)\s*|(?:\+|&|\bs|\bsa|\bi)\s*)(casa|case|casu|cas)\b|\b(casom|casama)\b|(glass(?:es)?)\b")
_MNOZINA_CASA = {"case", "casama", "glasses"}


def _casa(m) -> str:
    broj = m.group(1)
    rijec = next(r for r in m.groups()[1:] if r)
    if broj:
        n = int(broj)
    else:
        n = 2 if rijec in _MNOZINA_CASA else 1
    return " zzcasajedna " if n <= 1 else " zzcasavise "
_OZ_KRIGLA = re.compile(r"\bkrigl\w*|\bsalic\w*|\bmug\b")


def tokeni(naziv: str) -> list[str]:
    """Riječi naziva redom, bez pakiranja, brojeva i šuma; poklon-pakiranja kao oznake zzkut/zzcasa/zzkrigla,
    „bez …" kao zzbez, gajbe i nosiljke kao zzamb."""
    n = _bez_kvacica(naziv)
    n = re.sub(r"^\W*(?:\*?ne\*|n-|-)", " ", n)
    n = re.sub(r"\bjuke\W*box\w*", " jukebox ", n)
    sirovo = (naziv or "").lower()
    if "čaš" in sirovo or re.search(r"\d\s*ča\b", sirovo):
        n = _OZ_CASA_KV.sub(_casa, n)
    n = _OZ_CASA.sub(_casa, n)
    n = _OZ_KRIGLA.sub(" zzkrigla ", n)
    n = _OZ_KUT.sub(" zzkut ", n)
    n = re.sub(r"\bb\.?\s?s\b", " zzbez secera ", n)   # „B.Š.", „BŠ" = bez šećera (ne „B&S")
    n = re.sub(r"\bbez\b", " zzbez ", n)         # bez sezama ≠ sa sezamom, bez šećera, bez kosti, bez plina
    n = re.sub(r"\b(?:nosiljk\w*|gajb\w*|ambalaz\w*)", " zzamb ", n)   # povratna gajba/nosiljka nije limenka piva
    n = _VEL.sub(" ", n)
    n = re.sub(r"[^a-z0-9]+", " ", n)
    out = []
    for t in n.split():
        t = _SINONIMI.get(t, t)
        if t not in _STOP and not t.isdigit() and len(t) >= 2:
            out.append(t)
    return out


def tokeni_marke(marka: str | None) -> list[str]:
    n = _bez_kvacica(marka).strip()
    if n in _BEZ_MARKE or "," in n or _TVRTKA.search(n):
        return []
    return [t for t in re.sub(r"[^a-z0-9]+", " ", n).split() if len(t) >= 2 and t not in _STOP]


def tokeni_tvrtke(marka: str | None) -> set[str]:
    """Riječi tvrtke upisane kao marka, bez pravnog oblika: „COCA-COLA HBC HRVATSKA D.O.O." → {coca, cola}."""
    n = _bez_kvacica(marka).strip()
    if not _TVRTKA.search(n):
        return set()
    return {t for t in re.sub(r"[^a-z0-9]+", " ", _TVRTKA.sub(" ", n)).split() if len(t) >= 2 and t not in _STOP}


_POSVOJNO = re.compile(r"([a-z]{3,})\s?['’`´]\s?s(?![a-z0-9])")   # JACK DANIEL'S, LAY`S, HELLMANN´S


def ostali_brojevi(naziv: str) -> frozenset:
    """Brojevi koji nisu pakiranje: postoci (mlijeko 2,8 % ≠ 3,2 %), broj slojeva, veličina, godina…"""
    n = _bez_kvacica(naziv)
    n = re.sub(r"\d+(?:[.,]\d+)?\s*(?:x|×|\*)\s*\d+(?:[.,]\d+)?\s*(?:kgr|kg|grama|gr|g|dag|dkg|ltr|lit|lt|l|dl|cl|ml)\b", " ", n)
    n = re.sub(r"(?<![\d.,])(\d{4,})l\b", r" \1 ", n)      # „SET 2103L" je šifra, ne 2103 litre
    n = re.sub(r"\d+(?:[.,]\d+)?\s*(?:kgr|kg|grama|gr|g|dag|dkg|ltr|lit|lt|l|dl|cl|ml|kom|kos|komada|pcs|wl|pr|pranja|tab|kaps)\b", " ", n)
    n = re.sub(r"\(\s*\d+\s*\)|\b\d+\s*/\s*1\b|-\d+/1-|\bpal\W*\d+|\b\d{5,}\b", " ", n)   # (24), 12/1, šifre
    n = re.sub(r"\d+\s*(?:x\s*)?(?=cas|ca\b|glass|krigl|salic|mug\b)", " ", n)   # „+1 ČAŠA": broj čaša je oznaka zzcasa
    out = set()
    for m in re.finditer(r"(?<!\d)(?<!\d[.,])(\d+(?:[.,]\d+)?)\s*(%)?", n):   # „ART.7423", „VEL.5", ne „0,5"
        v = m.group(1).replace(",", ".")
        if "." in v:
            v = v.rstrip("0").rstrip(".")
        out.add(v + ("%" if m.group(2) else ""))
    return frozenset(out)


_BOJE = {"bijel": "bijela", "bijela": "bijela", "bijeli": "bijela", "white": "bijela", "crn": "crna", "crna": "crna",
         "crni": "crna", "black": "crna", "crven": "crvena", "crvena": "crvena", "crveni": "crvena", "red": "crvena",
         "plav": "plava", "plava": "plava", "plavi": "plava", "blue": "plava", "zelen": "zelena", "zelena": "zelena",
         "zeleni": "zelena", "green": "zelena", "zut": "zuta", "zuta": "zuta", "zuti": "zuta", "yellow": "zuta",
         "bez": None, "roza": "roza", "pink": "roza", "ljubicast": "ljubicasta", "lila": "ljubicasta",
         "violet": "ljubicasta", "siv": "siva", "siva": "siva", "sivi": "siva", "grey": "siva", "gray": "siva",
         "smed": "smeda", "smeda": "smeda", "smedi": "smeda", "brown": "smeda", "naranc": "narancasta",
         "orange": "narancasta", "zlatn": "zlatna", "zlatna": "zlatna", "gold": "zlatna", "srebrn": "srebrna",
         "srebrna": "srebrna", "silver": "srebrna", "rose": "roza", "nero": "crna", "bianco": "bijela",
         "rosso": "crvena", "drap": "drap", "beige": "drap", "ambra": "drap", "roze": "roza", "rozi": "roza"}
for _k, _b in (("bijel", "bijela"), ("crn", "crna"), ("crven", "crvena"), ("plav", "plava"), ("zelen", "zelena"),
               ("zut", "zuta"), ("siv", "siva"), ("smed", "smeda"), ("narancast", "narancasta"),
               ("ljubicast", "ljubicasta"), ("zlatn", "zlatna"), ("srebrn", "srebrna")):
    for _n in ("", "a", "i", "e", "o", "u", "om", "oj", "ih", "im"):   # crne, bijele, narančaste, zlatnom
        _BOJE.setdefault(_k + _n, _b)
_VELICINA = re.compile(r"(?:\bvel\.?\s*|(?<![a-z0-9,'`´’])(?<!\d\.))(xxxl|xxl|xl|xs|xxs|s|m|l)(?![a-z0-9])(?!\.\s*[a-z])(?!\s*\d+[.,]\d)")   # „UZG.M", ne „DANIEL'S", „M.BIJELA", „M.DEO"


_SLOVA_RIJECI = set("isuxn")   # „i", „u", „s" su riječi, „x" je puta, „n" je „N-" ili „novo"


def _slova_tokeni(naziv: str) -> list[str]:
    n = re.sub(r"^\W*(?:\*?ne\*|n-|-)", " ", _bez_kvacica(naziv))
    n = re.sub(r"['`´’\"]", "", n)                # Z'BREGOV, Z"BREGOV, D'ARBO
    n = re.sub(r"%\s*m\.?\s?m\b\.?|\bm\.\s?m\.", " ", n)   # „36%m.m." = mliječna mast
    return re.sub(r"[^a-z0-9]+", " ", _VEL.sub(" ", n)).split()


def _je_slovo(t: list[str], i: int) -> bool:
    w = t[i]
    return len(w) == 1 and w.isalpha() and (w not in _SLOVA_RIJECI or w in "iu" and i == len(t) - 1)


def slova(naziv: str) -> frozenset:
    """Samostalna slova naziva, koja tokeni() izostavlja: bilježnica „K" ≠ „D", Loacker „D.N." ≠ „C.K."."""
    t = _slova_tokeni(naziv)
    return frozenset(t[i] for i in range(len(t)) if _je_slovo(t, i))


def slovo_objasnjeno(c: str, naziv: str, rijeci) -> bool:
    """Slovo c iz naziva je kratica riječi (na to slovo) iz drugog naziva ili otkinuto slovo (tipfeler „POWE R")."""
    if any(w[0] == c for w in rijeci):
        return True
    t = _slova_tokeni(naziv)
    return any(i > 0 and t[i - 1] + c in rijeci or i + 1 < len(t) and c + t[i + 1] in rijeci
               for i in range(len(t)) if t[i] == c and _je_slovo(t, i))


_ODJECA = re.compile(r"\b(?:rukav|ruk\b|majic|carap|hulahop|gac|hlac|potkosulj|pidzam|tajic|pelen|kecelj|papuc|cizm|tenisic|jakn|kupac)")


def boje(naziv: str) -> frozenset:
    """Boja u nazivu (salvete bež ≠ lila, marker crni ≠ plavi). „bež" se piše „bez" kad nema kvačica — preskače se."""
    return frozenset(b for t in re.sub(r"[^a-z]+", " ", _bez_kvacica(naziv)).split() if (b := _BOJE.get(t)))


def velicina(naziv: str) -> frozenset:
    """Veličina odjeće i rukavica: S, M, L, XL — samo kao zasebna oznaka, ne „0,5 L"."""
    n = _bez_kvacica(naziv)
    n = re.sub(r"(?<![/\d,])(?<!\d\.)\d+(?:[.,]\d+)?\s*(?:l|m|ml|cl|dl)\b", " ", n)   # 0,5 l, „ČOK.0,5 l", 2 m (ne „10/1 L")
    n = re.sub(r"%\s*m\.?\s?m\b\.?|\bm\.\s?m\.", " ", n)   # „36%m.m." = mliječna mast
    # „S" bez „VEL" je veličina samo kod odjeće i rukavica, inače ne: „TUNA S POVRĆEM", „JACK DANIEL S"
    odjeca = _ODJECA.search(n) is not None
    return frozenset(m.group(1) for m in _VELICINA.finditer(n) if m.group(1) != "s" or odjeca or m.group(0).startswith("vel"))


def kodovi(naziv: str) -> frozenset:
    """Šifre modela u nazivu (LEGO 21181, ukosnica 39196): broj od 5–6 znamenki kao zasebna riječ."""
    return frozenset(re.findall(r"(?<![\d.,/])\b(\d{5,6})\b(?![.,/]\d)", _bez_kvacica(naziv)))


_VISE = re.compile(r"\d\s*[x×*]\s*\d|\d\s*\+\s*\d(?!\d*\s*(?:cas|ca\b|glass))|\d\s*-?\s*pack\b|multipack|duopack")   # ne „0,7 + 2 ČAŠE"


def visepak(naziv: str) -> bool:
    """Višepak („6x0,33 l", „2*1,5 l", „5+1 gratis") nije isto što i jedno pakiranje (6 × 0,33 l ≈ 2 l)."""
    return bool(_VISE.search(_bez_kvacica(naziv)))


def komada_visepaka(naziv: str) -> int | None:
    """Broj komada u višepaku: „4*80g" → 4 (nije isto što i „2*160g"), „6x0,33 l" → 6."""
    m = re.search(r"(\d+)\s*[x×*]\s*\d", _bez_kvacica(naziv))
    return int(m.group(1)) if m else None


_NULA = re.compile(r"(?<![\d.,])0(?:[.,]0)?\s*%|(?<![\d.,])0[.,]0(?![\d.,]*\s*(?:l|ml|kg|g)\b)|bezalk|alko\w* ?free|alcohol ?free|alkoholfrei")


def bez_alkohola(naziv: str) -> bool:
    """Pivo „0,0 %" / bezalkoholno nije obično pivo (naziv običnog postotak često izostavi)."""
    return bool(_NULA.search(_bez_kvacica(naziv)))


_LIMENKA = re.compile(r"\b(lim|limenka|limenk\w*|can|dosa)\b")
_BOCA = re.compile(r"\b(pet|pvc|boca|bocica|staklo|st|nep|nepovr\w*|povr\w*|pov)\b")


_PET = re.compile(r"\b(pet|pvc|plastik\w*|plast)\b")
_STAKLO = re.compile(r"\b(staklo|staklen\w*|stakl|st|nep|nepovr\w*|povratn\w*|povr|pov|glass)\b")


def materijal(naziv: str) -> str:
    """'pet' / 'staklo' / '' — Jamnica 1 l u staklu nije Jamnica 1 l u PET boci."""
    n = re.sub(r"[^a-z0-9]+", " ", _bez_kvacica(naziv))
    pet, st = bool(_PET.search(n)), bool(_STAKLO.search(n))
    return "pet" if pet and not st else "staklo" if st and not pet else ""


def ambalaza(naziv: str) -> str:
    """'lim' / 'boca' / '' — pivo u limenci i u boci nisu isti proizvod."""
    n = re.sub(r"[^a-z0-9]+", " ", _bez_kvacica(naziv))
    return "lim" if _LIMENKA.search(n) else "boca" if _BOCA.search(n) else ""


def oznake(naziv: str) -> frozenset:
    """Oznake slovo+broj iz naziva: format A5 ≠ B5, Q10, model M6 (bez „x2" iz „2x3 l")."""
    n = _bez_kvacica(naziv)
    # „A4/K" (kockice) ≠ „A4/D" (točkice): slovo iza kose crte ide uz format
    return frozenset(a + ("/" + b if b else "") for a, b in
                     re.findall(r"(?<![a-z0-9])([a-wyz]\d{1,2})(?:\s*/\s*([a-z])(?![a-z0-9]))?(?![a-z0-9.,])", n))


def spol(naziv: str) -> str:
    r = set(re.sub(r"[^a-z0-9]+", " ", _bez_kvacica(naziv)).split())
    return ("m" if r & _MUSKO else "") + ("z" if r & _ZENSKO else "")


def ean14(ean) -> str | None:
    e = str(ean or "").strip()
    return e.zfill(14) if re.fullmatch(r"\d{8,14}", e) and e.strip("0") else None


def interni_kod(e14: str) -> bool:
    """GS1 ograničeni prefiksi: kodove dijeli svaka trgovina sama (vaga, vlastiti artikli)."""
    if e14.startswith("000000"):          # EAN-8
        return e14[6] in "02"
    return e14[1] == "2" or e14[1:3] in ("02", "04")


def kljuc_eana(ean) -> str | None:
    """Grupa iz EAN-a: bez vodećih nula (EAN-13 i isti GTIN-14 s nulom su isti broj); interni kodovi nemaju grupu."""
    e = ean14(ean)
    if e is None or interni_kod(e):
        return None
    return e.lstrip("0")


def potvrdjeno_nazivom(naziv: str, q, u) -> bool:
    if not q or not u:
        return False
    if u == "kom":
        k = komada_iz_naziva(naziv)
        return k is not None and abs(k - q) < 1e-6
    return any(c[1] == u and abs(c[0] - q) <= 0.02 * max(c[0], q) for c in kandidati_iz_naziva(naziv))


def isto_pakiranje(a, b) -> bool:
    """a, b = (q, u). Komadi točno; g i ml su isti broj (pivo „0,33" bez jedinice = 330 g)."""
    if not a or not b or not a[0] or not b[0]:
        return False
    if a[1] == "kom" or b[1] == "kom":
        return a[1] == b[1] and abs(a[0] - b[0]) < 1e-6
    return abs(a[0] - b[0]) <= TOLERANCIJA_PAKIRANJA * max(a[0], b[0])


def konsenzus(clanovi) -> tuple[tuple[float, str], int, int] | None:
    """((q, u), snaga, lanaca s potvrdom u nazivu) koje kaže većina: naziv-potvrđeni glas vrijedi 3,
    ostali 1; jedan lanac = jedan glas."""
    po_lancu = {}
    for x in clanovi:
        if x.q and x.u:
            st = po_lancu.get(x.l)
            if st is None or (x.jak and not st.jak):
                po_lancu[x.l] = x
    g = collections.Counter()
    jaki = collections.Counter()
    for x in po_lancu.values():
        g[(round(x.q, 1), x.u)] += 3 if x.jak else 1
        jaki[(round(x.q, 1), x.u)] += x.jak
    if not g:
        return None

    def bliski(kl):
        return [k for k in g if k[1] == kl[1] and abs(k[0] - kl[0]) <= 0.02 * max(k[0], kl[0])]
    naj = max(g, key=lambda kl: (sum(g[k] for k in bliski(kl)), g[kl], -kl[0]))
    return naj, sum(g[k] for k in bliski(naj)), sum(jaki[k] for k in bliski(naj))


def jedna_greska(a: str, b: str) -> bool:
    """a i b se razlikuju za jedno slovo: zamjena, umetanje, brisanje ili dva susjedna zamijenjena."""
    la, lb = len(a), len(b)
    if a == b or abs(la - lb) > 1:
        return a == b
    i = 0
    while i < la and i < lb and a[i] == b[i]:
        i += 1
    if la == lb:
        return a[i + 1:] == b[i + 1:] or (i + 1 < la and a[i] == b[i + 1] and a[i + 1] == b[i] and a[i + 2:] == b[i + 2:])
    return a[i + 1:] == b[i:] if la > lb else a[i:] == b[i + 1:]


class Proizvod:
    __slots__ = ("l", "k", "e", "n", "m", "q", "u", "c", "jak", "tn", "tm", "tb", "br", "nb", "sp", "bo", "ve",
                 "vp", "kd", "vk", "nu", "am", "mt", "oz", "sl", "dob")

    def __init__(self, lanac, k, ean, naziv, marka, q, u, cijena=None):
        self.l, self.k, self.n, self.m = lanac, k, naziv or "", marka or ""
        self.e = kljuc_eana(ean)
        self.q = float(q) if q else None
        self.u = u if self.q else None
        self.c = cijena if isinstance(cijena, (int, float)) and cijena > 1 else None
        self.jak = potvrdjeno_nazivom(self.n, self.q, self.u)
        self.tn = list(dict.fromkeys(tokeni(self.n)))   # riječi naziva redom
        self.tm = tokeni_marke(self.m)                  # riječi upisane marke
        self.tb = self.tn                               # riječi profila (Grupiranje._pripremi)
        self.br = set()                                 # prave marke (Grupiranje._pripremi)
        self.dob = frozenset()                          # dobavljač dopisan na kraj naziva (Grupiranje._pripremi)
        self.nb = frozenset(b for b in ostali_brojevi(self.n) if not self._pakiranje(b))
        self.sp = spol(self.n)
        self.bo = boje(self.n)
        self.sl = slova(self.n)
        self.ve = velicina(self.n)
        self.vp = visepak(self.n)
        self.kd = kodovi(self.n)
        self.vk = komada_visepaka(self.n)
        self.nu = bez_alkohola(self.n)
        self.am = ambalaza(self.n)
        self.mt = materijal(self.n)
        self.oz = oznake(self.n)


    def _pakiranje(self, b: str) -> bool:
        """Broj iz naziva koji je samo pakiranje bez jedinice („0.7 GITARA" za 700 ml) ili šum („0 7L")."""
        if b.endswith("%"):
            return False
        v = float(b)
        if v == 0:
            return True
        if not self.q:
            return False
        t = self.q * TOLERANCIJA_PAKIRANJA   # Branka: 0.7 uz 699,973 g
        return abs(v - self.q) <= t or self.u in ("ml", "g") and abs(v * 1000 - self.q) <= t


def sukob_brojeva(A, B) -> bool:
    """Brojevi iz naziva (popisi skupova) se ne slažu. Postoci (mlijeko 2,8 % ≠ 3,2 %) i ostali brojevi
    (slojevi, veličina, šifra) zasebno: Kauflandov „45%" uz Single Barrel ne smeta grupi u kojoj nitko ne
    piše postotak, a „VEL.5" se ne slaže s „VEL.3"."""
    for postotak in (True, False):
        a = [z for z in (frozenset(b for b in s if b.endswith("%") == postotak) for s in A) if z]
        b = [z for z in (frozenset(b for b in s if b.endswith("%") == postotak) for s in B) if z]
        if a and b and not any(x == y for x in a for y in b):
            return True
    return False


class Profil:
    """Kako lanci pišu jedan proizvod: EAN grupa, spojene grupe ili jedan proizvod bez EAN-a."""
    __slots__ = ("kljuc", "n", "lanci", "lanac", "po_lancu", "f", "clan", "sve", "p3", "ini", "ini_sve", "ini_inv", "br", "c", "pak",
                 "sp", "vp", "nu", "vk", "kd", "oz", "nb", "bo", "ve", "bo_sve", "ve_sve", "am", "mt", "sl", "trazi", "dob")


class Grupiranje:
    """Sagradi se iz svih proizvoda svih lanaca; odredi(...) daje (grupa, q, u) za jedan proizvod."""

    def __init__(self, redovi, naucene: dict | None = None):
        """redovi: (lanac, k, ean, naziv, marka, q, u[, cijena u centima]).
        naucene (za testove i provjere na dijelu podataka): {"df0", "marke", "dosl", "dosl_l", "posvojne", "marke_lanaca"}
        dopunjuju naučeno."""
        naucene = naucene or {}
        P = [Proizvod(*r) for r in redovi]
        self.N = max(1, len(P))
        self.df0 = collections.Counter(t for x in P for t in set(x.tn))
        self.df0.update(naucene.get("df0", {}))
        # Prava marka: riječ koja je marka u ≥3 proizvoda i barem u pola proizvoda koji je imaju u nazivu
        # („podravka" da, „krastavac" ne, iako ga neki lanac upiše kao marku)
        kao_marka = collections.Counter(t for x in P for t in set(x.tm))
        self.marke = {t for t, c in kao_marka.items()
                      if c >= 3 and len(t) >= 3 and c >= 0.5 * self.df0.get(t, 0)} | set(naucene.get("marke", ()))
        self.marke |= self._podmarke(P, kao_marka)
        lanci_marke = collections.defaultdict(set)
        for x in P:
            for t in x.tm:
                lanci_marke[t].add(x.l)
        self.marke_lanaca = {t: len(v) for t, v in lanci_marke.items()}
        for t, n in naucene.get("marke_lanaca", {}).items():
            self.marke_lanaca[t] = max(self.marke_lanaca.get(t, 0), n)
        # marke koje se pišu s posvojnim 's (JACK DANIEL'S, LAY'S): „DANIELS" u nazivu je ta marka, „MADIS" nije „madi";
        # apostrof mora pisati barem 2 lanca (Plodinina marka FRIENDS nije FRIEND'S)
        posvojno = collections.defaultdict(collections.Counter)
        for x in P:
            for s in (x.m, x.n):
                if "'" in s or "’" in s or "`" in s or "´" in s:
                    for t in _POSVOJNO.findall(s.lower()):
                        posvojno[_bez_kvacica(t)][x.l] += 1
        self.posvojne = {t for t, c in posvojno.items() if sum(c.values()) >= 3 and len(c) >= 2 and t in self.marke} \
            | set(naucene.get("posvojne", ()))
        self._naucene = naucene
        self._razdvojeno = {}
        for x in P:
            self._pripremi(x)
        self.df = collections.Counter(t for x in P for t in set(x.tb))
        self.grupe = collections.defaultdict(list)
        for x in P:
            if x.e:
                self.grupe[x.e].append(x)
        self.pak = {}
        for e, v in self.grupe.items():
            r = konsenzus(v)
            if r:
                self.pak[e] = r
        self.inv = collections.defaultdict(set)
        for e, v in self.grupe.items():
            for x in v:
                for t in x.tb:
                    self.inv[t].add(e)
        self.pref = collections.defaultdict(set)
        for t in self.df:
            if len(t) >= 4:
                self.pref[t[:4]].add(t)
        self._dosljednost()
        self._profili = {}
        self._mali = collections.OrderedDict()      # profili grupa s jednim proizvodom (LRU)
        self._pp = collections.OrderedDict()        # profili pojedinih proizvoda (LRU)
        self._korijen = {}
        self._clanovi = {}
        self.spoji = self._spoji_grupe()
        self._kartoni = self._nadji_kartone(P)

    # --- riječi ---
    def _razdvoji(self, t):
        """Spojene riječi („DANIELGITARA") → dvije poznate; inače riječ ostaje."""
        r = self._razdvojeno.get(t)
        if r is None:
            r = (t,)
            if len(t) >= 7 and t.isalpha() and self.df0.get(t, 0) <= 2:
                naj = None
                for i in range(3, len(t) - 2):
                    a, b = t[:i], t[i:]
                    m = min(self.df0.get(a, 0), self.df0.get(b, 0))
                    if m >= 10 and (naj is None or m > naj[0]):
                        naj = (m, a, b)
                if naj:
                    r = (naj[1], naj[2])
            self._razdvojeno[t] = r
        return r

    def _podmarke(self, P, kao_marka) -> set:
        """Podmarka (Nutella, Kinder, Orbit, Fanta): riječ koju barem PODMARKA_LANACA lanaca upisuje kao cijelu
        marku, a drugi je pišu samo u nazivu uz marku proizvođača (Ferrero, Wrigley, Coca-Cola), pa je kao marka
        upisana u manje od pola proizvoda s tom riječi i pravilo prave marke je ne vidi (Ivan 28.12.: ista Nutella
        u tri reda). Opisne riječi koje poneki lanac također upiše kao marku („PREMIUM", „POP", „ROYAL") u nazivima
        stoje uz mnogo različitih marki; podmarka uz drugu marku većinom stoji uz istu (barem pola takvih
        proizvoda) ili rijetko stoji uz ikoju (do 10 % proizvoda s tom riječi). Ta većinska marka je proizvođač
        podmarke (self.roditelj: kinder → ferrero)."""
        self.roditelj = {}
        cijela = collections.defaultdict(set)
        for x in P:
            if len(x.tm) == 1:
                cijela[x.tm[0]].add(x.l)
        kand = {t for t, lanci in cijela.items()
                if len(lanci) >= PODMARKA_LANACA and len(t) >= 3 and t not in self.marke
                and kao_marka[t] >= PODMARKA_UDIO * self.df0.get(t, 0)}
        if not kand:
            return set()
        uz_marku = collections.defaultdict(collections.Counter)
        s_markom = collections.Counter()
        for x in P:
            druge = self.marke.intersection(x.tm)
            if druge:
                for t in kand.intersection(x.tn).difference(x.tm):
                    s_markom[t] += 1
                    uz_marku[t].update(druge)
        out = set()
        for t in kand:
            prva = uz_marku[t].most_common(1)
            if prva and prva[0][1] >= 0.5 * s_markom[t]:
                out.add(t)
                self.roditelj[t] = prva[0][0]
            elif s_markom[t] <= 0.1 * self.df0.get(t, 0):
                out.add(t)
        return out

    def _pripremi(self, x: Proizvod):
        """Riječi profila i marka: upisana marka ulazi u riječi samo kad je naziv nema (distributer ne)."""
        tn = []
        for t in x.tn:
            tn.extend(self._razdvoji(t))
        x.tn = list(dict.fromkeys(tn))
        # Dobavljač dopisan na kraj naziva (Trgovina Krk: „WHISKY JACK DANIELS 1L COCA COLA" uz marku COCA-COLA HBC
        # HRVATSKA D.O.O.) kad naziv ispred njega ima drugu pravu marku: te riječi ostaju u nazivu (Ledo, PIK i
        # Encian su i marke), ali se proizvodu ne broje kao riječi koje grupa ne piše; „SOK 1L JAMNICA" uz
        # JAMNICA D.D. je obična marka (druge nema)
        dob = tokeni_tvrtke(x.m)
        if dob:
            k = 0
            while k < len(x.tn) and x.tn[-1 - k] in dob:
                k += 1
            if k and len(x.tn) - k >= 2 and any(t in self.marke and t not in dob and self.marke_lanaca.get(t, 0) >= 3
                                                for t in x.tn[:-k]):
                x.dob = frozenset(dob - set(x.tn[:-k]))
        # posvojni oblik marke: „DANIELS" je marka JACK DANIEL'S (riječ daniel)
        u_nazivu = {t for t in x.tn if t in self.marke} | {t[:-1] for t in x.tn if len(t) >= 5 and t[-1] == "s" and t[:-1] in self.posvojne}
        iz_marke = {t for t in x.tm if t in self.marke}
        x.br = u_nazivu | iz_marke
        # marka dijeli riječ s nazivom (Metro „J.DANIEL'S" + marka JACK DANIEL'S) → prava marka proizvoda;
        # marka bez veze s nazivom je distributer (COCA COLA za Jack Daniel's) i ne ulazi u riječi
        if not u_nazivu or set(x.tm) & set(x.tn):
            x.tb = x.tn + [t for t in x.tm if t in iz_marke and t not in x.tn]
        else:
            x.tb = x.tn

    def idf(self, t):
        return math.log(self.N / (1 + self.df.get(t, 0)))

    def _jednako(self, t, w):
        """Ista riječ ili skraćenica (≥ 4 slova): „čokol" = „čokolada", „podra" = „podravka" — ali ne kad je
        ostatak sam riječ („black" ≠ „blackberry")."""
        if t == w:
            return True
        if min(len(t), len(w)) < 4 or t[:2] == "zz" or w[:2] == "zz":
            return False
        kr, du = (t, w) if len(t) < len(w) else (w, t)
        if not du.startswith(kr):
            return False
        ost = du[len(kr):]
        return not (len(ost) >= 4 and self.df0.get(ost, 0) >= 5)

    def _slicno(self, t, w):
        """Kao _jednako, uz kratice od 3 slova („bar." = „barrel") i jedan tipfeler („gentelman")."""
        if t == w:
            return True
        if t[:2] == "zz" or w[:2] == "zz":
            return False
        kr, du = (t, w) if len(t) <= len(w) else (w, t)
        if len(kr) >= 3 and du.startswith(kr):
            ost = du[len(kr):]
            return not (len(ost) >= 4 and self.df0.get(ost, 0) >= 5)
        return len(kr) >= 5 and kr.isalpha() and du.isalpha() and jedna_greska(kr, du)

    def _slicni(self, t):
        if len(t) < 4:
            return {t}
        return {w for w in self.pref.get(t[:4], ()) if self._jednako(t, w)} | {t}

    def _dosljednost(self):
        """Za svaku riječ: kad je jedan lanac napiše, koliko je drugih lanaca za isti EAN također piše."""
        n = collections.Counter()
        k = collections.Counter()
        nl = collections.Counter()
        kl = collections.Counter()
        for v in self.grupe.values():
            po_lancu = {}
            for x in v:
                po_lancu.setdefault(x.l, set()).update(x.tb)
            if len(po_lancu) < 2:
                continue
            lanci = list(po_lancu.items())
            for i, (la, sa) in enumerate(lanci):
                drugi = [sb for j, (_, sb) in enumerate(lanci) if j != i][:8]   # do 8 drugih lanaca
                m = len(drugi)
                for t in sa:
                    ima = sum(1 for sb in drugi if t in sb or any(self._slicno(t, w) for w in sb))
                    n[t] += m
                    k[t] += ima
                    nl[(la, t)] += m
                    kl[(la, t)] += ima
        self.dosl = {t: k[t] / n[t] for t in n if n[t] >= MIN_PRIMJERA}
        self.dosl_l = {lt: kl[lt] / nl[lt] for lt in nl if nl[lt] >= MIN_PRIMJERA}
        self.dosl.update(self._naucene.get("dosl", {}))
        self.dosl_l.update(self._naucene.get("dosl_l", {}))

    def _tezina(self, t, lanac=None):
        """Koliko je riječ dosljedna (0 = šum lanca, 1 = uvijek je pišu svi): vlastita mjera lanca kad je ima."""
        c = self.dosl_l.get((lanac, t)) if lanac is not None else None
        if c is None:
            c = self.dosl.get(t, DOSLJEDNOST_NEPOZNATE)
        return max(c, DOSLJEDNOST_OZNAKE) if t[:2] == "zz" else c

    # --- profili ---
    def _profil_iz(self, clanovi, pak, kljuc=None) -> Profil:
        P = Profil()
        P.kljuc, P.pak = kljuc, pak
        po_lancu = {}
        for x in clanovi:
            po_lancu.setdefault(x.l, []).append(x)
        P.n = len(po_lancu)
        P.po_lancu = po_lancu
        P.lanci = frozenset(po_lancu)
        P.lanac = next(iter(po_lancu)) if P.n == 1 else None
        skupovi = []
        sve = set()
        ini = collections.defaultdict(set)
        samo_dob, prave = set(), set()
        for xs in po_lancu.values():
            s = set()
            for x in xs:
                s.update(x.tb)
                for t in x.tb:
                    (samo_dob if t in x.dob else prave).add(t)
                r = [t for t in x.tn if len(t) >= 3 and t.isalpha() and t[:2] != "zz"]
                for a, b in zip(r, r[1:]):
                    ini[a[0] + b[0]].update((a, b))
                for a, b, c in zip(r, r[1:], r[2:]):
                    ini[a[0] + b[0] + c[0]].update((a, b, c))
            skupovi.append(s)
            sve |= s
        # obitelji riječi: skraćenice i tipfeleri iste riječi unutar grupe broje se kao jedna riječ
        rep = {}
        glavne = []
        for t in sorted(sve, key=lambda t: (-len(t), t)):
            for w in glavne:
                if self._slicno(t, w):
                    rep[t] = w
                    break
            else:
                rep[t] = t
                glavne.append(t)
        clan = collections.defaultdict(set)
        for t, w in rep.items():
            clan[w].add(t)
        P.ini_sve = {kr: {rep[u] for u in us} for kr, us in ini.items()}
        P.ini = {kr: us for kr, us in P.ini_sve.items() if kr in sve}
        f = collections.Counter()
        for s in skupovi:
            pok = {rep[t] for t in s}
            for kr in s:
                if kr in P.ini:
                    pok |= P.ini[kr]                       # „SB" pokriva single i barrel
            for kr, us in P.ini.items():
                if rep[kr] not in pok and us <= pok:
                    pok.add(rep[kr])                       # „single barrel" pokriva „sb"
            f.update(pok)
        P.f = {w: c / P.n for w, c in f.items()}
        P.dob = {rep[t] for t in samo_dob} - {rep[t] for t in prave}   # riječi koje grupa piše samo kao dobavljača
        P.clan = clan
        P.sve = sve
        P.p3 = collections.defaultdict(list)
        for t in sve:
            if len(t) >= 3:
                P.p3[t[:3]].append(t)
        P.ini_inv = collections.defaultdict(set)
        for kr, us in P.ini_sve.items():
            for u in us:
                P.ini_inv[u].add(kr)
        fb = collections.Counter()
        for xs in po_lancu.values():
            b = set()
            for x in xs:
                b |= x.br
            fb.update(b)
        P.br = {t for t, c in fb.items() if c >= 0.3 * P.n} or set(fb)
        # cijena grupe: medijan najniže cijene po lancu, samo s pakiranjem većine (kad ga ima) — Metrov karton
        # (30 × 30 g po 22,88 €) pod EAN-om komada inače digne medijan dvočlane grupe na 11,74 € pa se grupa ne
        # spoji s istim komadom od 0,79 €
        def cijene(svi):
            return [min(c) for c in ([x.c for x in xs if x.c and (svi or x.q is None or isto_pakiranje((x.q, x.u), pak))]
                                     for xs in po_lancu.values()) if c]
        cij = (cijene(False) if pak else []) or cijene(True)
        P.c = statistics.median(cij) if cij else None
        prvi = [xs[0] for xs in po_lancu.values()]
        P.sp = collections.Counter(x.sp for x in prvi).most_common(1)[0][0]
        P.vp = sum(any(x.vp for x in xs) for xs in po_lancu.values()) >= 0.5 * P.n   # višepak po većini lanaca
        P.nu = any(x.nu for x in clanovi)
        P.vk = {x.vk for x in clanovi if x.vk}
        P.kd = [x.kd for x in clanovi if x.kd]
        P.oz = [x.oz for x in clanovi if x.oz]
        P.nb = [x.nb for x in clanovi if x.nb]
        bo = collections.Counter(b for xs in po_lancu.values() for b in set().union(*(x.bo for x in xs)))
        P.bo = frozenset(b for b, c in bo.items() if c >= 0.5 * P.n)
        ve = collections.Counter(v for xs in po_lancu.values() for v in set().union(*(x.ve for x in xs)))
        P.ve = frozenset(v for v, c in ve.items() if c >= 0.5 * P.n)
        P.am = {x.am for x in clanovi if x.am}
        P.bo_sve = frozenset().union(*(x.bo for x in clanovi))
        sl = collections.Counter(c for xs in po_lancu.values() for c in set().union(*(x.sl for x in xs)))
        prag = 1 if len(po_lancu) == 1 else max(2, math.ceil(0.5 * len(po_lancu)))
        P.sl = frozenset(c for c, k in sl.items() if k >= prag)   # slovo koje piše većina lanaca (pisanka B, bilježnica K)
        P.ve_sve = frozenset().union(*(x.ve for x in clanovi))
        mt = collections.Counter(m for xs in po_lancu.values() for m in {x.mt for x in xs if x.mt})
        P.mt = "pet" if mt["pet"] > mt["staklo"] else "staklo" if mt["staklo"] > mt["pet"] else ""
        # riječi za traženje kandidata: najrjeđe koje piše barem pola lanaca
        jezgra = [w for w, v in P.f.items() if v >= 0.5] or list(P.f)
        P.trazi = sorted(jezgra, key=lambda t: -self.idf(t))[:3]
        return P

    def _profil(self, h) -> Profil:
        """Profil spojene grupe (korijen h): svi proizvodi svih njezinih EAN-ova."""
        P = self._profili.get(h)
        if P is not None:
            return P
        P = self._mali.get(h)
        if P is not None:
            self._mali.move_to_end(h)
            return P
        clanovi = [x for e in self._clanovi.get(h, (h,)) for x in self.grupe[e]]
        pk = self.pak.get(h)
        P = self._profil_iz(clanovi, pk[0] if pk else None, h)
        if len(clanovi) > 1:
            self._profili[h] = P
        else:
            self._mali[h] = P
            if len(self._mali) > MALI_PROFILI:
                self._mali.popitem(last=False)
        return P

    def _profil_proizvoda(self, x: Proizvod) -> Profil:
        return self._profil_iz([x], (x.q, x.u) if x.q else None)

    def _profil_artikla(self, x: Proizvod) -> Profil:
        P = self._pp.get(id(x))
        if P is None:
            P = self._pp[id(x)] = self._profil_proizvoda(x)
            if len(self._pp) > MALI_PROFILI:
                self._pp.popitem(last=False)
        else:
            self._pp.move_to_end(id(x))
        return P

    def korijen(self, e):
        return self._korijen.get(e, e)

    # --- usporedba ---
    def _ima(self, B: Profil, A: Profil, w) -> bool:
        """Piše li profil B riječ w profila A (ili njezinu skraćenicu, tipfeler, kraticu)?"""
        for t in A.clan[w]:
            if t in B.sve:
                return True
            for v in B.p3.get(t[:3], ()):
                if self._slicno(t, v):
                    return True
            if t in B.ini_sve:
                return True                                # t = početna slova riječi iz B („sb")
        for kr in A.ini_inv.get(w, ()):
            if kr in B.sve:
                return True                                # B piše kraticu („SB") riječi iz A
        if B.sl and w[0] in B.sl and any(t in A.br for t in A.clan[w]):
            # početno slovo višerječne marke ispred njezine druge riječi: „J. DANIELS" = Jack Daniels, „J.WALKER" =
            # Johnnie Walker (A piše „w v", B slovo i v, a v je marka); „M&M'S PEANUT" nije Mars Peanut (peanut nije marka)
            for v in B.sve:
                us = A.ini_sve.get(w[0] + v[0], ())
                if w in us and any(u != w and self._slicno(v, u) for u in us) and any(self._jednako(v, b) for b in A.br):
                    return True
        if self.roditelj and any(self.roditelj.get(b) in A.clan[w] for b in B.br):
            return True                                    # proizvođač podmarke: tko piše KINDER, „piše" i FERRERO
        return False

    def _razlika(self, A: Profil, B: Profil, bf, nk, a_je_kandidat, suparnici=()) -> float:
        """Težina riječi profila A koje profil B ne piše. Riječ koju piše samo dio lanaca grupe A teži manje
        (udio ** GAMA); opisna riječ (niska dosljednost) teži malo; riječ koju piše ozbiljan suparnik teži 1."""
        d = 0.0
        lam = (A.n - 1) / (A.n + 1)
        ostalih = nk - (1 if a_je_kandidat else 0)
        for w, fa in A.f.items():
            if self._ima(B, A, w):
                continue
            if not a_je_kandidat and w in A.dob:
                # dobavljač dopisan na kraj naziva (Krk „… 1L COCA COLA"): ne broji se kad ga od ozbiljnih suparnika
                # pišu samo proizvodi druge marke (Coca-Cola); kad ga piše i proizvod iste marke (Palmolive „… AWT"), vrijedi
                pisu = [S for S in suparnici if self._ima(S, A, w)]
                if not any(S.br & (A.br - A.dob) for S in pisu):
                    continue
                suparnik = bool(pisu)
            else:
                suparnik = any(self._ima(S, A, w) for S in suparnici)
            if suparnik:
                r = 1.0
            else:
                r = self._tezina(w, A.lanac)
                if lam and ostalih >= 3:
                    # riječ koju u grupi pišu gotovo svi, a drugi kandidati iste marke ne, razlikuje proizvod
                    drugi = bf.get(w, 0) - (1 if a_je_kandidat else 0)
                    r = max(r, lam * fa * (1 - drugi / ostalih))
            d += fa ** GAMA * r
        return d

    def _spojivi(self, Q: Profil, C: Profil, cijena=True) -> bool:
        """Tvrdi uvjeti: spol, višepak, bez alkohola, brojevi, šifre, boje, veličine, ambalaža, marka, cijena."""
        if Q.sp != C.sp or Q.vp != C.vp or Q.nu != C.nu:
            return False
        if Q.vk and C.vk and not Q.vk & C.vk:
            return False   # 4 × 80 g nije 2 × 160 g
        if Q.kd and C.kd and not any(a & b for a in Q.kd for b in C.kd):
            return False   # druga šifra modela
        if Q.oz and C.oz and not any(a & b for a in Q.oz for b in C.oz):
            return False   # format A5 ≠ B5
        if sukob_brojeva(Q.nb, C.nb):
            return False
        if Q.bo and C.bo and Q.bo != C.bo or Q.ve and C.ve and Q.ve != C.ve:
            return False
        if Q.ve_sve and C.ve_sve and Q.ve_sve != C.ve_sve:
            return False   # rukavice M ≠ L (i kad grupa ne piše veličinu u pola lanaca)
        if Q.bo_sve and C.bo_sve and not Q.bo_sve & C.bo_sve:
            return False   # crni kruh ≠ bijeli
        if Q.am and C.am and not Q.am & C.am:
            return False   # limenka ≠ boca
        if Q.mt and C.mt and Q.mt != C.mt:
            return False   # staklo ≠ PET
        if Q.sl and C.sl and not Q.sl & C.sl:
            return False   # pisanka B ≠ D, bilježnica K ≠ D, vitamin C ≠ D
        if C.br:
            if not any(self._jednako(t, w) for t in Q.br for w in C.br):
                return False
        elif not any(t in C.sve for t in Q.br):
            return False
        if cijena and Q.c and C.c:
            omjer = OMJER_CIJENE_PROIZVODA if min(Q.n, C.n) == 1 else OMJER_CIJENE_GRUPA
            if max(Q.c, C.c) > omjer * min(Q.c, C.c):
                return False   # gitara-kutija od 52 € nije boca od 22 €
        return True

    def _isti_lanac(self, Q: Profil, C: Profil) -> bool:
        """Lanac koji ima proizvod i u Q i u C prodaje ih kao dva artikla. Smiju se spojiti samo ako su to dvije
        šifre istog proizvoda (stari i novi EAN, dva dobavljača), ne dva proizvoda (Pearl&Beauty ≠ Pearl&Beauty
        Black, Invisible ≠ Invisible NFS, sa sezamom ≠ bez sezama, VEL.3 ≠ VEL.5)."""
        for l in Q.lanci & C.lanci:
            for x in Q.po_lancu[l]:
                if not any(self._isti_artikl(x, y, Q, C, l) for y in C.po_lancu[l]):
                    return False
        return True

    def _isti_artikl(self, x: Proizvod, y: Proizvod, Q: Profil, C: Profil, l) -> bool:
        """Jesu li x (iz Q) i y (iz C), dva artikla lanca l, isti proizvod? Svaka riječ koju piše samo jedan od
        dva naziva mora biti slučajna (_objasnjeno)."""
        if sukob_brojeva([x.nb], [y.nb]):
            return False
        if self._druga_oznaka(x, y, Q, C, l, "bo") or self._druga_oznaka(x, y, Q, C, l, "ve"):
            return False     # dva artikla lanca: druga boja ili veličina (rukavice S/L, Double Effect / Violet)
        if x.mt != y.mt and (x.mt and y.mt or self._druga_oznaka(x, y, Q, C, l, "mt")
                             and x.c and y.c and max(x.c, y.c) > 1.1 * min(x.c, y.c)):
            return False     # staklene kuglice ≠ obične (cijena), Sunquick „PET" po istoj cijeni je isti
        if len(Q.po_lancu) == 1 and self._s_bojom(Q) != self._s_bojom(C):
            return False     # lanac ima artikl bez boje i artikl grupe koja piše boju: dvije boje (kukica siva/crna)
        sx, sy = x.sl, y.sl
        if sx and sy and sx != sy and any(not slovo_objasnjeno(c, a.n, set(b.tb))
                                          for a, b, sl in ((x, y, sx - sy), (y, x, sy - sx)) for c in sl):
            return False     # bilježnica K ≠ D, Loacker D.N. ≠ C.K. (ne „Z.P." prema „ZUB.PAS.", ni dm-ov „T")
        if set(x.tb) == set(y.tb):
            return True
        A, B = self._profil_artikla(x), self._profil_artikla(y)
        if not self._spojivi(A, B, cijena=False):
            return False
        for P, S, Pg, Sg in ((A, B, Q, C), (B, A, C, Q)):
            for w in P.f:
                if not self._ima(S, P, w) and not self._objasnjeno(P.clan[w], w, l, Pg, Sg):
                    return False
        return True

    @staticmethod
    def _druga_oznaka(x: Proizvod, y: Proizvod, Q: Profil, C: Profil, l, attr) -> bool:
        """x (iz Q) i y (iz C), artikli lanca l, razlikuju se u oznaci attr (boja, veličina, materijal) — osim kad
        grupa artikla bez oznake tu oznaku inače piše (lanac je samo izostavio: „BLU II" u grupi „BLUE II")."""
        ax, ay = getattr(x, attr), getattr(y, attr)
        if ax == ay:
            return False
        if ax and ay:
            return True
        a, Pa, Pb = (x, Q, C) if ax else (y, C, Q)
        v = getattr(a, attr)
        def pisu(P):
            ostali = [xs for m, xs in P.po_lancu.items() if m != l]
            return ostali, sum(1 for xs in ostali if any((getattr(z, attr) & v) if attr != "mt" else getattr(z, attr) == v for z in xs))
        ob, nb = pisu(Pb)
        if ob and nb >= max(1, len(ob) / 3):
            return False     # grupa artikla bez oznake ju inače piše: lanac ju je izostavio
        oa, na = pisu(Pa)
        return not (oa and na == 0 and nb == 0)   # oznaku ne piše nitko drugi: šum („HERBA L")

    @staticmethod
    def _s_bojom(P: Profil) -> bool:
        """Piše li boju barem pola lanaca grupe."""
        return sum(1 for xs in P.po_lancu.values() if any(x.bo for x in xs)) >= 0.5 * len(P.po_lancu)

    def _udio(self, G: Profil, oblici, l):
        """(udio, broj, od) lanaca grupe G bez lanca l koji pišu riječ u nekom od oblika; udio None kad G nema
        drugih lanaca."""
        ostali = [m for m in G.po_lancu if m != l]
        if not ostali:
            return None, 0, 0
        n = sum(1 for m in ostali
                if any(t == u or self._slicno(t, u) for x in G.po_lancu[m] for u in x.tb for t in oblici))
        return n / len(ostali), n, len(ostali)

    def _objasnjeno(self, oblici, w, l, Pg: Profil, Sg: Profil) -> bool:
        """Riječ w piše samo naziv lanca l iz grupe Pg, a ne njegov naziv iz grupe Sg. Je li to slučajno?"""
        sg, sn, _ = self._udio(Sg, oblici, l)
        if sg is not None and sg >= 0.3 and sn >= 2:
            return True                  # i drugi proizvod lanci opisuju tom riječju: lanac ju je samo izostavio
        pg, pn, pm = self._udio(Pg, oblici, l)
        if pg is not None and pg >= 0.3 and pn >= 2:
            if sg is not None:
                return sg >= pg / 3      # drugi je lanci pišu samo za ovaj proizvod: prava razlika (Black, NFS)
            if pm >= 5:
                return pg <= 0.7         # drugog proizvoda nema drugdje: riječ koju trećina lanaca izostavi (whisky)
        return self._tezina(w, l) < 0.5  # piše je samo ovaj lanac: šum (dobavljač „COCA", „AWT") ili prava razlika

    def _kandidati(self, Q: Profil, iskljuci=None, uvjet=None) -> list:
        # naziv od jedne riječi samo kad je ta riječ marka („Nutella, 400g"); „MLIJEKO 1L" ne
        if not Q.br or not Q.pak or len(Q.f) < 2 and not Q.br.issuperset(Q.f):
            return []
        eani = set()
        for w in Q.trazi:
            for t in Q.clan[w]:
                for v in self._slicni(t):
                    eani |= self.inv.get(v, set())
        out = []
        for h in {self.korijen(e) for e in eani}:
            if h == iskljuci or uvjet is not None and not uvjet(h):
                continue
            pk = self.pak.get(h)
            if not pk or not isto_pakiranje(Q.pak, pk[0]):
                continue
            C = self._profil(h)
            if self._spojivi(Q, C) and self._isti_lanac(Q, C):
                out.append(C)
        return out

    @staticmethod
    def _kazna_brojeva(Q: Profil, C: Profil) -> float:
        """Broj iz naziva (NAN 4, Pampers 5, 45 %) koji većina lanaca jedne strane piše, a druga ga nema: blaga
        kazna (različiti brojevi su tvrdi sukob u _spojivi)."""
        if any(a & b for a in Q.nb for b in C.nb):
            return 0.0
        k = 0.0
        for P in (Q, C):
            if P.nb and sum(1 for xs in P.po_lancu.values() if any(x.nb for x in xs)) >= 0.5 * P.n:
                k += KAZNA_BROJA
        return k

    def _najbolji(self, Q: Profil, kandidati, cilj=None, razmak=RAZMAK_DO_DRUGOG, bez_eana=False) -> Profil | None:
        """Kandidat čiji se naziv ne razlikuje od Q-ovog više od PRAG_RAZLIKE i jasno (razmak) je bolji od drugog.
        cilj(h): smije li se Q pripojiti grupi h; ostali kandidati su samo suparnici (manja grupa koja bolje
        odgovara znači da Q nije ta veća grupa). bez_eana: Q je jedan proizvod bez EAN-a (strože)."""
        if not kandidati:
            return None
        tudji = bez_eana and Q.nb and any(a & b for C in kandidati for a in Q.nb for b in C.nb)
        bf = collections.Counter(w for C in kandidati for w in C.f)
        nk = len(kandidati)
        prema_q = [self._razlika(C, Q, bf, nk, True) for C in kandidati]   # što kandidat piše, a Q ne
        ozbiljni = [C for C, d in zip(kandidati, prema_q) if d <= PRAG_SUPARNIKA]
        rez = []
        for C, d in zip(kandidati, prema_q):
            if d <= PRAG_RAZLIKE + razmak:
                d += self._razlika(Q, C, bf, nk, False, [S for S in ozbiljni if S is not C])
                if bez_eana:
                    d += self._kazna_brojeva(Q, C)
                if tudji and not C.nb:
                    d += KAZNA_TUDJEG_BROJA   # „NAN 4": grupa NAN 4 postoji, NAN HA nema broja
            rez.append((d, C.kljuc, C))
        rez.sort(key=lambda r: (r[0], r[1]))
        if cilj is None:
            d, _, B = rez[0]
        else:
            B = next((r for r in rez if cilj(r[1])), None)
            if B is None:
                return None
            d, _, B = B
        if d > PRAG_RAZLIKE:
            return None
        for d2, _, S in rez:
            if S is B:
                continue
            if d2 >= d + razmak:
                break
            if (cilj is not None and not cilj(S.kljuc) and S.n <= B.n and self._spojivi(S, B) and self._isti_lanac(S, B)
                    and self._najbolji(S, [B]) is B):
                continue   # manja grupa koja i sama pripada B-u (boso i Lidl: ista boca): nije suparnik
            return None
        return B

    def po_nazivu(self, x: Proizvod) -> str | None:
        """Grupa (korijen) kojoj naziv proizvoda bez EAN-a strogo odgovara, inače None."""
        Q = self._profil_proizvoda(x)
        kand = [C for C in self._kandidati(Q) if C.lanci - {x.l}]   # barem jedan drugi lanac
        C = self._najbolji(Q, kand, razmak=RAZMAK_BEZ_EANA, bez_eana=True)
        return C.kljuc if C is not None else None

    def _spoji_grupe(self) -> dict:
        """Isti proizvod pod više EAN-ova: od najveće grupe prema najmanjoj, svaka se pripaja najboljoj već
        obrađenoj VEĆOJ grupi (grupa jednog lanca samo grupi više lanaca). Vraća {EAN: krajnja grupa}."""
        lanaca = {e: len({x.l for x in v}) for e, v in self.grupe.items()}
        red = sorted(self.grupe, key=lambda e: (-lanaca[e], e))
        rang = {e: i for i, e in enumerate(red)}
        n_klastera = dict(lanaca)
        for e in red:
            if e not in self.pak:
                continue
            Q = self._profil(e)
            n = lanaca[e]

            def veca(h, e=e, n=n):
                return rang[h] < rang[e] and (n_klastera[h] > n if n == 1 else n_klastera[h] >= n)
            C = self._najbolji(Q, self._kandidati(Q, iskljuci=e), cilj=veca)
            if C is None:
                continue
            h = C.kljuc
            spojene = self._clanovi.pop(e, [e])
            for g in spojene:
                self._korijen[g] = h
            self._clanovi.setdefault(h, [h]).extend(spojene)
            for c in (self._profili, self._mali):
                c.pop(h, None)
                c.pop(e, None)
            n_klastera[h] = len({x.l for g in self._clanovi[h] for x in self.grupe[g]})
        return dict(self._korijen)

    @staticmethod
    def _ispravi(x, kons, potvrdjenih) -> bool:
        """Smije li gramaža proizvoda postati gramaža većine? Samo kad je očito kriva ili je nema:
        službeni podatak lanca (dm: 300 ml) zna biti točniji od zastarjelih naziva drugih lanaca."""
        cq, cu = kons
        if x.q is None:
            if cu == "ml" and _PAPIR.search(_bez_kvacica(x.n)):
                return False   # „BILJEŽNICA A5 52L" = 52 lista, ne 52 litre
            # lanac je ne daje → od drugih lanaca; g/ml samo kad je neki lanac ima u nazivu
            return cu == "kom" or potvrdjenih >= 1
        if x.q == 1000 and x.u == "g" and cu == "kom":
            return True   # cijena = jedinična cijena → lažnih 1000 g za komadnu robu (Konzum neprehrana);
                          # sir i šunka na vagu ostaju 1000 g jer im je cijena po kg
        if {x.u, cu} == {"g", "ml"} and abs(x.q - cq) <= TOLERANCIJA_PAKIRANJA * max(x.q, cq):
            return True   # „0,70" bez jedinice: 699,9 g → 700 ml
        return False

    def _nadji_kartone(self, P) -> dict:
        """Karton istog artikla pod istim nazivom (Metro: „0,33L PIPI LIM NARANČADA" 1,14 € i 27,30 € = 24 komada):
        {(lanac, k) kartona: EAN komada}. Karton ide u red komada, gdje se vidi cijena komada (jeftiniji artikl lanca).
        Samo veleprodaja (LANCI_KARTONA), s markom i kad je cijena višekratnik cijene komada (do 3 %: karton ima
        popust, „400G ZEBRANO ZAGORSKI MLINCI" 3,69 € i 26,50 € = 8 × 3,31 €). Metro piše veličinu u nazivu, pa je
        skuplji artikl istog naziva karton; u ostalim lancima je drugi proizvod (Spar: „LEGO DVORAC HOGWARTS" 5 € i
        199,99 €, odjeća, rasprodaja 0,10 €)."""
        po = collections.defaultdict(list)
        for x in P:
            if x.e and x.c and x.br and x.l in LANCI_KARTONA:
                po[(x.l, " ".join((x.n or "").upper().split()), x.q, x.u)].append(x)
        out = {}
        for v in po.values():
            if len(v) < 2:
                continue
            v.sort(key=lambda x: x.c)
            kom = v[0]
            for x in v[1:]:
                r = x.c / kom.c
                if x.e != kom.e and r >= 3 and abs(r - round(r)) <= 0.03 * r:
                    out[(x.l, x.k)] = kom.e
        return out

    def odredi(self, lanac, k, ean, naziv, marka, q, u, cijena=None):
        """(grupa ili None, q, u) — q/u ispravljeni prema većini lanaca kad ih naziv ne potvrđuje."""
        x = Proizvod(lanac, k, ean, naziv, marka, q, u, cijena)
        self._pripremi(x)
        kom = self._kartoni.get((lanac, k))
        if kom is not None:
            return self.spoji.get(kom, kom), q, u    # karton u redu komada
        if x.e:
            pk = self.pak.get(x.e)
            g = self.spoji.get(x.e, x.e)
            if pk and not x.jak and pk[1] >= 3 and self._ispravi(x, pk[0], pk[2]):
                return g, pk[0][0], pk[0][1]
            return g, q, u
        return self.po_nazivu(x), q, u
