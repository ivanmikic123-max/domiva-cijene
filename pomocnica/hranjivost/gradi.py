import csv, sqlite3, os
D = "x/FoodData_Central_sr_legacy_food_csv_2018-04/"
db = sqlite3.connect("fdc.sqlite"); db.execute("DROP TABLE IF EXISTS f")
db.execute("CREATE TABLE f (id INT PRIMARY KEY, opis TEXT, kat INT, kcal REAL, prot REAL, ugh REAL, sec REAL, mast REAL, zas REAL, vl REAL, natrij REAL)")
hr = {}
for r in csv.DictReader(open(D + "food.csv")): hr[int(r["fdc_id"])] = [r["description"], int(r["food_category_id"] or 0)] + [None]*8
pol = {"1008": 2, "1003": 3, "1005": 4, "2000": 5, "1004": 6, "1258": 7, "1079": 8, "1093": 9}
for r in csv.DictReader(open(D + "food_nutrient.csv")):
    i = pol.get(r["nutrient_id"])
    if i is not None and int(r["fdc_id"]) in hr: hr[int(r["fdc_id"])][i] = float(r["amount"])
db.executemany("INSERT INTO f VALUES (?,?,?,?,?,?,?,?,?,?,?)", [(k, *v) for k, v in hr.items()])
db.commit(); print(db.execute("SELECT COUNT(*), SUM(kcal IS NOT NULL), SUM(sec IS NOT NULL) FROM f").fetchone())
