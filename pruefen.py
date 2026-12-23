"""Prüft die neue Datei und schreibt stand.json. Bricht ab, wenn deutlich weniger Produkte übrig sind als beim letzten Mal."""
import gzip, hashlib, json, os, sys

path = sys.argv[1]
data = open(path, "rb").read()
lines = gzip.decompress(data).decode().split("\n")
mark, day, count = lines[0].split("\t")
count = int(count)
assert mark == "#" and lines[-1] == "" and len(lines) == count + 2, "Aufbau stimmt nicht"
assert all(l.count("\t") == 11 for l in lines[1:-1]), "Spalten stimmen nicht"
codes = [l.split("\t", 1)[0] for l in lines[1:-1]]
assert codes == sorted(set(codes)), "Barcodes nicht sortiert oder doppelt"
before = json.load(open("stand.json"))["anzahl"] if os.path.exists("stand.json") else 250000
assert count > before * 0.8, f"nur {count} Produkte, zuletzt {before}"
stand = {"datum": day, "anzahl": count, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
json.dump(stand, open("stand.json", "w"), indent=2)
print(stand)
