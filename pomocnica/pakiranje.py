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

# Raspon mase („ORADA 330-500G", „SIR GAUDA a 2,5-3,0 kg", „LOSOS ca. 0,8-1,4 kg") → sredina raspona
#   (ne „POPLUN 200x200-400g": iza „x" je mjera)
_RASPON = re.compile(_PRIJE + r"(?<![x×*])(\d+(?:[.,]\d+)?)\s*(kg|gr|g)?\s*[-–]\s*(\d+(?:[.,]\d+)?)\s*(kg|gr|g)" + _IZA)
# Masa djeteta ili životinje, ne pakiranja („PELENE MINI 3-6kg 24kom", „ZA PSE 10-25 kg")
_RASPON_NIJE_MASA = re.compile(r"pelen|ga[ćc]ic|\bza pse\b|\bpas\b|\bpsa\b", re.IGNORECASE)
_BROJ_KOMADA = re.compile(r"\d\s*kom\b")
# Lanci koji u cjeniku nemaju jedinicu: roba na vagu i kod njih ima cijenu po kg = cijeni po jedinici.
# Drugi lanci bez jedinice imaju neprehranu („NOSAČ ZIDNI ZA TV 22-55 KG", „PRSLUK 15-30 kg").
BEZ_JEDINICA = ("lidl", "stanic", "zabac")
# Riba nema litre: „LUBIN (BRANCIN) 2L SVJ." i „LIGNJA PATAGONIKA C4 l" su klase veličine, ne 2 ili 4 litre
_RIBA = re.compile(
    r"\b(lubin|brancin|orad[ae]?\b|komar[čc]|lignj|hobotnic|sip[ae]\b|osli[ćc]|losos|pastrv|[šs]aran|sku[šs]|"
    r"srdel|in[ćc]un|kozic|[šs]kamp|dagnj|kamenic|bakalar|grge[čc])", re.IGNORECASE)

# ── Cijena po kg/l/komadu upisana kao cijena pakiranja (27.12.2026.) ────────────────────────────────
# Neki proizvodi u cjeniku imaju cijenu = cijena po jedinici, a pakiranje nije 1 kg/l/kom:
#  • Konzumova linija GASTRO: „MASLAC 250g GASTRO" 9,82 € je cijena po kg (250 g = 2,46 €); 450 od 463 takvih
#  • jaja po komadu: „JAJA K PLUS M 10/1 GASTRO" 0,14 €, Jadranka „JAJA SVJEŽA 30/1" 0,12 € = jedno jaje
#  • roba promjenjive mase: „Panceta cca 350 g" 19,49 € = po kg (komad ≈ 6,82 €), „ORADA 330-500G" 12,59 €/kg
#  • velike delikatesne i rinfuzne kocke uz jedinicu kg/l: „ŠUNKA ZA PIZZU 3,6 KG" 3,99 € = po kg (14,36 €)
# Web je takve cijene čitao kao cijenu pakiranja: 21 jaje za 0,42 €, šunka za 1,11 €/kg.
# pravilo_cijene (jednom po proizvodu) + faktor_retka (za svaki redak cjenika) kažu koliko puta pomnožiti
# cijenu, akcijsku, najnižu u 30 dana i sidrenu da budu cijene pakiranja. Cijena po jedinici ostaje kakva jest.
_GASTRO = re.compile(r"\bgastro\b", re.IGNORECASE)
# „cca 350 g", „CCA1,5KG" (Metro), „ca. 0,8 kg", „oko 1 kg", „~300 g", „VPCCA 300G" (Vrutak), „pribl. 2 kg";
# ne „ROCCA", „BOCCA" (talijanska vina i tjestenina)
_PRIBLIZNO = re.compile(r"(?<![a-zčćšđž])cca\.?\s*\d|vpcca|\bca\.?\s*\d|\boko\s*\d|~\s*\d|\bpribl", re.IGNORECASE)
# prodaja na vagu: „ĆEVAPČIĆI SVJEŽI 30g RFS" (KTC), „KOBASICA PARIŠKA (1300 g) kg" (NTL), „ZAPRIMITI NA KG"
_NA_VAGU = re.compile(r"\bna vag|\bvagan|\bna kg\b|\bpo kg\b|\brfs\b|\)\s*kg\b", re.IGNORECASE)
# nije hrana: „l" je zapremnina (boja 5 l, posuda 3 l), „kg" nosivost ili masa djeteta
_NEHRANA = re.compile(
    r"pelen|ga[ćc]ic|ulo[žz]a?k|ulo[šs]c|betonton|aquaton|\bboja\b|\blak\b|ljepil|teku[ćc]ina za|\btek\.|"
    r"posud|dekanter|lonac|tava\b|kant[ae]\b|kanist|vre[ćc]|[čc]avl|elektrod|cement|[žz]buk|fasad|silikon|"
    r"deterd|omek[šs]|[šs]ampon|gel za|sapun|kupk|krema za|pasta za|osvje[žz]iva|antifriz|motorno|za motor",
    re.IGNORECASE)
