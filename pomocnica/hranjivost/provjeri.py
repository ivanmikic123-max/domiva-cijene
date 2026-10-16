import sqlite3, re, json
exec(open("mapa.py").read())
db = sqlite3.connect("fdc.sqlite"); svi = db.execute("SELECT id, opis FROM f").fetchall(); po_id = dict(svi)
out = {}
for sid, uz in M.items():
    if uz is None: continue
    if isinstance(uz, int): m = [(uz, po_id[uz])]
    else:
        r = re.compile("^" + uz + "$", re.I); m = [(i, o) for i, o in svi if r.match(o)]
    if len(m) != 1: print("PROBLEM", sid, uz, len(m)); continue
    out[sid] = m[0][0]
print(len(out), "povezano,", sum(1 for v in M.values() if v is None), "namjerno bez para")
json.dump(out, open("veze.json", "w"))
