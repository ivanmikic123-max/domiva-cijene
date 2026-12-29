"""
Pravila koja ODBIJAJU (ili preusmjeravaju) povezivanje proizvoda sa sastojkom — dodatak uparivanju
u posalji_cijene.py.

Uparivanje nađe sastojak po aliasu („jabuka" u „JABUKA NEKTAR 1 L"); ova pravila kažu kad to ipak
nije taj sastojak. Bolje proizvod bez sastojka nego krivi proizvod na popisu za kupnju: popis bira
najmanji ukupni iznos, pa mali krivi proizvod (85 g krumpirovih štapića, 0,2 l gaziranog vina,
čaša za vino) lako pobijedi pravi.

Naziv proizvoda dolazi normaliziran (normaliziraj(): bez dijakritika, mala slova). „alias" su SVI
aliasi sastojka spojeni u jedan tekst: riječ bilo kojeg od njih nikad nije razlog za odbijanje
(„čaše" smiju u „Papirnate čaše", „rakija" u „TRAVARICA RAKIJA" za sastojak Rakija).
Provjera na stvarnim nazivima: test_pravila_uparivanja.py.
"""
import re

# Kategorije sastojaka (pom_kategorije.kod)
NEPREHRANA = {"folije-vrecice", "kupaonica-wc", "ljubimci", "osobna-higijena", "papirnata-galanterija", "podovi",
              "pranje-rublja", "pranje-sudja", "spuzve-krpe", "staklo-povrsine", "univerzalna-sredstva", "kucanstvo"}
SVJEZE = {"povrce", "voce", "voce-povrce", "svjeze-zacinsko-bilje"}
MESO = {"junetina", "piletina-puretina", "svinjetina", "meso-riba"}
RIBA = {"riba-plodovi-mora"}


def _r(*dijelovi):
    return re.compile("|".join(dijelovi))


# --- 1. Proizvod nije hrana (za sastojke koji jesu hrana) -------------------------------------
# „ČAŠA ZA BIJELO VINO", „PALETTE … TAMNA ČOKOLADA", „SJEME GARDEN PAPRIKA", „BRAŠNO KRMNO".
_NEHRANA_NAZIV = _r(
    r"\bcas[aei] za\b", r"\bset cas", r"\bcas[aei] na stalku", r"\bposipac za\b", r"^\W*posipac\b",
    r"\bkalup[a-z]* za\b", r"\bboj[ae] za kosu", r"\bpalette\b", r"\bgnojiv", r"\bvrelko\b",
    r"^\W*sjeme\b", r"\bsjemenje", r"\bkrmn",
    r"\bza (pse|psa|pas|psi|macke|mace|macka|mac|ptice|ribice|ljubimce|zivotinje|glodavce|kunice|perad|zamorc[a-z]*)\b",
    r"\bpseca\b", r"\bpasja\b", r"\bmacja\b", r"\bmacje\b",
    r"\bigrack", r"\bsvijec", r"\bdekor\b", r"\bdekorativ", r"\bdekoracij", r"\bukrasn", r"\bfigur", r"\bmagnet",
    r"\bprivjes", r"^\W*salic[ae]\b", r"\bsalic[ae] za\b", r"\btanjur", r"\bposude\b", r"\bposud[a-z]* za\b",
    r"\bzdjel", r"\btava\b", r"\blonac\b", r"\bnoz\b", r"\bdask[ae]\b", r"\bcjedil", r"\bkutij[a-z]* za\b",
    r"\bdrzac", r"\botvarac", r"\bsampon", r"\bsoap\b", r"\btek\W*sap\b", r"\bgel za tus", r"\btus gel", r"\bsapun",
    r"\bkrema za\b", r"\blosion", r"\bbalzam za", r"\bdezodor", r"\bparfem", r"\bosvjeziv", r"\bmirisn",
    r"\bomeksiv", r"\bdeterdz", r"\bmaramic", r"\bulosci", r"\bpelen", r"\btoaletn", r"\bza perilic", r"\bosvj\b",
    r"\bkozmet", r"\bkupka\b",
    r"\bpjena za\b", r"\bregenerator", r"\bza perilicu", r"\bza rublje", r"\bza sude\b", r"\bza pod\b",
    r"\bpijesak", r"\bpribor\b", r"\bsprej za\b", r"\bboja za\b", r"\bpoklon vrec", r"\bpoklon kutij",
    r"\bvrecic[ae] za\b", r"\bpodmetac", r"\bstalak", r"\bmlinac za\b", r"\bmjesalic", r"\bmadrac", r"\bumjetn",
    r"\bprotiv moljac", r"\bsquish",   # „EPIC SQUISH Maslac" je igračka
    r"\bza usne\b", r"\bza tijelo\b", r"\bmelem\b",   # „Maslac za usne", „Maslac za tijelo", „MELEM LIP MASLAC"
    r"\bstiropor", r"\bdeko\b", r"\bptic[aeiu]\b", r"\becover\b", r"\btab\b", r"\btablet",   # „JAJA STIROPOR", „DB ptica sjemenke", „ECOVER LIMUN 24 TAB"
    # hrana za ljubimce po marki („WHISKAS SM JANJETINA 300G" bio je Janjeći but), ukras za auto
    # („FELIX" je i kečap/majoneza/senf, „FELIX SOLIS" pjenušac — zato samo linije hrane za mačke)
    r"\bwhiskas\b", r"\bkitekat\b", r"\bfriskies\b", r"\bpedigree\b", r"\bsheba\b", r"\bpurina\b",
    r"\bcesar\b",   # „CESAR 150 G TELETINA/PERAD" (hrana za pse) bio je Teletina but (27.12.); OPG Cesarec ostaje
    r"\bza kupanje\b",   # „sol za kupanje" (Plodine) bila je sol (27.12.)
    r"\bchappi\b", r"\bfrolic\b", r"\bdreamies\b", r"\bvitakraft\b", r"\bbozita\b", r"\banimonda\b",
    r"\bfelix (?:\d+\s*g\s+)?(?:sensations?|play|party|agail|fantastic|crispies|soup|tasty)",
    r"\bza auto\b", r"\bsadnic",   # „HOBOTNICA DEK.ZA AUTO 20 CM", „SADNICA NEKTARINE" („DEK" Dr. Oetker je ukras za kolač)
)
# Vrećice sjemena po barkodu proizvođača: Eurospin ih prodaje s golim nazivom biljke („MRKVA", „RUKOLA",
# „TIKVICA", „PERŠIN", „MAĆUHICA", „CINIJA" — svaka 0,59 €), pa su ispadale povrće od 0,59 €/kg (27.12.2026.).
SJEMENJE_EAN = ("8001553",)


def je_sjemenje(ean) -> bool:
    e = str(ean or "")
    return any(e.startswith(p) for p in SJEMENJE_EAN)


# Mjere predmeta („14x5 cm") — ali „TORTILLA 8X20cm 320 g" je hrana (8 komada promjera 20 cm).
_MJERE = re.compile(r"\b\d+(?:[.,]\d+)?\s*x\s*\d+(?:[.,]\d+)?\s*cm(?![a-z])")
_TEZINA = re.compile(r"\d\s*(g|gr|kg|ml|l|dl|cl)\b")
# Kategorija lanca koja kaže da proizvod nije hrana (Ribola, Studenac, Tommy, Stridon… je imaju).
_NEHRANA_KATEGORIJA = _r(
    r"sjeme\b", r"sjemena\b", r"sjemenar", r"sjemensk", r"za sjetvu", r"sadnic", r"boj[ae] za kosu", r"kozmet",
    r"neprehran", r"igrack", r"posud", r"\bcas[ae]\b", r"oprem[ae]",
    r"pomagal", r"hrana za", r"zivotinj", r"ljubim", r"gnojiv", r"kucansk", r"za kucanstvo", r"galanter",
    r"dekor", r"cvijec", r"svijec", r"tekstil", r"higijen", r"deterd", r"ciscen", r"papirnat", r"tanjur",
    r"staklen", r"garnitur", r"\balat", r"\bvrt", r"bastens", r"njega", r"\bkosa\b", r"parfem", r"pribor",
)

