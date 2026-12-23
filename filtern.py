"""Filtert den Export von Open Food Facts auf in D, A und CH verkaufte Produkte mit Namen und Kalorien.

Aufruf: python filtern.py food.parquet produkte.bin [Datum]
Ergebnis: gzip mit Tabellen-Text, erste Zeile "#", Datum, Anzahl, danach nach Barcode sortiert:
Barcode, Rang (0-9), Name, Marke, Einheit (g/m), kcal, Eiweiß, Kohlenhydrate, Fett, Portion, Portionsmenge, Packungsmenge
Quelle: Open Food Facts, Open Database License (ODbL).
"""
import datetime, gzip, math, os, re, sys
import duckdb

src, out = sys.argv[1], sys.argv[2]
day = sys.argv[3] if len(sys.argv) > 3 else datetime.date.today().isoformat()
db = duckdb.connect()
db.execute("SET memory_limit='10GB'; SET preserve_insertion_order=false")
print(db.execute(f"SELECT count(*) FROM '{src}'").fetchone()[0], "Produkte weltweit")

def nut(name):
    return f"""list_filter(nutriments, lambda x: x.name = '{name}')[1]."100g" """

def text(lang):
    return f"list_filter(product_name, lambda x: x.lang = '{lang}')[1].text"

cur = db.execute(f"""
    SELECT code, {text('de')} AS de, {text('main')} AS main, lang, brands, quantity, product_quantity, product_quantity_unit,
           serving_size, serving_quantity, {nut('energy-kcal')} AS kcal, {nut('energy')} AS kj,
           {nut('proteins')} AS p, {nut('carbohydrates')} AS c, {nut('fat')} AS f, unique_scans_n AS scans,
           list_contains(countries_tags, 'en:germany') AS d
    FROM '{src}'
    WHERE list_has_any(countries_tags, ['en:germany', 'en:austria', 'en:switzerland']) AND coalesce(obsolete, false) = false
""")

SPACE = re.compile(r"\s+")
LIQUID = re.compile(r"\d\s*(ml|cl|dl|l)\b", re.I)
PART = re.compile(r"^\s*1\s+([^\W\d_][^\W\d_ ]*)\s*\(")
MULTI = re.compile(r"\b(\d{1,2})\s*[x×*]\s*(\d{1,4}(?:[.,]\d+)?)\s*(g|ml)\b", re.I)
UNIT = r"(?:kg|g|gr|ml|cl|dl|l|liter|gramm)\b\.?"
PRICE = re.compile(r"(?:\b(?:1\s*(?:kg|l|liter)|100\s*(?:g|ml))\s*=?\s*)?\b\d+[.,]\d\d?\s*(?:€|eur\b|chf\b)", re.I)
PACKS = re.compile(r"[\s,(-]*\b\d{1,2}\s*[x×]\s*\d+(?:[.,]\d+)?\s*" + UNIT + r"(?:\s*=\s*\d+(?:[.,]\d+)?\s*" + UNIT + r")?\)?", re.I)
TAIL = re.compile(r"[\s,(-]*(\d+(?:[.,]\d+)?)\s*(kg|g|gr|ml|cl|dl|l|liter|gramm)\s*\)?$", re.I)
FACTOR = {"kg": 1000, "l": 1000, "liter": 1000, "cl": 10, "dl": 100}
PARTS = set("""Portion Stück Riegel Scheibe Glas Flasche Becher Packung Dose Tasse Beutel Kugel Keks Tafel Esslöffel Teelöffel Löffel Kapsel
Brötchen Tüte Rippe Schälchen Würfel Waffel Ei Pizza Toast Praline Bonbon Schale Burger Wurst Würstchen Filet Schnitzel Kekse Stange
Bällchen Knödel Tablette Messlöffel Schluck Päckchen Wrap Pfannkuchen Croissant Donut Eis Muffin Fläschchen Stick""".split())

def clean(s, n):
    s = SPACE.sub(" ", re.sub("[®™©\\t]", " " if "\t" in (s or "") else "", s or "")).strip()
    if len(s) > n:
        s = s[:n].rsplit(" ", 1)[0]
    return s.strip(" ,;-(/|")

