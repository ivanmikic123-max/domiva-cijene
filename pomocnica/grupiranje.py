"""Isti proizvod u različitim lancima → zajednička grupa, za usporedbu cijena na profilu proizvoda.

Grupa je EAN (bez vodećih nula). Proizvod bez EAN-a, ili s internim kodom trgovine (GS1 prefiks 2,
02, 04 — svaki lanac ih dijeli po svome), dobiva grupu samo kad mu naziv STROGO odgovara proizvodu
s EAN-om iz drugog lanca: ista marka, ista gramaža/volumen/komadi, isti postoci i brojevi u nazivu,
isti spol (deo za muškarce ≠ za žene) i gotovo sve rijetke riječi iste. U sumnji grupe nema: krivo
spojen proizvod je gori od nespojenog. Na uzorku od 4000 proizvoda sa skrivenim EAN-om pravila su
pogodila 99 % prihvaćenih (ostalo je isti proizvod s drugim EAN-om ili blizak okus).

Isti proizvod pod više EAN-ova (uvozna/promo boca, novi barkod; Coca-Cola 2 l ih ima 5) spaja se istim
strogim pravilom: EAN grupa kojoj svaki proizvod odgovara većoj grupi pripaja se najvećoj takvoj
(_spoji_grupe). Višepak („6x0,33 l", „5+1") nikad nije isto što i jedno pakiranje.

Gramaža: u EAN grupi glasaju svi lanci — gramaža koju potvrđuje naziv („500 g") vrijedi 3 glasa,
ostala 1. Proizvod čiju gramažu naziv ne potvrđuje (npr. Konzum bez jedinice → lažnih 1000 g, pivo
„0,33" bez jedinice → 330 g) preuzima gramažu većine.
"""
from __future__ import annotations

import collections
import math
import re
import unicodedata

from pakiranje import kandidati_iz_naziva, komada_iz_naziva

# Pragovi imenskog prepoznavanja (vidi test_grupiranje.py i opis gore)
POKRIVENOST_PROIZVODA = 0.95   # udio „težine" riječi proizvoda koje ima i kandidat
POKRIVENOST_KANDIDATA = 0.85   # obrnuto
RAZMAK_DO_DRUGOG = 0.15        # drugi najbolji kandidat mora biti jasno lošiji
TOLERANCIJA_PAKIRANJA = 0.01      # 925 ml ≠ 943 ml (nova formula); 0,33 l = 330 ml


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
                     r"hbc|hrvatska|croatia|trgovina|trading|distribucija|grupa|group|company|international|obrt)\b")
_MUSKO = {"men", "man", "muski", "muska", "musko", "homme", "male", "for men", "boy", "boys"}
_ZENSKO = {"women", "woman", "w", "zenski", "zenska", "zensko", "lady", "ladies", "femme", "female", "girl", "girls"}


_PAPIR = re.compile(r"\b(bilje\w*|kajdan\w*|blok\w*|tek[aei]|pisank\w*|bloc\w*|notes\w*)")


def tokeni(naziv: str) -> list[str]:
    n = _bez_kvacica(naziv)
    n = re.sub(r"^\W*(?:\*?ne\*|n-|-)", " ", n)
    n = _VEL.sub(" ", n)
    n = re.sub(r"[^a-z0-9]+", " ", n)
    return [t for t in n.split() if t not in _STOP and not t.isdigit() and len(t) >= 2]


def tokeni_marke(marka: str | None) -> list[str]:
    n = _bez_kvacica(marka).strip()
    if n in _BEZ_MARKE or "," in n or _TVRTKA.search(n):
        return []
    return [t for t in re.sub(r"[^a-z0-9]+", " ", n).split() if len(t) >= 2 and t not in _STOP]


def ostali_brojevi(naziv: str) -> frozenset:
    """Brojevi koji nisu pakiranje: postoci (mlijeko 2,8 % ≠ 3,2 %), broj slojeva, veličina, godina…"""
    n = _bez_kvacica(naziv)
    n = re.sub(r"\d+(?:[.,]\d+)?\s*(?:x|×|\*)\s*\d+(?:[.,]\d+)?\s*(?:kgr|kg|grama|gr|g|dag|dkg|ltr|lit|lt|l|dl|cl|ml)\b", " ", n)
    n = re.sub(r"\d+(?:[.,]\d+)?\s*(?:kgr|kg|grama|gr|g|dag|dkg|ltr|lit|lt|l|dl|cl|ml|kom|kos|komada|pcs|wl|pr|pranja|tab|kaps)\b", " ", n)
    n = re.sub(r"\(\s*\d+\s*\)|\b\d+\s*/\s*1\b|-\d+/1-|\bpal\W*\d+|\b\d{5,}\b", " ", n)   # (24), 12/1, šifre
    out = set()
    for m in re.finditer(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(%)?", n):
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
         "srebrna": "srebrna", "silver": "srebrna", "rose": "roza"}