_VODA = re.compile(r"\bvod[ae]\b|\bwater\b|mineral", re.IGNORECASE)
_JAJA = re.compile(r"\bjaj[ae]\b", re.IGNORECASE)
# prava jaja („JAJA SVJEŽA 30/1 KLASA A", „JAJA L 6/1 MESTINJAK", „JAJA K PLUS M 10/1"), ne uskrsni ukrasi
_PRAVA_JAJA = re.compile(r"svje[žz]|klas[ae]?\b|razred|kavez|podn[io]|slobodn|uzgoj|\bk plus\b|"
                         r"\bjaj[ae]\s+(?:s|m|l|xl)\b|kuhinj", re.IGNORECASE)
_NISU_JAJA = re.compile(r"uskr|dekor|\bdeko\b|stiropor|plast|pvc|naljep|\bboj[ae]\b|salvet|folij|navlak|omot|"
                        r"traka|ukras|[čc]ok|[šs]tap|kutij|\btub|igr|dinosaur|termo|sli[čc]ic|dr[žz]a[čc]|"
                        r"[žz]li[čc]ic|ubrus|kinder|lindor|schum|\busk\b|salv", re.IGNORECASE)   # „HARMONI USK.SALV. … JAJA" (salvete)
NAJVISE_PO_KG = 150.0   # € po kg/l: više od toga uz „cca" je cijena komada (Pata Negra pršut cca 7 kg 299,99 €)
NAJVISE_KG = 60.0       # veće „pakiranje" uz cijenu po kg je karton ili krivi naziv, ne jedan komad
NAJVISE_ZA_JAJE = 0.06  # € po jajetu u pakiranju: manje je nemoguće, pa je cijena za jedno jaje
NAJMANJE_PO_KG_VISEPAKA = 0.35  # € po kg/l: višepak (12 × 1 l vina) jeftiniji od toga je cijena jednog komada
NAJVISE_U_VISEPAKU = 60         # komada u kartonu; Metro prodaje i palete do NAJVISE_U_PALETI
NAJVISE_U_PALETI = 1000         # „1,5L JAMNICA VODA GAZ PET" 438,38 € uz 0,58 €/l = 504 boce (27.12.2026.)
# Stočna hrana, žitarice i brašno u vrećama (5–60 kg). Studenac i Trgocentar uz njih upisuju cijenu po kg kao cijenu
# vreće („BRAŠNO KRMNO FARINA PŠEN. GRANOLIO 30 kg" 0,33 € = 9,90 €, „KUKURUZ 25KG, TSH" 0,50 € = 12,50 €; 27.12.2026.)
# Krmivo bilo gdje u nazivu; žitarice i brašno samo na početku („SJ. PŠENICA SOFRU 30/1", „BRAŠNO T-550 25/1 ČAK"),
# ne „SLATKI KUKURUZ 6/1", „JOGURT … ZOB GROŽĐICE 6/1" ni „JAJA … RAZ.L 10/1" (razred, ne raž)
_KRMIVO = re.compile(r"krmn|krmiv|sto[čc]n|mekinj|posij|[šs]rot\b|lucern|smjesa za|\bsmj\.|mje[šs]avina [žz]itaric|"
                     r"^\W*(?:n-|sj\.\s*|sjemensk[a-z]*\s+|merkantiln[a-z]*\s+)?(?:zob|kukuruz|p[šs]enic|je[čc]am|tritikal|raž\b|bra[šs]n)",
                     re.IGNORECASE)
