"""
Veličina pakiranja proizvoda u baznoj jedinici (g, ml ili kom) — za recepte i popis za kupnju.

Zašto (22.12.2026.): od cjenika po NN 132/2026 većina lanaca u „jedinicu mjere" upisuje PRODAJNU
jedinicu („kom"), a neto količinu ne upisuje (Konzum, Plodine, Studenac…) ili je upisuje u kg/l uz
„kom" (Kaufland: kava 200 g → 0,2 kom; ulje 1 l → 1 kom). Domiva na webu (pomPakiranje u
includes/pomocnica_planer.php) prvo vjeruje upisanoj količini i jedinici, pa je ulje od 1 l
ispadalo „1 komad", a 200 g kave se nije dalo uskladiti s gramima iz recepta.

Ovdje se zato pakiranje određuje iz svih izvora, redom pouzdanosti:
  1. naziv proizvoda („500 g", „6x1,5 L", „750MLX2", „20x2 g", „0.70KG", „1 dl")
  2. upisana količina u g/kg/ml/l
  3. upisana količina uz „kom" koja je očito u kg/l (necijeli broj, ili je potvrđuje cijena po kg/l)
  4. broj komada iz naziva („6/1", „10 kom")
  5. omjer cijene i cijene po kg/l (zakonom obvezna) → kg ili l
  6. upisani cijeli broj komada
Rezultat ide na web kao neto_kolicina + jedinica (g/ml/kom), pa ga pomPakiranje uzima izravno.
"""
from __future__ import annotations

import re

# Jedinice iz naziva → (bazna, faktor)
_JED = {
    "kg": ("g", 1000.0), "kgr": ("g", 1000.0), "g": ("g", 1.0), "gr": ("g", 1.0), "grama": ("g", 1.0),
    "dag": ("g", 10.0), "dkg": ("g", 10.0),
    "l": ("ml", 1000.0), "lit": ("ml", 1000.0), "lt": ("ml", 1000.0), "ltr": ("ml", 1000.0),
    "dl": ("ml", 100.0), "cl": ("ml", 10.0), "ml": ("ml", 1.0),
}
_J = r"(kgr|kg|grama|gr|g|dag|dkg|ltr|lit|lt|l|dl|cl|ml)"
_BROJ = r"(\d+(?:[.,]\d+)?)\.?"  # „1.L" = 1 l
_PRIJE = r"(?<!\d)(?<!\d[.,])"          # broj ne smije biti nastavak drugog broja („TUS.250 ML" smije)
# Iza jedinice: iza „kg" smije slovo („1 kgNARODNO"), iza „g" broj („900G24%MM");
# inače ni slovo ni broj („5 gusti", „120 L10/1" = 10 vreća od 120 l)
_IZA = r"(?:(?<=kg)|(?<=[gr])(?![a-zčćšđž])|(?![a-zčćšđž0-9]))"
# „6x1,5 l", „20 x 2 g", „4*125g", „(5X7g)"
_VISE_PRIJE = re.compile(_PRIJE + r"(\d{1,4})\s*[x×*]\s*" + _BROJ + r"\s*" + _J + _IZA)
# „750MLX2", „1,5 L x 6", „125 g x 4"
_VISE_POSLIJE = re.compile(_PRIJE + _BROJ + r"\s*" + _J + r"\s*[x×*]\s*(\d{1,3})(?![\d.,])")
# „160/104 g" (neto / ocijeđeno)
_DVIJE = re.compile(_PRIJE + r"(\d+(?:[.,]\d+)?)\s*/\s*(\d+(?:[.,]\d+)?)\s*" + _J + _IZA)
_JEDNA = re.compile(_PRIJE + _BROJ + r"\s*" + _J + _IZA)
# „6/1", „-12/1-" (kod nekih lanaca to je karton, ne pakiranje — razlučuje cijena po kg/l)
_KOSA = re.compile(r"(?<![\d/])(?<!\d[.,])(\d{1,4})\s*/\s*1(?!\d)(?![.,]\d)")
# „10 kom", „10kom", „3x60 kom", „100 komada", „4 PCS", „3 komada"
_KOM = re.compile(_PRIJE + r"(?:(\d{1,3})\s*[x×*]\s*)?(\d{1,4})\s*(?:kom|kos|komada|komad|pcs)\b")

