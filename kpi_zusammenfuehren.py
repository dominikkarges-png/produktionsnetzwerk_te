"""
TENTE | Kennzahlen zusammenführen
Liest alle Kennzahlendateien der Standorte (xlsx oder csv) aus dem Ordner kpi_rohdaten
und schreibt eine gemeinsame Datei kpi_input.xlsx im Langformat:
standort_id | kategorie | kpi | einheit | ziel_text | ziel_op | ziel_wert | monat | wert

Erwartete Struktur je Datei (wie Kundenvorlage):
Category | KPI | Unit | Target | <Monat Jahr> ... | Avg (12 months) | Status
Der Standort bzw. die Einheit wird aus dem Dateinamen gelesen: 'TCN-kpi-history.xlsx' -> 'TCN'.
Doppelte Downloads wie 'TRG Plant 1-kpi-history (1)' werden erkannt; bei gleicher Einheit gewinnt die zuletzt gelesene Datei.

Aufruf:  python kpi_zusammenfuehren.py [ordner]
"""
import re
import sys
from pathlib import Path

import pandas as pd

APP_DIR = Path(__file__).parent
ORDNER = Path(sys.argv[1]) if len(sys.argv) > 1 else APP_DIR / "kpi_rohdaten"
ZIEL = APP_DIR / "kpi_input.xlsx"

# Standorterkennung: Suchbegriff im Datei- oder Blattnamen -> standort_id
STANDORTE = {
    "wermelskirchen": "WER", "wer": "WER", "hebron": "HEB", "heb": "HEB", "suzhou": "SUZ", "suz": "SUZ",
    "macon": "MAC", "mâcon": "MAC", "mac": "MAC", "toronto": "TOR", "darcor": "TOR", "tor": "TOR",
}
# Stammdaten der Einheiten aus dem Kundenexport (Kürzel = Blatt- bzw. Dateiname). Quelle: öffentliche TENTE Angaben, Stand Dez 2026
STANDORT_INFO = {
    "TRG": ("TENTE-ROLLEN GmbH", "Wermelskirchen", "DE", 51.139, 7.216, "Werk"),
    "TUS": ("TENTE USA", "Hebron, KY", "US", 39.066, -84.701, "Werk"),
    "TCN": ("TENTE Casters (Suzhou)", "Suzhou", "CN", 31.320, 120.720, "Werk"),
    "TCA": ("TENTE Canada", "Newmarket, ON", "CA", 44.059, -79.461, "Werk"),
    "TIE": ("TENTE Ltd. Ireland", "Ballymote, Sligo", "IE", 54.090, -8.516, "Werk"),
    "TZA": ("TENTE Castors South Africa", "Jet Park, Johannesburg", "ZA", -26.163, 28.205, "Werk"),
    "TRP": ("TENTE Polyurethane Parts", "Mâcon", "FR", 46.306, 4.828, "Werk"),
    "TRP-CHEV.": ("TENTE Polyurethane Parts", "Chevagny-les-Chevrières", "FR", 46.338, 4.772, "Werk"),
    "BU": ("Business Unit Industry HD", "", "", None, None, "Business Unit"),
}


def standort_info(kuerzel: str):
    return STANDORT_INFO.get(str(kuerzel).strip().upper())


MONATE = {
    "jan": 1, "januar": 1, "january": 1, "feb": 2, "februar": 2, "february": 2, "mar": 3, "mär": 3, "märz": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "mai": 5, "jun": 6, "juni": 6, "june": 6, "jul": 7, "juli": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10, "okt": 10, "oktober": 10, "october": 10,
    "nov": 11, "november": 11, "dec": 12, "dez": 12, "dezember": 12, "december": 12,
}


def kuerzel_aus(dateiname: str) -> str:
    """'TRG Plant 1-kpi-history (1)' -> 'TRG Plant 1'; 'TCA-kpi-history' -> 'TCA'"""
    n = re.sub(r"\s*\(\d+\)\s*$", "", dateiname).strip()
    n = re.sub(r"[-_ ]*kpi[-_ ]*history.*$", "", n, flags=re.I).strip(" -_")
    return n or dateiname


def standort_aus(name: str):
    n = name.lower()
    for key in sorted(STANDORTE, key=len, reverse=True):
        if re.search(rf"(^|[^a-zäöü]){re.escape(key)}([^a-zäöü]|$)", n):
            return STANDORTE[key]
    return None


def monat_aus(spalte):
    """Erkennt Monatsspalten wie 'April 2026', 'Apr 26', '2026-04' oder echte Datumswerte."""
    if isinstance(spalte, pd.Timestamp):
        return f"{spalte.year}-{spalte.month:02d}"
    s = str(spalte).strip().lower().replace(".", " ")
    m = re.match(r"^(\d{4})[-/ ](\d{1,2})", s)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}"
    m = re.match(r"^([a-zäöü]+)\s*'?(\d{2,4})$", s)
    if m and m.group(1) in MONATE:
        j = int(m.group(2)); j = j + 2000 if j < 100 else j
        return f"{j}-{MONATE[m.group(1)]:02d}"
    return None


def zahl(x):
    """Robuste Zahlenerkennung: 72%, 1.234,5 (deutsch), 1,234.5 (englisch), 5.000.000, n/a"""
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    t = str(x).strip().replace("%", "").replace("€", "").replace("\u00a0", "").replace(" ", "")
    if not t or t.lower() in ("n/a", "na", "-", "nan", "none"):
        return None
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", t):      # 5.000.000 oder 1.234,5
        t = t.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", t):    # 1,234.5
        t = t.replace(",", "")
    else:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def text(x):
    return "" if x is None or (isinstance(x, float) and pd.isna(x)) or str(x).strip().lower() == "nan" else str(x).strip()