# --- 2. Vrsta proizvoda koja nije sastojak, BILO GDJE u nazivu ---------------------------------
# „JABUKA NEKTAR", „KRUMPIR ŠTAPIĆI", „RAJČICA UMAK", „BANANA ČOKOLADNA", „MASLAC OD KIKIRIKIJA".
# Riječi vrste ispred aliasa već odbija je_okus() u posalji_cijene.py; ovdje i iza njega.
_VRSTA = _r(
    r"\bnekta", r"\bsok\b", r"\bsokovi\b", r"\bnapit", r"\bsirup", r"\blimunad", r"\bsmoothie",
    r"\bgazira", r"\bpjenus", r"\bspritz",
    r"\bjastucic", r"\brolls?\b", r"\bledolett", r"\bmjesav", r"^\W*brasno\b", r"\bpunil", r"\bsmjes[ai]\b",
    r"\bmjes\b", r"\bsnack", r"\bpouch\b", r"\bfrutabel", r"\bmarinad", r"\bmargarin", r"\bmarg\b", r"\bmargo\b",
    r"\bstapic", r"\bcips\b", r"\bchips\b", r"\bflips\b", r"\bsmoki\b", r"\bkokic", r"\bkreker", r"\bgrick",
    r"\bumak", r"\bnamaz", r"\bpreljev", r"\bpastet", r"\bpesto\b", r"\bkecap", r"\bmajonez",
    r"\bkolac\b", r"\bkolaci\b", r"\bkolacic", r"\btorta\b", r"\bkeks", r"\bvafl", r"\bvafel", r"\bkroas",
    r"\bkrafn", r"\bnapolitank", r"\bmuffin", r"\bbiskvit", r"\bstrudl", r"\bsavijac",
    r"\bbombon", r"\bbomb\b", r"\blizal", r"\bzvak", r"^\W*zv\b", r"\bkaramel", r"\bcokoladn", r"\bu cokoladi",
    r"\bcokol\b", r"\bcok\b", r"\bpraline", r"\bdesert", r"\bpuding", r"\bsladoled", r"\bkrem sir", r"\bkrem\b",
    r"\bkrema\b", r"\bkremom\b", r"\bjogurt", r"\bjogur\b", r"\bkefir", r"\bmusli", r"\bzitaric", r"\bzitne",
    r"\bpahulj", r"\bkasa\b", r"\bkasica",
    r"\bdzem", r"\bmarmelad", r"\bpekmez", r"\bkompot", r"\bkandir",
    r"\bjuha\b", r"\bjuhe\b", r"\bjuhu\b", r"\btemeljac", r"\bpire\b", r"\bsalata\b", r"\bburek", r"\bpita\b",
    r"\bpizza", r"\bgotov", r"\bjelo\b", r"\bcarbonar", r"\bbolognes", r"\bdinstan", r"\bporcij",
    r"\bsa? (sirom|umakom|mesom|piletinom|tunom|sunkom|rizom|mrkvom|povrcem|krumpirom|kobasicom|noklicama|njokima|"
    r"tjesteninom|palentom|slagom)\b",   # složeno jelo
    r"\bpeanut butter", r"\bmaslac od\b", r"\bresetk", r"\brestk",
    # punjena tjestenina i čips („RAVIOLI AURELIA KOZJI SIR" nije Kozji sir, „LAYS LJUTA PAPRIKA" nije začin);
    # sastojci Ravioli, Tortellini, Kaneloni, Njoki tu riječ imaju u aliasu, pa njima ostaje
    # (ne „lazanj": „ISTARSKE LAZANJICE" su tagliatelle; ne „chio": Chio prodaje i orašaste plodove i perece)
    r"\bravioli", r"\btortel", r"\bkanelon", r"\bnjok", r"\blays\b", r"\bpringles\b",
)
# Uz koje sastojke koja riječ vrste NIJE drugi proizvod (krafna s marmeladom je krafna,
# kompot od ananasa je ananas u konzervi, juha „krem od vrganja" je juha iz vrećice…).
_SLATKO = (r"cokol|cok|cokoladn|u cokoladi|krem|krema|kremom|vafl|vafel|karamel|preljev|praline|keks|biskvit|desert|"
           r"bombon|bomb|jogur|zitaric|zitne")
_DOPUSTENO_PO_KATEGORIJI = {
    "keksi": _SLATKO,
    "cokolada-bomboni": _SLATKO,
    "sladoled": _SLATKO + r"|torta",
    "peciva": _SLATKO + r"|marmelad|dzem|pekmez|namaz",
    "kruh": r"zitaric|zitne",
    "sokovi": r"nekta|sok|sokovi|napit|gazira|limunad|smoothie|spritz",
    "voda": r"gazira|sok|limunad",
    "konzervirano": r"kompot|sirup|salata|pizza|snack",
    "umaci-dodaci": r"krem|krema|zitaric|pizza|majonez|kecap|umak",
    "kava-caj": r"krem|krema",
    "alkoholna-pica": r"gazira|pjenus|spritz",
    "maslac-margarin": r"margarin|marg|margo|jogurt",
    "povrce": r"snack", "voce": r"snack", "voce-povrce": r"snack",
    "brasna-i-smjese": r"mjesav|brasno|smjes|mjes|krem|krema|puding|kolac|kolaci|kolacic|torta|krafn|keks|biskvit|pizza|kruh|"
                       r"njok",   # „CAPUTO BRAŠNO TJEST./NJOKI"
}
_DOPUSTENO_PO_KATEGORIJI = {k: re.compile(r"^(" + v + r")") for k, v in _DOPUSTENO_PO_KATEGORIJI.items()}
# U ovim kategorijama dopuštena riječ smije stajati samo IZA aliasa („ČOKOLADA S KEKSOM" je čokolada,
# „KEKS … TAMNA ČOKOLADA" i „PRALINE TAMNA ČOKOLADA" nisu).
SAMO_IZA_ALIASA = {"cokolada-bomboni"}
# Kategorije u kojima je okus sama bit proizvoda: grickalice, hrana za bebe → pravilo 2 ne vrijedi.
BEZ_PRAVILA_VRSTE = {"slane-grickalice", "hrana-za-bebe"}
# Oblici u kojima riječ vrste ne znači drugi proizvod.
_VRSTA_IZUZECI = _r(r"\bmoj kolacic\b", r"\bla bomba\b", r"\bbez arom", r"\bprirodn[a-z]* arom", r"\bdodatak jelima")

# Začinjeno / s aromom: drugi proizvod, osim kad je sastojak i sam začin, piće, grickalica…
_ZACINJENO = _r(r"\bzacinj", r"\bzacinsk", r"\bzacinim", r"\bzacinom", r"\bzacin\b", r"\barom")
BEZ_PRAVILA_ZACINA = {"zacini", "svjeze-zacinsko-bilje", "kava-caj", "alkoholna-pica", "slane-grickalice",
                      "sokovi", "voda", "hrana-za-bebe", "umaci-dodaci"}
# „s okusom" nije obična namirnica (Ivan 27.12.2026.): „MASLINOVO ULJE S OKUSOM TARTUFA", „JOGURT OKUS KOKOS",
# „MLIJEKO FIT OKUS VANILIJA", „KUKURUZNE PAHULJICE S OKUSOM KAKAA". Ne vrijedi gdje je okus dio proizvoda
# (bomboni, keksi, sladoled, puding, peciva) ni za liniju „OKUSI MEDITERANA" (Plodine).
_OKUS = _r(r"\bokus(?!i mediteran)")
# Ulje s dodatkom (začinsko ulje): „ULJE MASLINOVO … S ČEŠNJAKOM / S BOSILJKOM", „MASLINOVO ULJE CRNI TARTUF"
# — ne „S PUMPICOM", ni Sparova marka „S BUDGET".
_ULJE_S_DODATKOM = _r(r"\btartuf", r"\btart\b", r"\b(?:chili|cili|peperonc[a-z]*|paprik[a-z]*)\b",
                      r"\bsa? (?:cesnjak|bosiljk|ruzmarin|limun|cili|chili|ljut|papri|origan|timijan|kadulj|zacin)")
# Ambalaža na početku naziva je proizvod sama za sebe: „BOCA MARASCA 750ML-HRVATSKO MASLINOVO ULJE" (prazna boca),
# „POSUDA ZA TEKUĆI SAPUN", „POSUDA ACRYL 28X28X5 MESN FETA SIR", a set dvaju sastojaka je posuđe ili poklon
# („SET MLIJEKO I ŠEĆER", „SET ZA ULJE I OCAT") (Ivan 27.12.2026.). Vrijedi i za neprehranu.
_SPREMNIK = _r(r"^\W*(?:\d[\d,.]*\s*[a-z]*\s+)?(?:boc[ae]|bocic[ae]|posud[a-z]*|dozator[a-z]*|cas[ae]|casic[ae])\b",
               r"^\W*set\s+(?:za\s+)?[a-z]+\s+i\s+[a-z]+")
BEZ_PRAVILA_OKUSA = BEZ_PRAVILA_ZACINA | {"cokolada-bomboni", "keksi", "sladoled", "brasna-i-smjese", "peciva"}