_VELICINA = re.compile(r"(?:\bvel\.?\s*|(?<![a-z0-9.,]))(xxxl|xxl|xl|xs|xxs|s|m|l)(?![a-z0-9])(?!\s*\d)")


def boje(naziv: str) -> frozenset:
    """Boja u nazivu (salvete bež ≠ lila, marker crni ≠ plavi). „bež" se piše „bez" kad nema kvačica — preskače se."""
    return frozenset(b for t in re.sub(r"[^a-z]+", " ", _bez_kvacica(naziv)).split() if (b := _BOJE.get(t)))


def velicina(naziv: str) -> frozenset:
    """Veličina odjeće i rukavica: S, M, L, XL — samo kao zasebna oznaka, ne „0,5 L"."""
    n = _bez_kvacica(naziv)
    n = re.sub(r"\d+(?:[.,]\d+)?\s*(?:l|m|ml|cl|dl)\b", " ", n)   # 0,5 l, 2 m
    return frozenset(_VELICINA.findall(n))


def kodovi(naziv: str) -> frozenset:
    """Šifre modela u nazivu (LEGO 21181, ukosnica 39196): broj od 5–6 znamenki kao zasebna riječ."""
    return frozenset(re.findall(r"(?<![\d.,/])\b(\d{5,6})\b(?![.,/]\d)", _bez_kvacica(naziv)))


_VISE = re.compile(r"\d\s*[x×*]\s*\d|\d\s*\+\s*\d|\d\s*-?\s*pack\b|multipack|duopack")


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


class Proizvod:
    __slots__ = ("l", "k", "e", "n", "m", "q", "u", "jak", "tb", "br", "nb", "sp", "bo", "ve", "vp", "kd", "vk", "nu", "am", "oz")

    def __init__(self, lanac, k, ean, naziv, marka, q, u):
        self.l, self.k, self.n, self.m = lanac, k, naziv or "", marka or ""
        self.e = kljuc_eana(ean)
        self.q = float(q) if q else None
        self.u = u if self.q else None
        self.jak = potvrdjeno_nazivom(self.n, self.q, self.u)
        self.tb = list(dict.fromkeys(tokeni(self.n) + tokeni_marke(self.m)))
        self.br = set()
        self.nb = ostali_brojevi(self.n)
        self.sp = spol(self.n)
        self.bo = boje(self.n)
        self.ve = velicina(self.n)
        self.vp = visepak(self.n)
        self.kd = kodovi(self.n)
        self.vk = komada_visepaka(self.n)
        self.nu = bez_alkohola(self.n)
        self.am = ambalaza(self.n)
        self.oz = oznake(self.n)