NAJMANJE_KG_KRMIVA = 5.0        # manja pakiranja nisu vreće
_PALETA = re.compile(r"palet|\bpal\b|\bpal\d", re.IGNORECASE)
NAJMANJE_PO_KG_KRMIVA = 0.10    # € po kg: vreća jeftinija od toga je nemoguća (stvarno ≥ 0,25 €/kg), cijena je po kg
NAJVISE_PO_KG_KRMIVA = 1.50     # € po kg: skuplje nije cijena kilograma krmiva („STOČNA SOL 25 KG" 2,25 € ostaje)


def _cijena_je_po_jedinici(cijena: float | None, jedinicna: float | None) -> bool:
    return bool(cijena and jedinicna and cijena > 0 and jedinicna > 0
                and abs(cijena - jedinicna) <= max(0.011, 0.002 * cijena))


def _visepak_u_nazivu(naziv: str) -> bool:
    n = naziv.lower()
    return bool(_VISE_PRIJE.search(n) or _VISE_POSLIJE.search(n) or _KOSA.search(n))


def pravilo_cijene(naziv: str | None, lanac: str | None, q: float | None, u: str | None,
                   jedinica_lanca: str | None = None) -> tuple[float, str] | None:
    """
    (faktor, uvjet) za proizvod s pakiranjem q/u (iz pakiranje()) ili None kad se cijena ne dira.
    uvjet: 'jaje' = cijena je za jedno jaje kad je nemoguće niska za pakiranje;
           'krmivo' = cijena je po kg kad je nemoguće niska za vreću krmiva, žitarica ili brašna
           ('jednako_krmivo' = jedno ili drugo);
           'jednako' = cijena je po kg/l kad je jednaka cijeni po jedinici (vidi faktor_retka).
    jedinica_lanca = jedinica iz cjenika (kg, l, kom ili ništa).
    """
    naziv = (naziv or "").lower()   # _RASPON i _VISE_* su za mala slova
    if not q or q <= 0 or u not in ("g", "ml", "kom"):
        return None
    baza = q / 1000 if u in ("g", "ml") else q
    if abs(baza - 1) < 0.02 or baza > NAJVISE_KG:
        return None
    if u == "kom":
        if baza >= 4 and _JAJA.search(naziv) and _PRAVA_JAJA.search(naziv) and not _NISU_JAJA.search(naziv):
            return baza, "jaje"
        return None
    # krmivo u vreći s nemoguće niskom cijenom (vidi _KRMIVO, faktor_retka) — i uz jedinicu lanca „kom" i bez nje;
    # uz ostala pravila „jednako" vrijedi i ono („jednako_krmivo")
    krmivo = u == "g" and NAJMANJE_KG_KRMIVA <= baza and bool(_KRMIVO.search(naziv))
    jednako = "jednako_krmivo" if krmivo else "jednako"
    samo_krmivo = (baza, "krmivo") if krmivo else None
    jl, lanac = (jedinica_lanca or "").lower(), (lanac or "").lower()
    if jl == "kom":   # lanac kaže da je cijena po komadu („Šalica cca. 350 ml", „SIR SVJEŽI RFS. 5 kg" 28,51 € je kanta)
        return samo_krmivo
    # 1. Konzum GASTRO: cijena je po kg/l
    if lanac == "konzum" and _GASTRO.search(naziv):
        return baza, jednako
    if _NEHRANA.search(naziv):
        return samo_krmivo
    # 2. roba promjenjive mase i prodaja na vagu: uz jedinicu kg/l, a bez jedinice samo u lancima bez jedinica
    #    i iznad 100 g (Žabac „pršut rezani cca 100 gr" 2,69 € je cijena pakiranja); ne ispod 10 g
    if baza >= 0.01 and (jl in ("kg", "l") or (not jl and lanac in BEZ_JEDINICA and baza > 0.1)):
        m, masa = _raspon(naziv)
        if _PRIBLIZNO.search(naziv) or _NA_VAGU.search(naziv) or masa:
            return baza, jednako
    # 3. velika kocka ili rinfuza uz jedinicu kg/l (šunka 3,6 kg, sir 2,5 kg, šećer 25 kg, pivo 30 l);
    #    višepak („PIVO 4*0,5 l" 5,69 €) samo kad bi inače bio nemoguće jeftin („VINO 1L * 12/1" 3,09 €)
    if jl in ("kg", "l") and baza >= 1.2:
        if not _visepak_u_nazivu(naziv) or krmivo:   # „STOČNO BRAŠNO 25/1" je vreća, ne višepak
            return baza, jednako
        if not _VODA.search(naziv):
            return baza, "jednako_visepak"
    return samo_krmivo