# Riječi po kojima je proizvod tekućina kad naziv nema jedinicu (ml ili g?)
_TEKUCINA = re.compile(
    r"\b(mlijek|kefir|sok\b|sokovi\b|vod[ae]\b|pivo|piva\b|vino\b|vina\b|ulje|ocat|sirup|napitak|nektar\b|rakij|liker|vodk|"
    r"whisk|viski|gin|rum|pjenu|šampanj|sampanj|cola|kola|tonic|limunad|ledeni čaj|ice tea|energetsk|energy drink|"
    r"deterd|omekšiv|omeksiv|šampon|sampon|gel za tuš|tekuć|tekuc|vrhnje za kuh|slatko vrhnje)",
    re.IGNORECASE,
)


# Namirnice koje se prodaju na kg/l: kod njih je „5/1" = 5 kg/l, „1/1" = 1 kg/l (Branka, Jadranka, Boso…)
# Samo kad naziv POČINJE tom namirnicom („BRAŠNO … 5/1", „*NE*LUK ŽUTI 4/1", „POVRĆE SVJEŽE LUK 4/1"),
# ne „MARAMICE … S KOZJIM MLIJEKOM 72/1"
_RASUTO = re.compile(
    r"^\W*(?:ne\W+|n-|povr[ćc]e svje[žz]e\s+|vo[ćc]e svje[žz]e\s+)?(bra[sš]n|krumpir|luk\b|[sš]e[ćc]er\b|ri[žz]a\b|ulje|mlijek|sol\b|jabuk|naran[čc]|mandarin|mrkv|kupus|"
    r"grah\b|le[ćc]a\b|ocat|voda\b|griz|palent|zob)", re.IGNORECASE)
_CESNJAK = re.compile(r"\b(č|c)e[sš]njak", re.IGNORECASE)
_JAJA_ZAGRADA = re.compile(r"\bjaja\b.*\((\d{1,2})\)", re.IGNORECASE)
GRAMA_PO_GLAVICI_CESNJAKA = 50
# Rinfuza (na vagu) se prodaje na kg/l, a Studenac („RINFUZA SVINJETINA", „RINFUZA TELETINA") uz nju upisuje
# cijenu po kg koja ne odgovara cijeni: SVINJSKI VRAT BK 5,69 € uz „2,28 €/kg" bio je 2,5 kg, TELEĆI BUT 3 kg,
# pa je jelo ispadalo 2–4× jeftinije (pregled svih recepata 26.12.2026.) → 1 kg/l, osim kad naziv kaže količinu
_RINFUZA = re.compile(r"rinfuz", re.IGNORECASE)
# Svježe začinsko bilje i vezice prodaju se na komad (vezica, teglica, kutijica), ne na vagu: „VLASAC SVJEŽI
# ZB BIO ZONE" 1,69 € bez ikakve količine web je čitao kao 1 kg → vlasac 1,69 €/kg u cijeni jela (26.12.2026.).
# Samo kad ništa drugo ne kaže količinu; korijen (peršin, đumbir) i suho bilje ostaju kako jesu.
_BILJE_NA_KOMAD = re.compile(
    r"\b(vlasac|per[sš]in|bosiljak|kopar|miro[dđ]ij|metvic|kadulj|ru[zž]marin|timijan|maj[cč]in[ae] du[sš]ic|"
    r"korijand[ae]r|cilantro|estragon|ma[zž]uran|origano|mati[cč]njak|vezic)", re.IGNORECASE)
_NIJE_NA_KOMAD = re.compile(r"korijen|[đd]umbir|\bsuh|su[sš]en|mljeven|drobljen|\bza[cč]", re.IGNORECASE)
NAJVECE_PAKIRANJE = 1_000_000   # g ili ml (1000 kg / 1000 l)


def _f(s: str) -> float:
    return float(s.replace(",", "."))


def kandidati_iz_naziva(naziv: str) -> list[tuple[float, str]]:
    """Moguće količine iz naziva (g ili ml), prva = najvjerojatnija bez dodatnih podataka."""
    n = (naziv or "").lower()
    out: list[tuple[float, str]] = []
    for rx, red in ((_VISE_PRIJE, (1, 2, 3)), (_VISE_POSLIJE, (3, 1, 2))):
        m = rx.search(n)
        if m:
            kom, q, j = int(m.group(red[0])), _f(m.group(red[1])), m.group(red[2])
            b, f = _JED[j]
            if 1 <= kom <= 5000 and q > 0:
                out += [(kom * q * f, b), (q * f, b)]
    m = _DVIJE.search(n)
    if m:
        b, f = _JED[m.group(3)]
        out += [(_f(m.group(1)) * f, b), (_f(m.group(2)) * f, b)]
    m = _JEDNA.search(n)
    if m:
        q, (b, f) = _f(m.group(1)), _JED[m.group(2)]
        if q > 0:
            out.append((q * f, b))
            k = _KOSA.search(n)
            if k and 2 <= int(k.group(1)) <= 5000:
                out.append((int(k.group(1)) * q * f, b))   # „0,5L ... 4/1" = 4 boce (ako cijena to potvrdi)
    # više od 1000 kg/l u pakiranju nije gramaža nego šifra („TENISICE Y1708089L", „VREĆE 1000X1250,240L")
    return [c for c in out if 0 < c[0] <= NAJVECE_PAKIRANJE]