# Riječi koje za pojedini sastojak znače drugi proizvod iste marke („PAPRIKA SLATKA VEGETA MAESTRO"
# je mljevena paprika, „VEGETA GRILL MARINADA" je marinada, ni jedno nije Vegeta).
_ISKLJUCENJA = {
    "vegeta": re.compile(r"\b(maestro|maes|marinad|mirodij|usitnj|stakl|posipac|pasta|persin|cesnjak|bosilj|"
                         r"mazuran|origano|timijan|ruzmarin|lovor|kopar|paprika|papar|kurkum|djumbir|dumbir)"),
    # glatko brašno u receptu je bijelo pšenično (T-400…T-700, tip 0/00, manitoba, za pizzu);
    # crno, graham, pirovo, bezglutensko, bademovo… je drugo brašno
    "brasno_glatko": re.compile(
        r"\b(crn[aoi]?|ostr[a-z]*|graham|integ[a-z]*|intg|int|pir|pirov[a-z]*|spelt[a-z]*|jecm[a-z]*|zob[a-z]*|razen[a-z]*|"
        r"heljd[a-z]*|kuk|kukur[a-z]*|riz[a-z]*|slanut[a-z]*|lecin[a-z]*|soj[a-z]*|badem[a-z]*|ljesnj[a-z]*|"
        r"kokos[a-z]*|ora[hs][a-z]*|pistac[a-z]*|kesten[a-z]*|buc[a-z]*|konoplj[a-z]*|lan|lanen[a-z]*|chia|"
        r"tapiok[a-z]*|krumpir[a-z]*|banan[a-z]*|rogac[a-z]*|amarant[a-z]*|kvinoj[a-z]*|quinoa|proso|prosen[a-z]*|lana|"
        r"teff|bez gl[a-z]*|bezglut[a-z]*|b\.g|gluten[a-z]*|mix|schar|schaer|durum|semol[a-z]*|smjes[a-z]*|"
        r"mjes[a-z]*|punozrn[a-z]*|pun\.? ?zrn[a-z]*|krusn[a-z]*|tamn[a-z]*|polubijel[a-z]*|"
        r"t\W*(?:8|9)\d\d|t\W*1\d\d\d|tip\W*1\d\d\d|1100|1600|850)\b"),
    "maslac": re.compile(r"\b(pistac[a-z]*|kikir[a-z]*|badem[a-z]*|ljesnj[a-z]*|lesnj[a-z]*|indijsk[a-z]*|ora[hs][a-z]*|"
                         r"kakao|shea|karite|kokos[a-z]*|sezam[a-z]*|tahini|peanut|baklav[a-z]*|kesten[a-z]*|"
                         r"toast|tost|kukuruz[a-z]*|chio|kokic[a-z]*|tartuf[a-z]*|madeleine|protein[a-z]*|karam[a-z]*|"
                         r"light|tricetvrt[a-z]*)\b"),
    # „SV.KOŽICE RFS PIK" su svinjske kožice (kožice → kozice bez kvačica), ne škampi
    "skampi": re.compile(r"\b(sv\b\W*kozic[a-z]*|svinj[a-z]*)"),
    "papirnate_maramice": re.compile(r"\b(vl|vlazn[a-z]*|mokr[a-z]*|baby|bebe|intim[a-z]*|kamilic[a-z]*)\b"),
    # „SPUŽVICA ZA KUPANJE" je za tijelo, ne za suđe (27.12.2026.)
    "spuzva_za_sudje": re.compile(r"\b(za kupanje|za tijelo|za lice|za sminku|kupaonsk[a-z]*)\b"),
    # jaja u receptu su prava jaja; ukrasna („SET 6 KOM ŠARENI", „ZA OSLIKAVANJE 6 cm", „PVC", „VISEĆA 3D", „MINI U VREĆ.
    # F4x6 cm"), čokoladna („OVETTI", „LINDOR", „BUNNY STAR"), tekuća/pasterizirana i „Mjerač za kuhanje jaja" nisu (27.12.2026.)
    # („ZA BOJANJE 6/1" 0,90 € su ukrasna)
    "jaja": re.compile(r"(\b(?:set|saren[a-z]*|veseli|visebojni|oslikavanj[a-z]*|pvc|visec[a-z]*|3d|mjerac|"
                       r"uskr[a-z]*|cokol[a-z]*|ovetti|lindor|golden|plisanac|bunny|asorted|assortiti|mini[a-z]*|ukv|"
                       r"tekuc[a-z]*|zumanjak|pasteriz[a-z]*|plastic[a-z]*|zecev[a-z]*|sort[a-z]*|boj[a-z]*|punjen[a-z]*|staklen[a-z]*)\b|\d\s*cm\b)"),
    # rum za kolače je pravi rum; „RUM COLA", „RUM CREAM", „RUM KOKOS" (bomboni/liker), „RUM ŠEĆER" (aroma) nisu
    "rum": re.compile(r"\b(cola|coca|mix|cream|krem[a-z]*|punch|kokos[a-z]*|wafers?|bar|kugl[a-z]*|draz[a-z]*|stangl[a-z]*|"
                      r"sec[a-z]*|arom[a-z]*|cok[a-z]*|choco[a-z]*|praline|bombon[a-z]*|desert[a-z]*|malibu|mojito)\b"),   # Malibu je liker
    # čokolada za kuhanje je obična tamna ili „za kuhanje"; s lješnjacima, đumbirom, kokosom, okusom ili punjenjem
    # je čokolada za jelo, a medenjaci, vruća čokolada (napitak), Toblerone i lisnato tijesto nisu čokolada
    "cokolada_za_kuhanje": re.compile(
        r"\b(ljesnj[a-z]*|lesnj[a-z]*|badem[a-z]*|pistac[a-z]*|kokos[a-z]*|djumbir[a-z]*|dumbir[a-z]*|naran[a-z]*|"
        r"ment[aeiou][a-z]*|mint[a-z]*|sol|soli|karamel[a-z]*|riz[aeiu]?|rizom|kupin[a-z]*|malin[a-z]*|jagod[a-z]*|visnj[a-z]*|"
        r"brusnic[a-z]*|grozdic[a-z]*|ora[hs][a-z]*|kikirik[a-z]*|keks[a-z]*|rum|liker[a-z]*|kav[aeiu]|kavom|chili|cili|"
        r"cimet[a-z]*|vanilij[a-z]*|krem[a-z]*|punjen[a-z]*|nugat[a-z]*|komadic[a-z]*|medenjac[a-z]*|vruc[a-z]*|"
        r"napit[a-z]*|toblerone|ferrero|rocher|lisnat[a-z]*|"
        r"bijel[a-z]*|blanc|white|mlijecn[a-z]*|topl[a-z]*|kugl[a-z]*|mozart|lindor|mousse|borovnic[a-z]*|"
        r"marcipan[a-z]*|jaj[a-z]*|uskrs[a-z]*|zitar[a-z]*|mix|bad|bang|bng)(?![a-z])"),   # (?![a-z]): i „s rižom200g"
    # pregled najjeftinijih proizvoda u cijeloj Hrvatskoj (cijena jela, 26.12.): krivi proizvodi pod istim imenom
    "papar_crni": re.compile(r"\b(set|solnic[a-z]*|mlin[a-z]*|posud[a-z]*|cm)(?![a-z])"),   # „SET ZA SOL I PAPAR 10.5 cm"
    "muskatni_orascic": re.compile(r"\b(vin[aoe]?|momjan[a-z]*|kozlovic|zut[aio]|ruz[aiu]|polusuh[a-z]*|slatk[a-z]*|"
                                   r"desertn[a-z]*|pjenus[a-z]*|0[.,]\d+(?!\d|\s*(?:kg|g)\b))(?![a-z])"),   # „MUŠKAT MOMJANSKI 0.5" je vino
    # „U PANKO PANADI"; „KOMADI PETELJKE … GIANA" je konzerva bez riječi „konzerva" (ostale konzerve preusmjerava uzi_sastojak)
    "gljive_sampinjoni": re.compile(r"\b(panad[a-z]*|panko|pohan[a-z]*|punjen[a-z]*|rizot[a-z]*|peteljk[a-z]*|giana)\b"),
    "puding_prah": re.compile(r"\b(slag[a-z]*|cupic[a-z]*|casic[a-z]*|protein[a-z]*|danett[a-z]*|monte|"
                              r"1[02579]5\s*g|200\s*g|\d\s*x\s*\d+\s*g)(?![a-z])"),   # gotov puding u čašici
    "lesnjak": re.compile(r"\b(cokolin[a-z]*|cokol[a-z]*|kakao|liker[a-z]*|arom[a-z]*|kiflic[a-z]*|roscic[a-z]*|kandi|tortic[a-z]*|"
                          r"hit|dorina|mond|samo ti|twix|milka|syoss|manner|krokant|prutic[a-z]*|nadjev[a-z]*|respect)\b"),   # „LJEŠNJAK ČOKOLINO" su žitarice
    "orah": re.compile(r"\b(kokos[a-z]*|brazil[a-z]*|pekan[a-z]*|indijsk[a-z]*|makadam[a-z]*|kikirik[a-z]*|muskat[a-z]*|"
                       r"liker[a-z]*|orahovac|kiflic[a-z]*|ljusc[a-z]*|milic|nadjev[a-z]*|oblatn[a-z]*|prutic[a-z]*|pecan|seifer)\b"),
    # „ORAH KOKOSOV", „Kokos orah"; orah u ljusci je pola ljuska, a kiflice i nadjev nisu orah
    "limun": re.compile(r"\b(radensk[a-z]*|studen[aeiu]?|jamnic[a-z]*|vod[aeiu]|mineraln[a-z]*|caj[a-z]*|ice|tea|tonic|"
                        r"cedevit[a-z]*|bombon[a-z]*)\b"),   # „RADENSKA LIMUN 1,5", „STUDENA LIMUN"
    "jabuka": re.compile(r"\b(pago|vindi|fis|stakl[a-z]*|slim|susen[a-z]*|suh[aei]|ocat|kriske|cedevit[a-z]*|"
                         r"0[.,]\d+(?!\d|\s*(?:kg|g)\b))"),   # „PAGO JABUKA 0,2STAKLO", „VINDI JABUKA 1/1 SLIM" su sok; „0,75 kg" ostaje
    "kakao": re.compile(r"\b(lumpi|chocomilk|choco|instant|napit[a-z]*|granul[a-z]*|cokolino|nesquik|benco|ovomaltin[a-z]*|"
                        r"kakao krem[a-z]*|zitaric[a-z]*|moto|benquick|expres[a-z]*|ekspres|barcaffe|hot mix|dolce gusto|starbucks|"
                        r"rolic[a-z]*|kolutic[a-z]*|prelj[a-z]*|brundo|secerom|jm|mt)\b"),   # „KAKAO LUMPI" je napitak, „MOTO KAKAO 576 g" keks
    "jogurt": re.compile(r"\b(jogobell[a-z]*|vocn[a-z]*|jagod[a-z]*|banan[a-z]*|breskv[a-z]*|visnj[a-z]*|borovnic[a-z]*|"
                         r"malin[a-z]*|vanilij[a-z]*|cokolad[a-z]*|musli|zitaric[a-z]*|protein[a-z]*)\b"),   # voćni jogurt
    # mak za kolače je zrno ili mljeveni; „MAK NADJEV", „MAK KOCKA", „MAK GIBANICA", „MAK BUKETIĆ" nisu
    "mak": re.compile(r"\b(nadjev[a-z]*|kock[a-z]*|gibanic[a-z]*|buketic[a-z]*|strudl[a-z]*|savijac[a-z]*|kolac[a-z]*|"
                      r"rolad[a-z]*|cvijet[a-z]*|sjeme za sadnju)\b"),
    # pregled svih 508 recepata na live (26.12. navečer): krivi proizvodi pod istim imenom
    "gljive_vrganji": re.compile(r"\b(tartuf[a-z]*|rizot[a-z]*|tjestenin[a-z]*)\b"),   # „TARTUFI I VRGANJI 130 g ZIGAN" (17 €)
    "ljuta_paprika": re.compile(r"\b(peppadew|rinfuz[a-z]*|zut[aeio]?|kisel[a-z]*|ukiselj[a-z]*|punjen[a-z]*|filet[a-z]*|"
                                r"pecen[a-z]*|babur[a-z]*|rog[ae])\b"),   # „PAPRIKA PEPPADEW LJUTA ZUTA RINFUZO 3 KG", „DALM.PAPRIKA ŽUTA LJUTA"
    "zelena_salata": re.compile(r"\b(rajcic[a-z]*|kukuruz[a-z]*|krastav[a-z]*|mix|mijesan[a-z]*|rukol[a-z]*|radic[a-z]*|"
                                r"matovil[a-z]*|kupus[a-z]*|mrkv[a-z]*)\b"),   # „ZELENA SALATA SA RAJČICOM 1 kg"
    "balzamicni_ocat": re.compile(r"\b(krem[a-z]*|crema|cream|glaz[a-z]*|glassa|redukc[a-z]*|perl[a-z]*|biser[a-z]*)\b"),   # „Aceto Balsamico krema"
    # Maraska je tvrtka (Amaro, Borovnichka, Pelinkovac, Cherry Brandy…): Maraschino je samo proizvod koji to piše
    "maraschino": re.compile(r"^(?!.*\b(?:marasch|maraskin))(\S+)"),
    # čips pod imenom umaka ili tortilje („CHIO KROKI KROKET KETCHUP", „CHIO TORTILLA HOT SAUCE")
    "kecap": re.compile(r"\b(chio|kroki|kroket|cubics|tip top|smoki|flips|grick[a-z]*)\b"),
    "tortilje": re.compile(r"\b(chio|chips|cips|nacho[a-z]*|cheese|salted|hot sauce)\b"),
    "tabasco": re.compile(r"\b(chio|tortill[a-z]*|dip|salsa(?! picante)|chips|cips|bbq|barbecue|kebab[a-z]*|slatk[a-z]*|sweet|mango|"
                          r"burger[a-z]*|gyros|majonez[a-z]*)\b"),   # „TABASCO SALSA PICANTE" ostaje
    "instant_kava": re.compile(r"\b(\d\s*u\s*1|cappuccino|capuccino|kapucin[a-z]*|latte|mocha|frappe|cokolad[a-z]*|"
                               r"vanilij[a-z]*|karamel[a-z]*|ljesnj[a-z]*|irish|mix)(?![a-z])"),   # „KAVA INSTANT 3U1"
    # recepti iz kuharica (28.12.2026.): novi sastojci i krivi proizvodi pod istim imenom
    "konjak": re.compile(r"\b(cherry|liker[a-z]*|pastet[a-z]*|pralin[a-z]*|cok[a-z]*|bombon[a-z]*|cola|mix|arom[a-z]*)\b"),
    "vermut": re.compile(r"\b(cok[a-z]*|espresso|mix|koktel[a-z]*|prosecc?o?|asti|pjenus[a-z]*|fiero|rose|cas[ae]|casic[a-z]*)\b"),
    # u receptu je meso bez kosti: „KUNIĆ S GLAVOM", „KUNIĆ POLOVICA", „KUNIĆ 1-17% FANON" (hrana za kuniće) nisu
    "kunic": re.compile(r"\b(glav(?:om|e|a)|polovic[a-z]*|cijel[a-z]*|cetvrt[a-z]*|rasjecen[a-z]*|pel[a-z]*|pojilic[a-z]*|fanon|tsh|"
                        r"pet|pawer|mack[a-z]*|cat|mini|\d+\s*%)(?![a-z])"),
    "veprovina": re.compile(r"\b(bresaol[a-z]*|tartuf[a-z]*|lovsk[a-z]*)\b"),
    "srnetina": re.compile(r"\b(adv[a-z]*|training|kalup[a-z]*|cm|led|drven[a-z]*|beton[a-z]*)\b"),
    "jeletina": re.compile(r"\b(pivo|cm|led|ker[a-z]*|bozic[a-z]*)\b"),
    "konjetina": re.compile(r"\b(balz[a-z]*|gel|vin[aou]|gnojiv[a-z]*|kreker[a-z]*)\b"),
    "grdobina": re.compile(r"\b(glav[a-z]*|obraz[a-z]*|jetr[a-z]*)\b"),
    "sabljarka": re.compile(r"\b(cijel[a-z]*|glav[a-z]*|carpacc[a-z]*)\b"),
    # „BAKALAR NA BIJELO", „BAKALAR BIANCO", „OSLIĆ A LA BAKALAR" su gotov namaz; suhi i sušeni je svoj sastojak
    "bakalar": re.compile(r"\b(bijel[a-z]*|bianco|mantecat[a-z]*|tartufin[a-z]*|pikantin[a-z]*|crema|mamma|della|varivo|burger[a-z]*|"
                          r"wanpy|cat|oslic[a-z]*|mjehur[a-z]*|glav[a-z]*|mediteransk[a-z]*|komsuhi|suh[iaou]|sus[a-z]*|pres[a-z]*)\b"),
    "bakalar_suhi": re.compile(r"\b(bijel[a-z]*|bianco|mantecat[a-z]*|tartufin[a-z]*|crema|varivo|mjehur[a-z]*|ulj[eu])\b"),
    "kobasica": re.compile(r"\b(buddy|susenj[a-z]*|parizer[a-z]*|pil|extra|pilec[a-z]*|purec[a-z]*|puret[a-z]*|posebn[a-z]*|zacin[a-z]*|vege|vegan[a-z]*|vegetarij[a-z]*|"
                           r"slatk[a-z]*|cok[a-z]*|pas|pse|psi)\b"),
    "kobasica_kranjska": re.compile(r"\b(pilec[a-z]*|purec[a-z]*|puret[a-z]*|zacin[a-z]*|vege|vegan[a-z]*|vegetarij[a-z]*|posn[a-z]*|"
                                    r"sir|sirom|top)\b"),
    # narezani ili na vagu; „PRŠUT S KOSTI", „ZA SUŠENJE", „OSTACI NAREZIVANJA" i kockice nisu kriške za recept
    "prsut": re.compile(r"(?<!bez )\bkosti?\b|\b(sk|koljenic[a-z]*|susenj[a-z]*|neobrad[a-z]*|ostac[a-z]*|okrajc[a-z]*|kraj[a-z]*|kock[a-z]*|vrsak|polovic[a-z]*|cijel[a-z]*|krek[a-z]*|cips|grisin[a-z]*|sir|sirom|maslin[a-z]*|kruh[a-z]*)\b"),
    "janjetina_but": re.compile(r"\b(do \d+\s*kg|tomi|mp|sp|trup[a-z]*|glav[a-z]*|buddy|gourmet|iznutric[a-z]*|jetr[a-z]*|dog|cat|pas|pse|psi)\b"),
    # recepti traže meso bez kosti; „ZA SUŠENJE" je cijeli but
    "svinjetina_but": re.compile(r"(?<!bez )\bkosti\b|\b(sk|mljeven[a-z]*|susenj[a-z]*|koljenic[a-z]*|kozom)\b"),
    "svinjetina_lopatica": re.compile(r"(?<!bez )\bkosti\b|\b(sk|mljeven[a-z]*|susenj[a-z]*|koljenic[a-z]*|kozom)\b"),
    # šlag u prahu su vrećice 36–170 g; „ŠLAG FIX" je učvršćivač, a „ŠLAG PJENA BRZO & FINO 250 g" gotovo vrhnje
    "sladoled_prah": re.compile(r"\b(fix|slagfix|ucvrsc[a-z]*|fino|president|debic|dukat|pdt|profi|vasiljev|[2-9]\d0\s*g)(?![a-z])"),
    "ananas_konzerva": re.compile(r"\b(suh[aeiou]?|susen[a-z]*|kandir[a-z]*|sok[a-z]*|nektar[a-z]*)\b"),
    "ruzmarin_suhi": re.compile(r"\b(insalata|biljk[a-z]*|tegl[a-z]*|lonc[a-z]*|med|kob|kobas[a-z]*|sir|sirom|voda|svjez[a-z]*)\b"),
    "dzem_sljiva": re.compile(r"\b(jabuk[a-z]*|visnj[a-z]*|marelic[a-z]*|cimet[a-z]*|cok[a-z]*|knedl[a-z]*|zut[aeiou]|11\s*kg)\b"),
    "preljev_za_torte": re.compile(r"\b(crv|crven[a-z]*|jagod[a-z]*|cok[a-z]*|karamel[a-z]*|vanil[a-z]*|malin[a-z]*)\b"),
    "pappardelle": re.compile(r"\b(ragu[a-z]*|umak[a-z]*|gotov[a-z]*|punjen[a-z]*)\b"),
    "nar": re.compile(r"\b(dukatos|poli|jogurt[a-z]*|sok|caj[a-z]*)\b"),
    "kadulja_svjeza": re.compile(r"\b(past[a-z]*|theiss|tbl|caj[a-z]*|bombon[a-z]*)\b"),
    # „PAPRIKA REZANA 670 g ZORELA" je kisela, a pečena, smrznuta i svježe rezana nije
    "kisele_paprike": re.compile(r"\b(pec|pecen[a-z]*|smrz[a-z]*|zamrz[a-z]*|frozen|pinguin|dimljen[a-z]*|mljeven[a-z]*|svjez[a-z]*|"
                                 r"delikates[a-z]*|sirovin[a-z]*|rezana n|paprika zelena rezana$)\b"),
    "borovica": re.compile(r"\b(borovnic[a-z]*|orbit|gran[ae]|dzem[a-z]*|sok|rakij[a-z]*|svijec[a-z]*|casi|ulje|eteric[a-z]*)\b"),
    "cikorija": re.compile(r"\b(kav[a-z]*|franck?|instant|mljeven[a-z]*|napit[a-z]*|bianka|radic[a-z]*|presadnic[a-z]*|dalmat[a-z]*|"
                           r"kudrav[a-z]*|djecj[a-z]*|psi|pse|friskies)\b"),
}
# Svježe voće pod imenom pića („JUICY BOROVNICA 0.195", „JANA JAGODA-GUAVA 0.5", „VINDI VIŠNJA 1/1 SLIM")
_PICE_OD_VOCA = re.compile(
    r"\b(pago|vindi|fis|jana|juicy|cedevit[a-z]*|cappy|granini|rauch|fructal|happy|studen[aeiu]?|jamnic[a-z]*|radensk[a-z]*|"
    r"vod[aeiu]|mineraln[a-z]*|stakl[a-z]*|slim|ravni|cep|limenk[a-z]*|tea|caj[a-z]*|tonic|schweppes|fanta|sprite|cola|"
    r"nektar(?!in)[a-z]*|napit[a-z]*|sok(?:a|u|om|ovi|ova)?|smoothie|0[.,]\d+(?!\d|\s*(?:kg|g)\b))(?![a-z])")
