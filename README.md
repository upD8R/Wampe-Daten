# Wampe-Daten

Aufbereitete Lebensmitteldaten für die Android-App Wampe: Markenprodukte, die in Deutschland, Österreich oder der Schweiz verkauft werden, mit Barcode, Name, Marke und Nährwerten.

- **Daten:** [produkte.bin](../../releases/download/aktuell/produkte.bin), jeden Sonntag neu
- **Stand, Anzahl und Prüfsumme:** [stand.json](stand.json)

## Quelle und Lizenz

Enthält Daten von [Open Food Facts](https://world.openfoodfacts.org), verfügbar unter der [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Die einzelnen Inhalte stehen unter der [Database Contents License](https://opendatacommons.org/licenses/dbcl/1-0/). Diese gefilterte Fassung steht ebenfalls unter der ODbL.

Die Angaben stammen von Freiwilligen und können falsch oder veraltet sein. Maßgeblich ist das Etikett.

## Aufbau

`produkte.bin` ist eine gzip-Datei mit Tabellen-Text (UTF-8, Tabulator). Erste Zeile: `#`, Datum, Anzahl. Danach nach Barcode sortiert:

Barcode, Rang (0 bis 9), Name, Marke, Einheit (`g` oder `m` für ml), kcal, Eiweiß, Kohlenhydrate, Fett (je 100 g oder ml), Portion, Portionsmenge, Packungsmenge

## Was gefiltert wird

- Produkte ohne gültigen Barcode, Namen oder Kalorienangabe entfallen, ebenso offensichtlich falsche Nährwerte.
- Preise und Packungsgrößen werden aus den Namen entfernt.
- Der Rang bevorzugt deutsche Namen und oft gescannte Produkte.

Selbst erzeugen: `pip install duckdb`, dann `python filtern.py food.parquet produkte.bin`.