def title(s, pack):
    """Name ohne Preise und Packungsgrößen."""
    s = SPACE.sub(" ", s or "").strip()
    short = PRICE.sub(" ", s)
    priced = short != s
    short = PACKS.sub(" ", short)
    m = TAIL.search(short.strip())
    if m:
        amount = float(m.group(1).replace(",", ".")) * FACTOR.get(m.group(2).lower(), 1)
        if priced or (pack and abs(amount - pack) < 0.5):
            short = short.strip()[:m.start()]
    short = clean(short, 70)
    return short if len(short) > 1 else clean(s, 70)

def num(v, top):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if 0 <= v <= top else None

def show(v):
    return "" if v is None else f"{v:.1f}".rstrip("0").rstrip(".")

why = dict.fromkeys(["gesamt", "Deutschland", "Barcode", "Name", "Kalorien", "unplausibel", "ohne Eiweiß, KH oder Fett", "mit deutschem Namen", "mit Portion", "schon gescannt"], 0)
seen = {}
while rows := cur.fetchmany(50000):
    for code, de, main, lang, brands, qty, pq, pu, size, sq, kcal, kj, p, c, f, scans, d in rows:
        why["gesamt"] += 1
        why["Deutschland"] += bool(d)
        if not re.fullmatch(r"\d{8}|\d{13}", code or "") or (len(code) == 13 and code[0] == "2"):
            why["Barcode"] += 1
            continue
        pack = num(pq, 5000)
        german = bool(clean(de, 70)) or lang == "de"
        name = title(de, pack) or title(main, pack)
        if len(name) < 2:
            why["Name"] += 1
            continue
        k = num(kcal, 1000)
        if k is None:
            kj = num(kj, 4000)
            k = None if kj is None else kj / 4.184
        if k is None:
            why["Kalorien"] += 1
            continue
        p, c, f = num(p, 100), num(c, 100), num(f, 100)
        calc = None if None in (p, c, f) else 4 * p + 4 * c + 9 * f
        # Kilojoule als Kilokalorien eingetragen oder Nährwerte je Packung: lieber weglassen
        if (calc is not None and calc > 20 and (k > calc * 2.5 + 60 or k < calc * 0.4 - 20)) or (p or 0) + (c or 0) + (f or 0) > 105:
            why["unplausibel"] += 1
            continue
        why["ohne Eiweiß, KH oder Fett"] += calc is None
        why["mit deutschem Namen"] += german
        ml = pu == "ml" or bool(LIQUID.search(qty or ""))
        amount = num(sq, 5000)
        m = PART.match(size or "")
        part = (m.group(1).capitalize() if m and m.group(1).capitalize() in PARTS else "Portion") if amount and amount >= 1 else ""
        x = MULTI.search(qty or "")
        if not part and x:
            part, amount = "Stück", float(x.group(2).replace(",", "."))
        # Häufig gescannt zählt, ein deutscher Name noch mehr
        rank = min(9, (4 if german else 0) + (1 if d else 0) + min(4, int(math.log10(1 + (scans or 0)) * 2)))
        why["mit Portion"] += bool(part)
        why["schon gescannt"] += bool(scans)
        seen[code] = [code, str(rank), name, clean((brands or "").split(",")[0], 40), "m" if ml else "g", show(k), show(p), show(c), show(f),
                      part, show(amount) if part else "", show(pack)]

lines = ["\t".join(r) for r in sorted(seen.values())]
data = (f"#\t{day}\t{len(lines)}\n" + "\n".join(lines) + "\n").encode()
# mtime fest, damit gleiche Daten dieselbe Datei ergeben
with open(out, "wb") as f:
    f.write(gzip.compress(data, 9, mtime=0))
for k, v in why.items():
    print(f"{v:>8}  {k}")
print(f"{len(lines):>8}  übrig, {len(data) / 1e6:.1f} MB, gepackt {os.path.getsize(out) / 1e6:.1f} MB")
for q in ["actimel", "nutella", "milka", "skyr", "saltletts", "gerolsteiner", "ja!", "gut & günstig", "edelschimmel"]:
    hits = [r for r in seen.values() if q in (r[2] + " " + r[3]).lower()]
    hits.sort(key=lambda r: -int(r[1]))
    print(f"\n{q}: {len(hits)}")
    for r in hits[:8]:
        print("   ", " | ".join(r))