# („STUDENA" je voda, „VOĆARNA STUDENAC" je trgovina; „NEKTARINA" nije nektar; „NARANČA ZA SOKOVNIK" je naranča)
# Voće kao okus slatkiša, sladoleda ili napitka, e-cigareta i biljka u tegli: kad lanac liniju upiše kao marku
# („CHOCO BANANA" Tommy, „MACHO" Ledo, „VUSE", „Musa"), voće ispadne prva riječ naziva i par bude „siguran" (27.12.2026.)
_SLATKO_OD_VOCA = re.compile(
    r"\b(choco|coko|cok|cokolad[a-z]*|krem[a-z]*|kakao|sladoled[a-z]*|crunch|zvak[a-z]*|guma|bombon[a-z]*|puding[a-z]*|"
    r"liker[a-z]*|vuse|ice|\d+\s*mg|keramik[a-z]*|tegl[a-z]*|lonc[a-z]*|macho|lactel|musa|split)(?![a-z])")
_VOCE_NIJE = re.compile(f"(?:{_PICE_OD_VOCA.pattern})|(?:{_SLATKO_OD_VOCA.pattern})")
for _kod in ("ananas", "aronija", "banana", "borovnica", "breskva", "dinja", "dunja", "grejp", "grozde", "jabuka_zelena",
             "jagoda", "kivi", "klementina", "kruska", "kupina", "limeta", "lubenica", "malina", "mandarina", "mango",
             "marelica", "nar", "naranca", "nektarina", "ogrozd", "papaja", "pomelo", "ribiz", "sljiva", "smokva",
             "tresnja", "visnja"):
    _ISKLJUCENJA.setdefault(_kod, _VOCE_NIJE)