def ziel_zerlegen(t):
    """'< 3' -> ('<', 3.0); '> 95 %' -> ('>', 95.0); '≤ 2,5' -> ('<=', 2.5); '0' -> ('<=', 0)"""
    s = text(t).replace("≤", "<=").replace("≥", ">=").replace("=<", "<=").replace("=>", ">=")
    m = re.match(r"^(<=|>=|<|>|=)?\s*(.+)$", s)
    if not s or not m:
        return None, None
    z = zahl(m.group(2))
    if z is None:
        return None, None
    return (m.group(1) or None), z   # ohne Vergleichszeichen keine Ampel, da Richtung unbekannt


def lese_datei(pfad, name=None):
    """pfad: Dateipfad oder Datei-Objekt (z. B. Upload). name: Dateiname, falls pfad kein Pfad ist."""
    name = name or Path(pfad).name
    stem, suffix = Path(name).stem, Path(name).suffix.lower()
    if hasattr(pfad, "seek"):
        pfad.seek(0)
    blaetter = pd.read_excel(pfad, sheet_name=None) if suffix in (".xlsx", ".xlsm", ".xls") else {stem: pd.read_csv(pfad, sep=None, engine="python")}
    for blatt, df in blaetter.items():
        sid = kuerzel_aus(stem) if len(blaetter) == 1 else kuerzel_aus(blatt)
        if "Standort" in df.columns or "standort" in df.columns:
            yield from _zeilen(df, None)
        elif sid:
            yield from _zeilen(df, sid)
        else:
            print(f"  Hinweis: Standort für {name} / {blatt} nicht erkannt, übersprungen")


def _zeilen(df, sid):
    df = df.rename(columns=lambda c: c if isinstance(c, pd.Timestamp) else str(c).strip())
    spalte = {c.lower(): c for c in df.columns if isinstance(c, str)}
    monate = [(c, monat_aus(c)) for c in df.columns if monat_aus(c)]
    letzte_kat = ""
    for _, r in df.iterrows():
        kpi = text(r.get(spalte.get("kpi", "KPI")))
        if not kpi:
            continue
        op, zw = ziel_zerlegen(r.get(spalte.get("target", "Target")))
        s = sid or standort_aus(str(r.get(spalte.get("standort", "Standort"), "")))
        kat = text(r.get(spalte.get("category", "Category"))) or letzte_kat
        letzte_kat = kat   # verbundene oder leere Kategoriezellen erben die Kategorie darüber
        for c, mo in monate:
            v = zahl(r[c])
            if v is None:
                continue
            yield [s, kat or "Sonstige", kpi, text(r.get(spalte.get("unit", "Unit"))),
                   text(r.get(spalte.get("target", "Target"))), op, zw, mo, v]


SPALTEN = ["standort_id", "kategorie", "kpi", "einheit", "ziel_text", "ziel_op", "ziel_wert", "monat", "wert"]


def zusammenfuehren(dateien):
    """dateien: Liste von (name, datei_objekt_oder_pfad). Gibt (DataFrame, Protokoll) zurück, ohne etwas zu speichern."""
    zeilen, protokoll = [], []
    for name, quelle in dateien:
        try:
            z = list(lese_datei(quelle, name))
            protokoll.append((name, len(z), ""))
            zeilen += z
        except Exception as e:  # einzelne defekte Datei soll den Rest nicht blockieren
            protokoll.append((name, 0, str(e)[:120]))
    df = pd.DataFrame(zeilen, columns=SPALTEN)
    df = df.drop_duplicates(["standort_id", "kpi", "monat"], keep="last").sort_values(["standort_id", "kategorie", "kpi", "monat"])
    return df, protokoll


def main():
    dateien = sorted(p for p in ORDNER.glob("*") if p.suffix.lower() in (".xlsx", ".xlsm", ".xls", ".csv") and not p.name.startswith("~$"))
    if not dateien:
        sys.exit(f"Keine Dateien in {ORDNER} gefunden.")
    zeilen = []
    for p in dateien:
        n0 = len(zeilen)
        zeilen += list(lese_datei(p))
        print(f"  {p.name}: {len(zeilen) - n0} Werte")
    df = pd.DataFrame(zeilen, columns=["standort_id", "kategorie", "kpi", "einheit", "ziel_text", "ziel_op", "ziel_wert", "monat", "wert"])
    df = df.drop_duplicates(["standort_id", "kpi", "monat"], keep="last").sort_values(["standort_id", "kategorie", "kpi", "monat"])
    with pd.ExcelWriter(ZIEL, engine="openpyxl") as xw:
        df.to_excel(xw, sheet_name="Kennzahlen", index=False)
        pd.DataFrame([[p.name, len(list(lese_datei(p)))] for p in dateien], columns=["quelldatei", "werte"]).to_excel(xw, sheet_name="Quellen", index=False)
    print(f"Geschrieben: {ZIEL.name} | {len(df)} Werte | {df.standort_id.nunique()} Standorte | {df.kpi.nunique()} Kennzahlen | "
          f"Monate {df.monat.min()} bis {df.monat.max()}")


if __name__ == "__main__":
    main()