def faktor_retka(pravilo: tuple[float, str] | None, cijena: float | None, jedinicna: float | None) -> float:
    """Faktor za jedan redak cjenika (cijena i cijena po jedinici u eurima); 1.0 = cijena je već za pakiranje."""
    try:   # cjenik može dati broj i kao tekst („1.99"); čudna vrijednost ne smije srušiti slanje lanca
        cijena, jedinicna = float(cijena or 0), float(jedinicna or 0)
    except (TypeError, ValueError):
        return 1.0
    if not pravilo or cijena <= 0:
        return 1.0
    f, uvjet = pravilo
    if uvjet == "jaje":
        return f if cijena / f < NAJVISE_ZA_JAJE and cijena <= 0.6 else 1.0
    # krmivo: cijena po jedinici lanca ovdje ne pomaže (Studenac 11,00 „€/kg" uz 0,33 €), samo nemoguće niska cijena vreće
    if uvjet in ("krmivo", "jednako_krmivo") and cijena / f < NAJMANJE_PO_KG_KRMIVA and 0.10 <= cijena <= NAJVISE_PO_KG_KRMIVA:
        return f
    if uvjet == "krmivo":
        return 1.0
    if not _cijena_je_po_jedinici(cijena, jedinicna) or cijena > NAJVISE_PO_KG:
        return 1.0
    if uvjet == "jednako_visepak" and cijena / f >= NAJMANJE_PO_KG_VISEPAKA:
        return 1.0
    return f


def faktor_cijene(naziv: str | None, lanac: str | None, q: float | None, u: str | None,
                  cijena: float | None, jedinicna: float | None, jedinica_lanca: str | None = None) -> float:
    """pravilo_cijene + faktor_retka za jedan redak (testovi, pregledi)."""
    return faktor_retka(pravilo_cijene(naziv, lanac, q, u, jedinica_lanca), cijena, jedinicna)


def _f(s: str) -> float:
    return float(s.replace(",", "."))


def _raspon(n: str):
    """(prvi raspon u nazivu malim slovima ili None, je li to masa pakiranja)."""
    m = _RASPON.search(n)
    if not m:
        return None, False
    ja, jb = m.group(2) or m.group(4), m.group(4)
    if _RASPON_NIJE_MASA.search(n):
        return m, False
    # „KOSTIM 4-14g", „ČETKICA 0-2 g", „NARUKAVCI 3-6 g" su godine djeteta
    if ja != "kg" and jb != "kg" and m.group(1).isdigit() and m.group(3).isdigit() and int(m.group(3)) <= 18:
        return m, False
    # „PAMPERS PREMIUM CARE 4-8KG 68KOM": masa djeteta uz broj komada
    if jb == "kg" and _BROJ_KOMADA.search(n):
        return m, False
    return m, True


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
    # raspon mase → sredina („ORADA 330-500G" ≈ 415 g); ne masa djeteta ili psa uz pelene i hranu za pse
    m, masa = _raspon(n)
    if m and not masa:
        # „PELENE MINI 3-6kg 24kom" nije 6 kg nego 24 komada, „9-15kg 11/1" nije 11 × 15 kg, „KOSTIM 4-14g" nisu grami
        n = n[:m.start()] + " " + n[m.end():]
    elif m:
        ja, jb = m.group(2) or m.group(4), m.group(4)
        (ba, fa), (bb, fb) = _JED[ja], _JED[jb]
        lo, hi = _f(m.group(1)) * fa, _f(m.group(3)) * fb
        if ba == bb and 0 < lo < hi <= 4 * lo:
            out.append(((lo + hi) / 2, ba))
    prva = True
    for m in _JEDNA.finditer(n):
        q, (b, f) = _f(m.group(1)), _JED[m.group(2)]
        if q <= 0 or (q * f, b) in out:
            continue
        out.append((q * f, b))
        if prva:
            prva = False
            k = _KOSA.search(n)
            if k and 2 <= int(k.group(1)) <= 5000:
                out.append((int(k.group(1)) * q * f, b))   # „0,5L ... 4/1" = 4 boce (ako cijena to potvrdi)
        # ostale mase iz naziva samo za potvrdu cijenom: „FEFERONI 620G/OC.MASA 300G" (ocijeđeno), „330g/160 g"
    if _RIBA.search(n):
        # riba nema litre: „LUBIN (BRANCIN) 2L", „LIGNJA PATAGONIKA C4 l" (klase veličine)
        out = [c for c in out if c[1] != "ml"]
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