# --- 3. Svježe voće, povrće i bilje: prerađeni oblik ------------------------------------------
# „PAPRIKA ZAČIN 100 G", „ČEŠNJAK GRANULAT", „RAJČICA KONCENTRAT", „PAPRIKA FILET", „BANANA CHIPS".
_PRERADJENO = _r(
    r"\bgranul", r"\bgran\b", r"\bmljev", r"\bmlj\b", r"\bprah", r"\bsusen", r"\bsus\b", r"\bosusen", r"\bpolusus",
    r"\bdehidr", r"\bliofil", r"\bkoncentr", r"\bkonc\b", r"\bkonce\b", r"\bpelat", r"\bpasir", r"\bpas\b",
    r"\bsjeckan", r"\bpulp", r"\bfilet", r"\bfil\b", r"\bpecen", r"\bpunjen", r"\bpunj\b", r"\bsmrz", r"\bzamrz",
    r"\bkisel", r"\bukiselj", r"\bsalamur", r"\bajvar\b", r"\bkonzerv", r"\blimenk", r"\bu ulju\b", r"\bsteriliz",
    r"\bekstrakt", r"\bcaj\b", r"\bokus", r"\bocat\b", r"\bpahulj", r"\bmrvic", r"\bbrasno\b", r"\bsjemenk",
    r"\bkotany", r"\bnadalin", r"\baleva\b", r"\bsafram", r"\bmaestro\b", r"\bmistraz", r"\bderma\b", r"\bluxor\b",
    r"\bbosko\b", r"\bvegeta\b", r"\bsjeme", r"\bsj\b", r"\bsuh[aeiou]?\b",   # „SMOKVA SUHA" nije svježa smokva
    r"\busitnj", r"\bu zrnu\b",   # „KLC.Bosiljak usitnjeni 10g" je suhi začin, „KLC.Korijandar u zrnu" sjemenke
    r"\bsir\b", r"\bkruh\b", r"\bpeppadew",   # „SIR … VLASAC" je sir, „KRUH ZRNOPAN KADULJA" kruh, peppadew ukiseljen
    r"(?<!svj\.)(?<!svj )(?<!svj\. )\bzac\b", r"\bzacin(?!sko bilj)", r"\bsjec\b", r"\bboc\b", r"\bbocic", r"\bdrobljen", r"\bposipac",   # „ZAČ.VLASAC SJEC.", „PERŠIN LIST BOC.10 G"
)
# Svježe bilje do 15 g i svježe gljive do 50 g u pakiranju su suhi začin / sušene gljive i kad naziv to ne kaže
# („BOSILJAK 10G KONZUM", „PERŠIN 10 gr TO JE TO", „VRGANJI SPECIAL DESPAR 20 g" — 2,99 € za 20 g sušenih
# bilo je 37 € za 250 g svježih u juhi). Svježeg bilja do 20 g u cjenicima nema (prosinac 2026.).
# Svježi mažuran se ne prodaje, recepti ga u praksi koriste suhog — njemu malo pakiranje ostaje.
_GRAMA = re.compile(r"(?<!\d)(?<!\d[.,])(\d+(?:[.,]\d+)?)\s*(?:g|gr|grama)\b")
_SUHO_SMIJE = {"mazuran_svjezi"}
_SVJEZE_GLJIVE = {"gljive_vrganji", "gljive_sampinjoni", "gljive_bukovace"}


