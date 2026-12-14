# TENTE | OPEX Cockpit (Demo)

Steuerungsebene für den COO: Netzwerk, Werk, Anlage. Alle Werte in `data/opex_input.xlsx` sind fiktive Testdaten.

## Start

```bash
pip install -r requirements.txt
streamlit run app.py
```

Testdaten neu erzeugen: `python generate_testdata.py`

## Ansichten

| Ansicht | Zweck |
|---|---|
| Netzwerk | Karte mit Werken (Farbe = Auslastung, Größe = Umsatz), Vertriebsgesellschaften, Lieferanten und Warenströmen. Standort anklicken zeigt Ein- und Ausgänge. |
| Werk im Detail | Layoutplan mit Anlagen, eingefärbt nach Auslastung oder OEE, Top Engpässe, Verlauf je Anlage, Produktmix |
| Kapazität und Engpässe | Heatmap Technologie x Werk, Zeitverlauf je Anlage, Engpassliste mit fehlenden Stunden |
| Bestände | Roh-, Halb-, Fertigware je Standort, Entwicklung, Reichweite in Tagen |
| Komplexitätsmatrix | Standort x Produktfamilie (Serie, qualifiziert, nicht möglich) inkl. Last; Single Source Risiken |
| Verlagerungssimulation | Volumen einer Produktfamilie zwischen Werken verschieben, Auslastung je Technologie vorher und nachher |
| Datenmodell und Upload | Blattbeschreibung, Quellsysteme, Vorlage, Upload eigener Daten |

Zeitachse: Schieberegler „Stichtag“ in der Seitenleiste (quartalsweise Snapshots).

## Datenmodell

Eine Excel-Datei, elf Datenblätter. Schlüssel: `standort_id`, `anlage_id`, `pf_id`, `lieferant_id`, `periode` (Format JJJJ-MM).
Details stehen im Blatt `Readme` der Vorlage. Neue Stichtage werden als zusätzliche Zeilen mit neuer `periode` angehängt.

## Ausbaupfad

1. Demo mit Testdaten abstimmen (Kennzahlen, Schwellen, Sichten)
2. Echte Daten per Excel-Export befüllen (ERP Bestände, Arbeitsplätze, Rückmeldungen; Layout aus CAD übertragen)
3. Automatisierter Export aus ERP bzw. MES in die gleiche Struktur, später direkte Anbindung
4. Hosting auf internem Server oder Streamlit Community Cloud mit Zugriffsschutz