def _oznaka_komada(n: str, r: int) -> bool:
    """Kaže li naziv da je u pakiranju r komada („24/1", „x24", „6-pack", „3+1 gratis", „DUO", „(20)")."""
    s = str(r)
    if re.search(rf"(?<![\d.,]){s}\s*(?:/\s*1(?![\d.,])|[x×*]|kom|kos|pak|pack|-pack)|[x×*]\s*{s}(?![\d.,])(?!\s*{_J})|\({s}\)", n):
        return True
    for a, b in re.findall(r"(?<![\d.,])(\d{1,2})\s*\+\s*(\d{1,2})(?![\d.,])", n):
        if int(a) + int(b) == r or int(a) == r:
            return True
    return bool((r == 2 and re.search(r"\bduo\b|\bdupl", n)) or (r == 3 and re.search(r"\btrio\b", n)))


def _visepak(naziv: str, kand: list[tuple[float, str]], dokaz: float, lanac: str | None) -> tuple[float, str] | None:
    """
    Cijena je za n komada iz naziva: Metroov karton („0,33L JANA VODA" 20,58 € = 24 × 0,33 l, paleta do 1000 komada,
    „340G GIANA KUKURUZ" 14,10 € = 12 limenki), „3+1 gratis", „DUO". Omjer cijene i cijene po kg/l mora biti
    gotovo točno n × masa iz naziva; 10 i 100 bez oznake u nazivu nisu dokaz (cijena po 100 g upisana kao po kg).
    """
    n = naziv.lower()
    for q, b in kand:
        if not q or q <= 0 or not dokaz or dokaz <= 0:
            continue
        x = dokaz / q
        r = round(x)
        metro = (lanac or "").lower() == "metro"
        if r < 2 or r > (NAJVISE_U_PALETI if metro else NAJVISE_U_VISEPAKU) or abs(x - r) > 0.015 * x:
            continue
        # Metroova paleta ili karton od više od 60 komada („20G KINDER SURPRISE" 117,81 € = 72 jaja), ali ne
        # ~100 ni ~1000: to je cijena po 100 g ili po g upisana kao po kg („0,12G KOTANYI ŠAFRAN" 2,06 €)
        if r > NAJVISE_U_VISEPAKU and any(abs(x - t) <= 0.02 * t for t in (100, 1000)):
            continue
        if _oznaka_komada(n, r) or (metro and r not in (10, 100)):
            return r * q, b
    return None


def pakiranje(naziv: str | None, q: float | None, u: str | None,
              cijena: float | None, jedinicna: float | None,
              kategorija: str | None = None, lanac: str | None = None) -> tuple[float | None, str | None]:
    """(količina, 'g'|'ml'|'kom') ili (None, None); nemoguće veliko pakiranje (šifra, krivi upis) → (None, None).
    kategorija = kategorija lanca (category_raw), za rinfuzu; lanac = kod lanca (Metro prodaje kartone)."""
    kol, jed = _pakiranje(naziv, q, u, cijena, jedinicna, kategorija, lanac)
    if kol is not None and kol > (NAJVECE_PAKIRANJE if jed != "kom" else 100_000):
        return None, None
    return kol, jed