def _grama_u_nazivu(naziv):
    m = _GRAMA.search(naziv)
    return float(m.group(1).replace(",", ".")) if m else None


# Voće koje se ionako prodaje suho ili mljeveno (orašasti plodovi, sjemenke, suho voće):
# za njih ne vrijedi pravilo 3, nego samo „slano / dimljeno / brašno" (pečeni lješnjak je za kolač).
_SUHO_VOCE = re.compile(r"\b(badem|orah|orasi|oras|ljesnj|kikirik|indijsk|pistac|sjemenk|chia|lan\b|lanen|datul|"
                        r"grozdic|suh[aeiou]\b|brusnic|kesten|kokos|pinjol|makadam|goji|sezam|mak\b)")
_SUHO_PRERADJENO = _r(r"\bslan", r"\bdimlj", r"\bbrasn", r"\bmaslac\b", r"\bkrem", r"\bnamaz", r"\bpeanut butter")
# Svježi sastojak u obliku začina („PAPRIKA SLATKA MLJ.", „7G KOTANYI PERŠIN") ide sastojku začina
# samo ako naziv to kaže, i ne ako je drugi prerađeni oblik (pečena paprika, kiseli đumbir, sjeme).
_OBLIK_ZACINA = _r(r"\bmljev", r"\bmlj\b", r"\bgranul", r"\bgran\b", r"\bprah", r"\bsusen", r"\bsus\b",
                   r"\bsuh", r"\blistic", r"\busitnj", r"\bus\b", r"\bzacin", r"\bzac\b", r"\bkotany",
                   r"\bnadalin", r"\bsafram", r"\bmaestro", r"\baleva\b", r"\bkucin", r"\bostmann",
                   r"\bmirodij", r"\bposipac", r"\bvegeta\b", r"\bmaes\b", r"\bbocic", r"\bvrecic", r"\bvrec\b",
                   r"\bdehidr", r"\bflips", r"\bpahuljic")
_NIJE_ZACIN = _r(r"\bpecen", r"\bpunj", r"\bkisel", r"\bukiselj", r"\bsalamur", r"\bsjeckan", r"\bsjem",
                 r"\bpelat", r"\bfilet", r"\bajvar", r"\bkonzerv", r"\bu ulju", r"\bpast[ae]\b", r"\bpire",
                 r"\bsmrz", r"\bzamrz", r"\bcaj\b", r"\bkoncentr", r"\bpulp", r"\bpasir", r"\bmarinad")

# --- 4. Svježe meso i riba: suhomesnato, gotovo, prerađeno -------------------------------------
_MESO_PRERADJENO = _r(
    r"\bdimlj", r"\bdim\b", r"\bsusen", r"\bsuh[aiou]?\b", r"\bkuhan", r"\bpecen", r"\bgotov", r"\bpohan",
    r"\bpanir", r"\bsunk", r"\bsalam", r"\bkobas", r"\bpastet", r"\bhrenov", r"\bkonzerv", r"\bu ulju\b",
    r"\bumak", r"\bjuh", r"\btemeljac", r"\bsarma", r"\bjelo\b", r"\bsalat", r"\bprsut", r"\bkulen", r"\bcvarc",
    r"\bmortadel", r"\bdelikates", r"\bnarezak", r"\bu ovitku", r"\bbudzol", r"\bnaresk", r"\bburek", r"\bpita\b",
    r"\bpizza", r"\bcevap", r"\bpljeskav", r"\bdalm",   # „PEČENICA DALM." je suhomesnato
    r"\bdinst", r"\bporcij", r"\bhipp\b",                # gotova jela i dječje kašice
)
_MESO_IZUZECI = _r(r"\bsuh[aiou]? odlez", r"\bsuh[aiou]? odle\b")   # „RAMSTEK SUHO ODLEŽANI" je svjež
_RIBA_PRERADJENO = _r(
    r"\bpohan", r"\bpanir", r"\bpastet", r"\bnamaz", r"\bsalat", r"\bumak", r"\bjuh", r"\btemeljac", r"\bgotov",
    r"\bjelo\b", r"\bkrem", r"\bburek", r"\bpizza", r"\bstapic", r"\bu brasnu\b",
    r"\bpast[ae]\b", r"\bhame\b", r"\borly\b",   # „PAŠTE HAME DIMLJENI LOSOS" je pašteta, „BAKALAR ORLY" u tijestu
)

# Svježa riba i plodovi mora: ni dimljeno, ni u ulju / konzervi, ni u tijestu („DAGNJE DIMLJ. U ULJU",
# „SKUSA FILETI MASLINOVO ULJE 105 G" (Ivan 27.12.2026.), „Kozice u hrskavom tijestu"). Inćuni, tuna u konzervi i bakalar se tako i prodaju (recepti sa skušom i srdelama traže svježe).
RIBA_SVJEZA = {"oslic_file", "losos_file", "lignje", "skampi", "brancin", "orada", "tuna_svjeza", "dagnje", "sipa",
               "hobotnica", "pastrva", "som", "saran", "skusa", "srdela", "grdobina", "sabljarka", "hlap"}
_RIBA_NIJE_SVJEZA = _r(r"\bdimlj", r"\bdim\b", r"\bu ulju\b", r"\bulju\b", r"\bulje\b", r"\bkonzerv", r"\blimenk", r"\btijest",
                       r"\bhrskav", r"\bmarinir", r"\bsalamur", r"\bporcij")

# --- 5. Općeniti alias, a naziv ima riječ užeg srodnog sastojka -------------------------------
# „brašno" je Brašno glatko, ali „BRAŠNO KUKURUZN 1 kg" pripada sastojku Kukuruzno brašno.
NE_KVALIFIKATORI = {"svjez", "svjeza", "svjezi", "svjeze", "svjezu", "obicno", "obicni", "obicna", "prirodno",
                    "domace", "domaci", "domaca", "kosti", "narezani", "mladi"}
_STOP = {"bez", "pak", "kom", "mix", "sir", "gel", "set", "vel", "bio", "eko", "pet", "the", "and", "kg", "ml", "za", "sa",
         "od", "na", "pur"}


def srodni_sastojci(aliasi4):
    """{(kod, alias): [(kod_užeg, alias_užeg, riječi koje ga razlikuju), …]} za aliase iste kategorije
    kojima je alias podskup („brasno" ⊂ „kukuruzno brasno"). aliasi4 = [[kod, alias, jed, kat], …]."""
    po_kodu, kat = {}, {}
    for kod, al, _j, k in aliasi4:
        po_kodu.setdefault(kod, set()).add(al)
        kat[kod] = k
    svoje = {kod: {w for a in als for w in a.split()} for kod, als in po_kodu.items()}
    po_kat = {}
    for kod, al, _j, _k in aliasi4:
        po_kat.setdefault(kat[kod], []).append((kod, al, set(al.split())))
    out = {}
    for kod, al, _j, _k in aliasi4:
        if not kat.get(kod):
            continue
        r = set(al.split())
        lista = []
        for kod2, al2, r2 in po_kat.get(kat[kod], []):
            if kod2 != kod and r < r2:
                q = {w for w in r2 - r if len(w) >= 4} - svoje[kod] - NE_KVALIFIKATORI
                if q:
                    lista.append((kod2, al2, q))
        if lista:
            out[(kod, al)] = lista
    return out


def _slicna(t, w):
    """Riječ naziva t odgovara riječi w (i skraćeno: „kukuruzn", „int." za integralno, „ost" za oštro)."""
    if t == w:
        return True
    if len(t) < 3 or t in _STOP or t.isdigit() or len(w) <= 4:
        return False
    k = min(len(t), len(w), 5)
    return t[:k] == w[:k]


def uzi_sastojak(naziv, alias, srodni):
    """(razlog, kod_užeg ili None) ako naziv ima riječ užeg srodnog sastojka; kod_užeg kad su u nazivu
    sve riječi njegova aliasa (pa proizvod ide njemu), inače None (proizvod ostaje bez sastojka)."""
    if not srodni:
        return None, None
    rijeci = [t for t in re.findall(r"[a-z]+", naziv) if t not in alias.split()]
    svi = re.findall(r"[a-z]+", naziv)
    for kod2, al2, q in srodni:
        w = next((w for w in q for t in rijeci if _slicna(t, w)), None)
        if w is None:
            continue
        cijeli = all(any(_slicna(t, w2) for t in svi) for w2 in al2.split() if len(w2) >= 3)
        return f"pripada užem sastojku („{w}\")", (kod2 if cijeli else None)
    return None, None