class Grupiranje:
    """Sagradi se iz svih proizvoda svih lanaca; odredi(...) daje (grupa, q, u) za jedan proizvod."""

    def __init__(self, redovi):
        """redovi: (lanac, k, ean, naziv, marka, q, u)"""
        P = [Proizvod(*r) for r in redovi]
        self.N = max(1, len(P))
        self.df = collections.Counter()
        for x in P:
            for t in set(x.tb):
                self.df[t] += 1
        # Prava marka: riječ koja je marka u ≥3 proizvoda i barem u pola proizvoda koji je imaju u nazivu
        # („podravka" da, „krastavac" ne, iako ga neki lanac upiše kao marku)
        kao_marka = collections.Counter()
        u_nazivu = collections.Counter()
        for x in P:
            mt = set(tokeni_marke(x.m))
            for t in mt:
                kao_marka[t] += 1
            for t in set(tokeni(x.n)):
                u_nazivu[t] += 1
        self.marke = {t for t, c in kao_marka.items()
                      if c >= 3 and len(t) >= 3 and c >= 0.5 * u_nazivu.get(t, 0)}
        for x in P:
            x.br = {t for t in x.tb if t in self.marke}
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
        self.spoji = self._spoji_grupe()

    # --- sličnost naziva ---
    def idf(self, t):
        return math.log(self.N / (1 + self.df.get(t, 0)))

    def _slicni(self, t):
        if len(t) < 4:
            return {t}
        return {w for w in self.pref.get(t[:4], ()) if w.startswith(t) or t.startswith(w)} | {t}

    @staticmethod
    def _jednako(t, w):
        # trgovci kraćenjem režu kraj riječi: „čokol" = „čokolada", „podra" = „podravka"
        return t == w or (min(len(t), len(w)) >= 4 and (t.startswith(w) or w.startswith(t)))

    def _pokriv(self, x, y):
        ukupno = sum(self.idf(t) for t in x) or 1
        return 1 - sum(self.idf(t) for t in x if not any(self._jednako(t, w) for w in y)) / ukupno

    def _prihvatljiv(self, x, y):
        if x.sp != y.sp or x.vp != y.vp or x.nu != y.nu:
            return False
        if x.vk and y.vk and x.vk != y.vk:
            return False   # 4 × 80 g nije 2 × 160 g
        if x.kd and y.kd and not x.kd & y.kd:
            return False   # druga šifra modela
        if x.bo and y.bo and x.bo != y.bo or x.ve and y.ve and x.ve != y.ve:
            return False
        if not y.br and not any(self._jednako(t, w) for t in x.br for w in y.tb):
            return False
        if y.br and not any(self._jednako(t, w) for t in x.br for w in y.br):
            return False
        return True

    def _rangiraj(self, x: Proizvod, iskljuci: str | None = None, lanci_jakih: dict | None = None) -> list:
        """[((pokrivenost x→y, y→x), EAN grupa)] najboljih kandidata drugih lanaca, najbolji prvi.
        lanci_jakih (ako je zadan): {EAN grupa: (lanaca kojima naziv strogo odgovara, lanaca u grupi bez x-ovog)}."""
        if not x.br or not x.q or len(x.tb) < 2:
            return []
        rijetki = sorted(x.tb, key=lambda t: -self.idf(t))[:3]
        kand = set()
        for t in rijetki:
            for w in self._slicni(t):
                kand |= self.inv.get(w, set())
        kand.discard(iskljuci)
        rez = []
        for e in kand:
            pk = self.pak.get(e)
            if not pk or not isto_pakiranje((x.q, x.u), pk[0]):
                continue
            drugi = [y for y in self.grupe[e] if y.l != x.l]
            if x.nb and any(y.nb for y in drugi) and not any(y.nb == x.nb for y in drugi):
                continue   # postoci / brojevi u nazivu se ne slažu ni s jednim lancem (mlijeko 2,8 % ≠ 3,2 %)
            naj = None
            jaki = set()
            for y in drugi:
                if y.nb and x.nb and y.nb != x.nb or not self._prihvatljiv(x, y):
                    continue
                s = (self._pokriv(x.tb, y.tb), self._pokriv(y.tb, x.tb))
                if naj is None or sum(s) > sum(naj):
                    naj = s
                if s[1] >= POKRIVENOST_KANDIDATA:   # sve (rijetke) riječi tog lanca su i u x-ovom nazivu
                    jaki.add(y.l)
            if naj:
                rez.append((naj, e))
                if lanci_jakih is not None:
                    lanci_jakih[e] = (len(jaki), len({y.l for y in drugi}))
        rez.sort(key=lambda r: (-sum(r[0]), r[1]))
        return rez

    def po_nazivu(self, x: Proizvod, iskljuci: str | None = None) -> str | None:
        """EAN grupa drugog lanca kojoj naziv proizvoda strogo odgovara, inače None (iskljuci = vlastita grupa)."""
        rez = self._rangiraj(x, iskljuci)
        # grupe spojene u jednu (isti proizvod pod više EAN-ova) su jedan kandidat
        spoji, vidjeno, jedinstveni = getattr(self, "spoji", {}), set(), []
        for r in rez:
            k = spoji.get(r[1], r[1])
            if k not in vidjeno:
                vidjeno.add(k)
                jedinstveni.append((r[0], k))
        rez = jedinstveni
        if not rez:
            return None
        (px, py), e = rez[0]
        if px < POKRIVENOST_PROIZVODA or py < POKRIVENOST_KANDIDATA:
            return None
        if len(rez) > 1 and sum(rez[1][0]) >= px + py - RAZMAK_DO_DRUGOG:
            return None
        return e

    def istovjetne(self, x: Proizvod, iskljuci: str | None = None) -> set:
        """Sve EAN grupe kojima naziv proizvoda strogo odgovara (ista stvar može imati više EAN-ova) — i to
        nazivima barem dvaju lanaca te grupe: kratki naziv („DOVE GEL ZA TUŠ 250 ML") odgovara svakoj vrsti
        čiji ga je neki lanac jednako kratko upisao, ali ne i ostalim lancima (Dove Men Charcoal Clay)."""
        jaki = {}
        rez = self._rangiraj(x, iskljuci, jaki)
        if not rez:
            return set()
        (px, py), _ = rez[0]
        if px < POKRIVENOST_PROIZVODA or py < POKRIVENOST_KANDIDATA:
            return set()
        return {e for (a, b), e in rez if a >= POKRIVENOST_PROIZVODA and b >= POKRIVENOST_KANDIDATA
                and a + b >= px + py - RAZMAK_DO_DRUGOG and jaki[e][0] >= min(2, jaki[e][1])}

    def _spojivo(self, x: Proizvod, h: str) -> bool:
        """Brojevi i šifre u nazivu prema SVIM proizvodima grupe, i iz x-ovog lanca: kad isti lanac zasebno
        prodaje nijansu 09 i nijansu 17 (ili ukosnicu 39189 i 39318), to nisu isti proizvod."""
        clanovi = self.grupe[h]
        nb = [y.nb for y in clanovi if y.nb]
        if x.nb and nb and x.nb not in nb:
            return False
        kd = [y.kd for y in clanovi if y.kd]
        if x.kd and kd and not any(x.kd & k for k in kd):
            return False
        # oznake slovo+broj: format A5 ≠ B5, model (u x-ovom nazivu, a grupa ima drugu)
        oz = [y.oz for y in clanovi if y.oz]
        if x.oz and oz and not any(x.oz & o for o in oz):
            return False
        # višepak (4-pack limenki) ≠ jedna boca iste ukupne količine; limenka ≠ boca
        if x.vp != any(y.vp for y in clanovi):
            return False
        am = {y.am for y in clanovi if y.am}
        if x.am and am and x.am not in am:
            return False
        return True

    def _spoji_grupe(self) -> dict:
        """Isti proizvod pod više EAN-ova (uvozna ili promo boca, novi barkod): EAN grupa kojoj SVAKI proizvod
        imenom strogo odgovara istoj većoj grupi (više lanaca) pripaja se toj grupi; od više takvih
        najvećoj. Grupa s ijednim proizvodom bez strogog para ostaje svoja. Vraća {EAN: krajnja grupa}."""
        lanaca = {e: len({x.l for x in v}) for e, v in self.grupe.items()}
        # spol većine (Nivea gel Sensitive ≠ Nivea Men gel Sensitive, iako neki lanac izostavi „Men")
        spol_vecine = {}

        def spol_grupe(e):
            if e not in spol_vecine:
                spol_vecine[e] = collections.Counter(x.sp for x in self.grupe[e]).most_common(1)[0][0]
            return spol_vecine[e]
        spoji = {}
        for e, v in self.grupe.items():
            zajedno = None
            pk = self.pak.get(e)
            for x in v:
                if (not x.q or not x.jak) and pk and pk[1] >= 3 and not isto_pakiranje((x.q, x.u), pk[0]):
                    # naziv ne potvrđuje količinu lanca („Nivea Krema", 242 g) → ona koju za taj EAN kaže većina
                    y = Proizvod(x.l, x.k, None, x.n, x.m, pk[0][0], pk[0][1])
                    y.br = x.br
                    x = y
                s = {h for h in self.istovjetne(x, iskljuci=e)
                     if lanaca[h] > lanaca[e] and spol_grupe(h) == spol_grupe(e) and self._spojivo(x, h)}
                zajedno = s if zajedno is None else zajedno & s
                if not zajedno:
                    break
            if zajedno:
                spoji[e] = max(zajedno, key=lambda h: (lanaca[h], h))
        for e in list(spoji):   # lanac spajanja (G → H → I) do kraja; lanaca raste, pa nema petlje
            h = spoji[e]
            while h in spoji:
                h = spoji[h]
            spoji[e] = h
        return spoji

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

    def odredi(self, lanac, k, ean, naziv, marka, q, u):
        """(grupa ili None, q, u) — q/u ispravljeni prema većini lanaca kad ih naziv ne potvrđuje."""
        x = Proizvod(lanac, k, ean, naziv, marka, q, u)
        x.br = {t for t in x.tb if t in self.marke}
        if x.e:
            pk = self.pak.get(x.e)
            g = self.spoji.get(x.e, x.e)
            if pk and not x.jak and pk[1] >= 3 and self._ispravi(x, pk[0], pk[2]):
                return g, pk[0][0], pk[0][1]
            return g, q, u
        g = self.po_nazivu(x)
        return self.spoji.get(g, g), q, u