def _pakiranje(naziv: str | None, q: float | None, u: str | None,
               cijena: float | None, jedinicna: float | None,
               kategorija: str | None = None, lanac: str | None = None) -> tuple[float | None, str | None]:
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

    # 0. krmivo i žitarice u vreći bez mase u nazivu (ili je jedina masa paleta): „N/1" je vreća od N kg, ne N komada
    #    („PŠENIČNO KRMNO BRAŠNO 30/1 (PAL810)", „MEKINJE 30/1 - PŠ.KRMNO BRAŠNO", „STOČNO BRAŠNO 30/1, FARINA (PALETA-810 KG)")
    if _KRMIVO.search(naziv) and (not kand or (_PALETA.search(naziv) and all(c[0] > NAJVISE_KG * 1000 for c in kand))):
        k = _KOSA.search(naziv.lower())
        if k and NAJMANJE_KG_KRMIVA <= int(k.group(1)) <= NAJVISE_KG:
            return float(int(k.group(1)) * 1000), "g"

    # 0a. upisani broj komada koji se slaže s nazivom („VREĆE 60L 15/1", q=15 kom) → komadi, ne litre
    kom_naziv, izvor_kom = _komada(naziv)
    if q and u == "kom" and q >= 2 and abs(q - round(q)) < 1e-9 and kom_naziv == round(q):
        return float(round(q)), "kom"

    # 0c. rinfuza bez količine u nazivu i bez upisane mase → 1 kg/l (vidi _RINFUZA)
    #     Isto kad „RINFUZA" piše u nazivu uz prodaju na kg/l, a cijene daju više od 1 kg („BATAK-ZAB. I DIO LEĐA
    #     RINFUZA", kategorija „PILETINA KOMADI", 3,09 € uz „0,49 €/kg" bio je 6,3 kg; 27.12.2026.). Manji komad je
    #     stvaran (Plodine „PAŠKA SKUTA RINFUZO" 12,99 € uz 18,56 €/kg = 0,7 kg u svim poslovnicama).
    if ((kategorija and _RINFUZA.search(kategorija))
            or (u in ("kg", "l") and _RINFUZA.search(naziv) and (dokaz is None or dokaz > 1050))) \
            and not kand and not kom_naziv and not (q and q > 0 and u in ("g", "kg", "ml", "l")):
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
            v = _visepak(naziv, kand, dokaz, lanac)
            if v:
                return round(v[0], 3), v[1]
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
            # „BRAŠNO 5/1" = 5 kg; osim kad cijena po kg kaže drugo („LUK LJUBIČASTI 4/1" 1,29 € uz 2,58 €/kg = 0,5 kg)
            if dokaz is None or dokaz > 0.3 * kom_naziv * 1000:
                return float(kom_naziv * 1000), ("ml" if _je_tekucina(naziv, u) else "g")
            return round(dokaz, 3), ("ml" if _je_tekucina(naziv, u) else "g")
        return float(kom_naziv), "kom"

    # 3b. jaja bez broja komada u nazivu: Lidl i Kaufland uz njih daju cijenu jednog jajeta, pa je omjer cijene i
    #     „cijene po jedinici" broj jaja, a upisana količina njihova masa u kg („Svježa jaja M" 0,59 · 1,85 € uz 0,19 €
    #     = 10 jaja, ne 9,7 kg; „Jaja iz podnog uzgoja, razred M" 1,044 · 4,39 € uz 0,24 € = 18 jaja; 27.12.2026.)
    if dokaz is not None and not kand and not kom_naziv and u in (None, "kom") and cijena \
            and _JAJA.search(naziv) and not _NISU_JAJA.search(naziv) \
            and not (u == "kom" and q and q >= 2 and abs(q - round(q)) < 1e-9):
        n = round(omjer)
        masa_ok = not (q and q > 0) or 35 <= q * 1000 / max(n, 1) <= 90   # g po jajetu
        if 2 <= n <= 60 and abs(omjer - n) <= 0.08 * n and 0.05 <= cijena / n <= 1.0 and masa_ok:
            return float(n), "kom"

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

    # 5b. riba bez mase u nazivu uz cijenu = cijena po jedinici je cijena po kg („LIGNJA PATAGONIKA C4 l" 8,79 €;
    #     web bi iz „C4 l" pročitao 4 litre)
    if omjer is not None and dokaz is None and not kand and _RIBA.search(naziv) and u in (None, "kg"):
        return 1000.0, "g"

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