def _pocetak_aliasa(naziv, alias):
    """Gdje u nazivu počinje prva riječ (≥4 slova) nekog aliasa sastojka; len(naziv) ako nijedna."""
    poz = [m.start() for w in {w for w in re.findall(r"[a-z]+", alias) if len(w) >= 4}
           for m in [re.search(r"(?<![a-z])" + re.escape(w[:6]), naziv)] if m]
    return min(poz) if poz else len(naziv)


def _izvan_aliasa(regex, naziv, alias, namjena_smije=False, dopusteno=None, dopusteno_od=0):
    """Prvi pogodak regexa u nazivu koji nije i u aliasu (riječ aliasa nije razlog za odbijanje).
    namjena_smije: riječ iza „za" je namjena, ne vrsta („KRUMPIR ZA PEČENJE", „SMJESA ZA PALAČINKE/VAFLE").
    dopusteno: regex riječi koje za ovaj sastojak nisu razlog."""
    for m in regex.finditer(naziv):
        rijec = m.group(0).strip()
        if not rijec or re.search(r"(?<![a-z])" + re.escape(rijec), alias):
            continue
        if dopusteno is not None and m.start() >= dopusteno_od and dopusteno.match(rijec.lstrip("^").strip()):
            continue
        if namjena_smije and re.search(r"\bza\s+(?:[\w./,-]+\s*)?$", naziv[:m.start()]):
            continue
        return rijec
    return None


def preradjeni_parovi(aliasi4):
    """{kod svježeg sastojka: [(kod, kategorija, [riječi aliasa], …)]}: sastojci drugih kategorija čiji alias
    nosi riječ svježeg („rajcica" → Pasirana rajčica, Koncentrat rajčice, Rajčica u kockama…; „paprika" →
    Crvena paprika mljevena, Kisele paprike). Uz svaki samo aliasi koji tu riječ nose."""
    po_kodu, kat = {}, {}
    for kod, al, _j, k in aliasi4:
        po_kodu.setdefault(kod, set()).add(al)
        kat[kod] = k
    out = {}
    for kod, als in po_kodu.items():
        if kat[kod] not in SVJEZE:
            continue
        glave = {a for a in als if " " not in a and len(a) >= 4}
        lista = []
        for kod2, als2 in po_kodu.items():
            if kat[kod2] in SVJEZE or kat[kod2] in NEPREHRANA or not kat[kod2]:
                continue
            nose = [a.split() for a in sorted(als2) if any(_slicna(w, g) for w in a.split() for g in glave)]
            if nose:
                lista.append((kod2, kat[kod2], nose))
        if lista:
            out[kod] = (glave, lista)
    return out


def ista_kategorija(aliasi4):
    """{kategorija: [(kod, riječi aliasa), …]} za istovrsni_za()."""
    out = {}
    for kod, al, _j, k in aliasi4:
        if k:
            out.setdefault(k, []).append((kod, al.split()))
    return out


def istovrsni_za(naziv, razlog, kod, kat, po_kategoriji):
    """Pravilo 2 odbilo je proizvod zbog riječi vrste („SIR SVJEŽI KREM" nije Svježi sir zbog „krem"):
    sastojak iste kategorije čiji alias nosi tu riječ, a sve su mu riječi u nazivu (Krem sir), ili None."""
    m = re.match(r"druga vrsta proizvoda \(„(.+?)\"\)", razlog or "")
    if not m or not kat:
        return None
    rijec = m.group(1).strip("^\\W* ")
    rijeci = re.findall(r"[a-z]+", naziv)
    najbolji, duljina = None, 0
    for kod2, al in po_kategoriji.get(kat, []):
        if kod2 == kod or len(al) < 2 or not any(w.startswith(rijec[:5]) for w in al):
            continue
        if all(any(_slicna(t, w) for t in rijeci) for w in al if len(w) >= 3) and len(al) > duljina:
            najbolji, duljina = kod2, len(al)
    return najbolji


# Oblik u nazivu koji sastojak-kandidat mora imati u aliasu: sušeni ananas nije Ananas iz konzerve.
_OBLICI_NAZIVA = [("sus", re.compile(r"\b(sus|osus|polusus)")), ("smrz", re.compile(r"\b(smrz|zamrz)")),
                  ("pecen", re.compile(r"\bpecen")), ("dimlj", re.compile(r"\bdimlj"))]
# Sastojak-kandidat samo uz ovu riječ u nazivu (dimljena paprika nije Ljuta paprika).
_TRAZI = {"ljuta_paprika": re.compile(r"\b(ljut|lj\b|chil|cili|cayen|pikant|hot\b|feferon)"),
          "cili_pahuljice": re.compile(r"\bpahulj"), "pelati": re.compile(r"\b(pelat|ogulj|oljust|konz)")}


def _slicna_oblik(t, w):
    """Kao _slicna, uz „sjeckana" = „u kockama"."""
    return _slicna(t, w) or (t.startswith("sjeck") and w.startswith("kock")) \
        or (t.startswith(("konzerv", "limenk", "staklenk", "zimnic", "ukiseljen")) and w.startswith(("kisel", "konzerv"))) \
        or (t.startswith(("briket", "smrz", "zamrz", "duboko")) and w.startswith("smrz"))


def preradjeni_za(naziv, razlog, parovi, kod_svjezeg="", kat_lanca=None, tudje=None):
    """Za svježi sastojak koji je pravilo 2 ili 3 odbacilo: sastojak prerađenog oblika kojem proizvod
    pripada („RAJČICA PASIR 400 g" → Pasirana rajčica, „7G KOTANYI PERŠIN" → Peršin sušeni), ili None.
    Naziv mora reći oblik (riječ aliasa osim same namirnice, a za začine oznaku začina); kategorija lanca
    („Smrznuto povrće") vrijedi samo kad u nazivu nema riječi drugog sastojka (tudje: jednorječni aliasi
    ostalih sastojaka, riječ → kod) — „LEDOLETTA SIR ŠPINAT" je pecivo, ne smrznuti špinat."""
    if not parovi or not razlog or not razlog.startswith(("prerađeno, a sastojak", "druga vrsta", "kategorija lanca")):
        return None
    glave, lista = parovi
    kl = (kat_lanca or "").lower().translate(str.maketrans("čćšžđ", "ccszd"))
    u_nazivu = re.findall(r"[a-z]+", naziv)
    rijeci = u_nazivu + (re.findall(r"[a-z]+", kl) if not any((tudje or {}).get(t, kod_svjezeg) != kod_svjezeg for t in u_nazivu) else [])
    glava = kod_svjezeg.split("_")[0]
    zacin_moze = (_OBLIK_ZACINA.search(naziv) or "zacin" in kl) and not _NIJE_ZACIN.search(naziv)

    def udio(rij):
        rij = [w for w in rij if len(w) >= 3]
        return sum(1 for w in rij if any(_slicna_oblik(t, w) for t in rijeci)) / len(rij) if rij else 0.0

    najbolji, ocjena = None, None
    vrsta = re.match(r"druga vrsta proizvoda \(„(.+?)\"\)", razlog)
    vrsta = vrsta.group(1).strip("^\\W* ")[:4] if vrsta else None
    for kod, kat, als in lista:
        if kod in _TRAZI and not _TRAZI[kod].search(naziv):
            continue
        sve = {w for a in als for w in a}
        if any(rx.search(naziv) and not any(w.startswith(o) for w in sve) for o, rx in _OBLICI_NAZIVA):
            continue
        # i obrnuto: oblik koji nose svi aliasi kandidata mora reći naziv ili kategorija lanca
        # („PIRE KRUMPIR GRANULE" nije Pire krumpir smrznuti)
        if any(all(any(w.startswith(o) for w in a) for a in als) and not rx.search(naziv + " " + kl)
               for o, rx in _OBLICI_NAZIVA):
            continue
        if kat == "zacini":
            if not zacin_moze:
                continue
        else:
            oblik = [w for a in als for w in a if len(w) >= 3 and not any(_slicna(w, g) for g in glave)
                     and w not in ("od", "za", "u")]
            # naziv (s kategorijom lanca) mora sadržavati cijeli neki alias kandidata
            cijeli = [a for a in als if udio(a) == 1.0]
            pogodjeni = [w for a in cijeli for w in a if w in oblik]
            if not pogodjeni:
                continue
            # odbijen zbog riječi vrste („gazirani"): oblik kandidata mora biti ta vrsta („sok" nije)
            if vrsta and not any(w.startswith(vrsta) or vrsta.startswith(w[:4]) for w in pogodjeni):
                continue
        o = (bool(glava) and glava in kod, max(udio(a) for a in als), udio({w for a in als for w in a}))
        if ocjena is None or o > ocjena:
            najbolji, ocjena = kod, o
    return najbolji