def iz_naziva(naziv: str) -> tuple[float, str] | None:
    k = kandidati_iz_naziva(naziv)
    return k[0] if k else None


def komada_iz_naziva(naziv: str) -> int | None:
    k, _ = _komada(naziv)
    return k


def _komada(naziv: str) -> tuple[int | None, str | None]:
    """(broj, izvor): izvor 'kom' = „10 kom", 'kosa' = „10/1", 'zagrada' = „jaja (10)"."""
    n = (naziv or "").lower()
    m = _KOM.search(n)
    if m:
        k = int(m.group(2)) * (int(m.group(1)) if m.group(1) else 1)
        return (k, "kom") if 1 <= k <= 5000 else (None, None)
    m = _KOSA.search(n)
    if m:
        k = int(m.group(1))
        return (k, "kosa") if 1 <= k <= 1000 else (None, None)
    m = _JAJA_ZAGRADA.search(n)
    if m:
        return int(m.group(1)), "zagrada"
    return None, None


def _je_tekucina(naziv: str, u: str | None) -> bool:
    return u in ("l", "ml") or bool(_TEKUCINA.search(naziv or ""))


def pakiranje(naziv: str | None, q: float | None, u: str | None,
              cijena: float | None, jedinicna: float | None,
              kategorija: str | None = None) -> tuple[float | None, str | None]:
    """(količina, 'g'|'ml'|'kom') ili (None, None); nemoguće veliko pakiranje (šifra, krivi upis) → (None, None).
    kategorija = kategorija lanca (category_raw), za rinfuzu."""
    kol, jed = _pakiranje(naziv, q, u, cijena, jedinicna, kategorija)
    if kol is not None and kol > (NAJVECE_PAKIRANJE if jed != "kom" else 100_000):
        return None, None
    return kol, jed