# Svježa rajčica i paprika nisu one iz limenke i staklenke („RAJČICA SJECK. 400 g", „PAPRIKA FILE CRVENA 680 G"). Gleda se tek
# nakon općih pravila, da proizvod prvo dobije priliku pripasti prerađenom obliku (pasirana, koncentrat, kisele paprike).
_NIJE_SVJEZE = {
    "rajcica": re.compile(r"\b(sje|sjec[a-z]*|passir|pasir[a-z]*|pasta|kon|konc[a-z]*|ogulj[a-z]*|sicilian[a-z]*|pizz[a-z]*|"
                          r"mozz[a-z]*|cirio|mutti|polli|pago|coppola|rosso ?gargano|kim|bosiljk[a-z]*|pomodor[a-z]*|srz|"
                          r"susen[a-z]*|pelat[a-z]*|soku)\b"),
    "paprika": re.compile(r"(\b(?:fil|file|fi|cijel[a-z]*|rezan[a-z]*|rez|plosk[a-z]*|marinir[a-z]*|dimljen[a-z]*|delikates[a-z]*|"
                          r"pasteriz[a-z]*|ocijed[a-z]*|ocj|oc|pec|pecen[a-z]*|zorela|citres|doora|vitamink[a-z]*|zvijezd[a-z]*|"
                          r"f1|pinguin|frozen|smrz[a-z]*|zamrz[a-z]*|peppad|sirovin[a-z]*)\b|\d\s*g?\s*/\s*\d{3})"),
}


def odbij(naziv, alias, kat_sastojka=None, kat_lanca=None, kod=None):
    """Razlog zašto proizvod NIJE taj sastojak, ili None (pravila 1–4; pravilo 5 je uzi_sastojak).
    Razlog pravila 3 (prerađeno, a sastojak je svjež) počinje s „prerađeno, a sastojak je svjež".
    Bez kategorije sastojka (stari server) ne odbija ništa."""
    if kat_sastojka is None:
        return None
    if kod in _ISKLJUCENJA:
        m = _ISKLJUCENJA[kod].search(naziv)
        if m:   # spojena pravila (_VOCE_NIJE) imaju više skupina: riječ je u onoj koja je pogodila
            return f"drugi proizvod iste marke („{next((g for g in m.groups() if g), m.group(0))}\")"
    kl = (kat_lanca or "").lower().translate(str.maketrans("čćšžđ", "ccszd"))
    r = _izvan_aliasa(_SPREMNIK, naziv, alias)
    if r:
        return f"ambalaža („{r}\")"
    if kat_sastojka in NEPREHRANA:
        return None
    # 1. nije hrana
    r = _izvan_aliasa(_NEHRANA_NAZIV, naziv, alias)
    if r:
        return f"nije hrana („{r}\")"
    if _MJERE.search(naziv) and not _TEZINA.search(naziv):
        return "nije hrana (mjere predmeta)"
    if kl and _NEHRANA_KATEGORIJA.search(kl):
        return f"kategorija lanca „{kat_lanca}\" nije hrana"
    # 2. druga vrsta proizvoda / začinjeno
    if kat_sastojka not in BEZ_PRAVILA_VRSTE:
        od = _pocetak_aliasa(naziv, alias) + 1 if kat_sastojka in SAMO_IZA_ALIASA else 0
        r = _izvan_aliasa(_VRSTA, naziv, alias, True, _DOPUSTENO_PO_KATEGORIJI.get(kat_sastojka), od)
        if r and not _VRSTA_IZUZECI.search(naziv):
            return f"druga vrsta proizvoda („{r}\")"
    if kat_sastojka not in BEZ_PRAVILA_ZACINA:
        r = _izvan_aliasa(_ZACINJENO, naziv, alias, True)
        if r:
            return f"začinjeno / s aromom („{r}\")"
    if kat_sastojka not in BEZ_PRAVILA_OKUSA:
        r = _izvan_aliasa(_OKUS, naziv, alias, True)
        if r:
            return f"s okusom („{r}\")"
    if kat_sastojka == "ulja-masti":
        r = _izvan_aliasa(_ULJE_S_DODATKOM, naziv, alias)
        if r:
            return f"ulje s dodatkom („{r}\")"
    # 3. svježe voće i povrće
    if kat_sastojka in SVJEZE:
        if _SUHO_VOCE.search(alias):
            r = _izvan_aliasa(_SUHO_PRERADJENO, naziv, alias, True)
            if r:
                return f"prerađeno („{r}\")"
        else:
            r = _izvan_aliasa(_PRERADJENO, naziv, alias, True)
            if r:
                return f"prerađeno, a sastojak je svjež („{r}\")"
            r = _NIJE_SVJEZE[kod].search(naziv) if kod in _NIJE_SVJEZE else None
            if r:
                return f"prerađeno, a sastojak je svjež („{r.group(0)}\")"
            g = _grama_u_nazivu(naziv)
            if g is not None and ((kat_sastojka == "svjeze-zacinsko-bilje" and g <= 15 and kod not in _SUHO_SMIJE)
                                  or (kod in _SVJEZE_GLJIVE and g <= 50)):
                return f"prerađeno, a sastojak je svjež (pakiranje {g:g} g je suho)"
            if kl and (re.search(r"smrz|zamrz|duboko", kl) or (
                    re.search(r"zacin|konzerv|sjem|pakirano suho|suho voce|grick|slatk", kl)
                    and not re.search(r"svjez|lisnat|povrc", kl))):
                return f"kategorija lanca „{kat_lanca}\", a sastojak je svjež"
    # 4. svježe meso i riba
    if kat_sastojka in MESO and not _MESO_IZUZECI.search(naziv):
        r = _izvan_aliasa(_MESO_PRERADJENO, naziv, alias, True)
        if r:
            return f"prerađeno meso („{r}\")"
    if kat_sastojka in RIBA:
        r = _izvan_aliasa(_RIBA_PRERADJENO, naziv, alias, True)
        if r:
            return f"prerađena riba („{r}\")"
        if kod in RIBA_SVJEZA:
            r = _izvan_aliasa(_RIBA_NIJE_SVJEZA, naziv, alias, True)
            if r:
                return f"prerađena riba („{r}\")"
    return None


# --- 6. Mlijeko po postotku mliječne masti ---------------------------------------------------
# Recepti traže „Mlijeko punomasno 3,2%", a naziv „MLIJEKO TRAJNO 3,8% 1 L" pogađa alias „mlijeko trajno".
_MASNOCA = re.compile(r"(?<![\d.,])(\d)(?:[.,](\d))?\s*%")
_OBICNO_MLIJEKO = {"mlijeko_trajno_28", "mlijeko_svjeze", "mlijeko_punomasno", "mlijeko_obrano"}


def po_masnoci(naziv, kod, kodovi):
    """Kod mlijeka prema postotku masti u nazivu: ≥3,2 % → mlijeko_punomasno, ≤0,9 % → mlijeko_obrano;
    inače (ili kad tog sastojka nema u kodovi) ostaje kod."""
    if kod not in _OBICNO_MLIJEKO:
        return kod
    m = _MASNOCA.search(naziv)
    if not m:
        return kod
    mm = float(m.group(1) + "." + (m.group(2) or "0"))
    novi = "mlijeko_punomasno" if 3.2 <= mm <= 4.5 else "mlijeko_obrano" if mm <= 0.9 else None
    return novi if novi in kodovi else kod


# --- 7. Bez glutena ------------------------------------------------------------------------
# „Druid Tjestenina Penne bez glutena" nije obični penne (više nego dvostruko skuplji, drugi kupac):
# tjestenina, kruh/peciva i brašno bez glutena idu svom sastojku „… bez glutena".
_BEZ_GLUTENA = re.compile(r"\b(bez\W*glut[a-z]*|bezglut[a-z]*|gluten\W*free|glutenfree|senza glutine|glutenfrei|"
                          r"b\.\W?g(l)?\b|schar|schaer)\b")
_BEZ_GLUTENA_ZA = {"tjestenina": "tjestenina_bez_glutena", "kruh": "kruh_bez_glutena", "peciva": "kruh_bez_glutena",
                   "brasna-i-smjese": "brasno_bezglutensko"}


def bez_glutena(naziv, marka, kod, kat, kodovi):
    """Kod sastojka bez glutena kad naziv ili marka kažu „bez glutena" (tjestenina, kruh, brašno);
    inače kod."""
    novi = _BEZ_GLUTENA_ZA.get(kat)
    if not novi or kod == novi or novi not in kodovi:
        return kod
    if kat == "brasna-i-smjese" and not kod.startswith("brasno"):
        return kod
    return novi if _BEZ_GLUTENA.search(naziv) or _BEZ_GLUTENA.search(marka or "") else kod