def _pakiranje(naziv: str | None, q: float | None, u: str | None,
               cijena: float | None, jedinicna: float | None,
               kategorija: str | None = None) -> tuple[float | None, str | None]:
    """
    (količina, 'g'|'ml'|'kom') ili (None, None).
    q/u = upisana neto količina i jedinica (g/kg/ml/l/kom ili None), cijena i jedinicna u eurima.
    """
    naziv = naziv or ""
    omjer = None  # kg ili l po cijeni: cijena / cijena po kg|l (zakonom obvezna)
    if cijena and jedinicna and cijena > 0 and jedinicna > 0:
        omjer = cijena / jedinicna
    # Omjer je dokaz količine samo kad cijena nije jednaka cijeni po jedinici
    # (jednake su i kod 1 kg/l i kod cijene „po komadu").
    dokaz = omjer * 1000 if omjer is not None and abs(omjer - 1) > 0.002 else None

    def blizu(a: float, b: float, tol: float = 0.12) -> bool:
        return abs(a - b) <= tol * max(a, b)

    kand = kandidati_iz_naziva(naziv)

    # 0a. upisani broj komada koji se slaže s nazivom („VREĆE 60L 15/1", q=15 kom) → komadi, ne litre
    kom_naziv, izvor_kom = _komada(naziv)
    if q and u == "kom" and q >= 2 and abs(q - round(q)) < 1e-9 and kom_naziv == round(q):
        return float(round(q)), "kom"

    # 0c. rinfuza bez količine u nazivu i bez upisane mase → 1 kg/l (vidi _RINFUZA)
    if kategorija and _RINFUZA.search(kategorija) and not kand and not kom_naziv \
            and not (q and q > 0 and u in ("g", "kg", "ml", "l")):
        return 1000.0, ("ml" if _je_tekucina(naziv, u) else "g")

    # 0b. upisana količina u g/kg/ml/l koju potvrđuje cijena po kg/l, a naziv kaže drugo:
    #     staklenke (masline 700 g, upisano 340 g = ocijeđena masa — to se koristi u receptu).
    #     Ako se naziv i upisano razlikuju točno 10×/100×/1000×, lanac je pogriješio jedinicu → naziv.
    if q and q > 0 and u in ("g", "kg", "ml", "l") and dokaz is not None:
        b, f = _JED[u]
        dek = q * f
        if blizu(dek, dokaz, 0.06) and kand and not any(blizu(c[0], dokaz) for c in kand):
            omjeri = [max(c[0], dek) / min(c[0], dek) for c in kand if c[1] == b]
            if not any(any(blizu(o, x, 0.05) for x in (10, 100, 1000)) for o in omjeri):
                return round(dek, 3), b

    # 1. naziv (više mogućnosti → ona koju potvrđuje cijena po kg/l)
    if kand:
        if dokaz is not None:
            for c in kand:
                if blizu(c[0], dokaz):
                    return round(c[0], 3), c[1]
        elif omjer is not None and len(kand) > 1:
            # cijena = cijena po kg/l: „MASLAC 10g 100/1" za 16,86 € je 100 × 10 g = 1 kg
            for c in kand:
                if blizu(c[0], 1000, 0.03):
                    return round(c[0], 3), c[1]
        return round(kand[0][0], 3), kand[0][1]

    # 2. upisano u g/kg/ml/l
    if q and q > 0 and u in ("g", "kg", "ml", "l"):
        b, f = _JED[u]
        return round(q * f, 3), b

    # 3. broj komada iz naziva („6/1", „10 kom"); „1KOM" uz prodaju po kg/l nije pakiranje
    if kom_naziv and not (u in ("kg", "l") and kom_naziv == 1):
        if izvor_kom == "kosa" and _CESNJAK.search(naziv):
            return float(kom_naziv * GRAMA_PO_GLAVICI_CESNJAKA), "g"   # „ČEŠNJAK 3/1" = 3 glavice
        if izvor_kom == "kosa" and _RASUTO.search(naziv):
            return float(kom_naziv * 1000), ("ml" if _je_tekucina(naziv, u) else "g")  # „BRAŠNO 5/1" = 5 kg
        return float(kom_naziv), "kom"

    # 4. upisana količina bez prave jedinice („kom" ili ništa), a zapravo kg/l:
    #    necijeli broj uz „kom" (Kaufland 0,2 kom = 200 g), ili je potvrđuje cijena po kg/l (Lidl)
    if q and q > 0 and u in ("kom", None):
        necijeli = abs(q - round(q)) > 1e-9
        # cijeli broj ≥ 2 uz „kom" su komadi („PAMPERS 48" = 48 kom), i kad omjer cijena daje isti broj
        potvrda = dokaz is not None and blizu(q * 1000, dokaz, 0.06) and not (u == "kom" and not necijeli and q >= 2)
        # cijena po kg/l jasno kaže drugo („CVJETAČA 2,5", 0,4 kom, a 4,99 € / 2,00 €/kg = 2,5 kg) → korak 5
        protiv = dokaz is not None and not blizu(q * 1000, dokaz, 0.25)
        if not protiv and ((u == "kom" and necijeli and q < 50) or potvrda or (u is None and necijeli and q < 50)):
            return round(q * 1000, 3), ("ml" if _je_tekucina(naziv, None) else "g")

    # 5. omjer cijene i cijene po kg/l
    #    Cijena = cijena po jedinici bez ikakve upisane jedinice nije dokaz od 1 kg: tako Konzum, Trgocentar,
    #    Eurospin i KTC upisuju i komadnu robu (metla, vaza, hulahopke, fascikl → bilo je „1 kg").
    #    Uz „kg"/„l" ostaje 1 kg/l (salama, sir, povrće na vagu); web za recepte i tada pogađa sam (pomPakiranje).
    if omjer is not None and 0.005 <= omjer <= 30 and not (u is None and dokaz is None):
        if u != "kom" or omjer < 0.998 or (q and abs(q - round(q)) > 1e-9):
            return round(omjer * 1000, 3), ("ml" if _je_tekucina(naziv, u) else "g")

    # 6. prodaje se po kg/l, a cijene po jedinici nema (Vrutak: jc = 0) → 1 kg/l, web odluči je li „na vagu"
    if u in ("kg", "l") and not q:
        return 1000.0, ("ml" if u == "l" else "g")

    # 7. upisani cijeli broj komada
    if q and q >= 1 and u == "kom" and abs(q - round(q)) < 1e-9:
        return float(round(q)), "kom"

    # 8. svježe bilje / vezica bez ikakve količine → 1 komad (vidi _BILJE_NA_KOMAD)
    if u not in ("kg", "l") and _BILJE_NA_KOMAD.search(naziv) and not _NIJE_NA_KOMAD.search(naziv):
        return 1.0, "kom"
    return None, None
