"""
TENTE | OPEX Cockpit (Demo)
Steuerungsebene für den COO: Netzwerk > Werk > Anlage.
Datenbasis: data/opex_input.xlsx (Testdaten) oder eigener Upload im gleichen Format.
Start:  streamlit run streamlit_app.py
"""
from io import BytesIO
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from cockpit import build_html
from pages import build_page

COCKPIT_H = 820

# ======================================================================= Grundeinstellungen
st.set_page_config(page_title="TENTE | OPEX Cockpit", page_icon="⚙️", layout="wide")

NAVY, MID, LIGHT, PALE = "#000055", "#6688BB", "#BBCCEE", "#E4E4F6"
GREY, LGREY, XGREY = "#999999", "#D2D2D2", "#EBEBEB"
AMBER, RED = "#E8A33D", "#C8102E"
APP_DIR = Path(__file__).parent


def datei(name: str) -> Path:
    """Sucht Dateien im Unterordner data oder direkt neben app.py."""
    for p in (APP_DIR / "data" / name, APP_DIR / name):
        if p.exists():
            return p
    st.error(f"Datei {name} nicht gefunden. Bitte neben app.py oder im Ordner data ablegen.")
    st.stop()


DATA_FILE = datei("opex_input.xlsx")

STATUS = [  # (Untergrenze, Label, Farbe)
    (1.00, "Engpass > 100 %", RED),
    (0.95, "kritisch 95 bis 100 %", AMBER),
    (0.80, "ausgelastet 80 bis 95 %", MID),
    (0.00, "Reserve < 80 %", LIGHT),
]


def status_of(u: float):
    for lo, lab, col in STATUS:
        if u >= lo:
            return lab, col
    return STATUS[-1][1], STATUS[-1][2]


st.markdown(f"""
<style>
html, body, [class*="css"] {{ font-family: Calibri, "Segoe UI", sans-serif; }}
h1, h2, h3, h4 {{ color: {NAVY}; font-weight: 700; }}
.navh {{ font-size: .75rem; text-transform: uppercase; letter-spacing: .06em; color: {GREY}; margin: 0 0 6px; }}
[data-testid="stSidebar"] [role="radiogroup"] label {{ padding: 4px 0; }}
.block-container {{ padding-top: 2.2rem; padding-bottom: 1rem; max-width: 100%; padding-left: 2rem; padding-right: 2rem; }}
[data-testid="stAppDeployButton"], [data-testid="stMainMenu"] {{ display: none; }}
header[data-testid="stHeader"] {{ background: transparent; }}
iframe {{ border: none; }}
.kpi {{ border-top: 3px solid {NAVY}; background: #FAFAFD; padding: 10px 14px 8px; }}
.kpi .lab {{ font-size: 0.78rem; color: {GREY}; text-transform: uppercase; letter-spacing: .04em; }}
.kpi .val {{ font-size: 1.55rem; color: {NAVY}; font-weight: 700; line-height: 1.2; }}
.kpi .sub {{ font-size: 0.8rem; color: {MID}; }}
.headline {{ border-bottom: 1px solid {NAVY}; padding-bottom: 6px; margin-bottom: 14px; color: {NAVY}; font-size: 1.35rem; }}
.headline b {{ font-weight: 700; }}
.note {{ color: {GREY}; font-size: 0.8rem; }}
.legend-dot {{ display:inline-block; width:11px; height:11px; margin: 0 5px 0 12px; vertical-align: middle; }}
</style>
""", unsafe_allow_html=True)


def headline(thema: str, kernsatz: str):
    st.markdown(f"<div class='headline'><b>{thema}</b> | {kernsatz}</div>", unsafe_allow_html=True)


def kpi(col, label, value, sub=""):
    col.markdown(f"<div class='kpi'><div class='lab'>{label}</div><div class='val'>{value}</div>"
                 f"<div class='sub'>{sub}</div></div>", unsafe_allow_html=True)


def fmt_int(x):
    return f"{x:,.0f}".replace(",", ".")


def fmt_pct(x, d=0):
    return f"{x*100:.{d}f} %".replace(".", ",")


def status_legend():
    html = "".join(f"<span class='legend-dot' style='background:{c}'></span>{l}" for _, l, c in reversed(STATUS))
    st.markdown(f"<div class='note'>{html}</div>", unsafe_allow_html=True)


def base_layout(fig, h=380, **kw):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=30, b=10), paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(family="Calibri, Segoe UI, sans-serif", color=NAVY, size=12), **kw)
    return fig


# ======================================================================= Daten laden
@st.cache_data(show_spinner=False)
def load(src: bytes | None, mtime: float = 0):
    xl = pd.ExcelFile(BytesIO(src) if src else DATA_FILE)
    return {s: xl.parse(s) for s in xl.sheet_names}


with st.sidebar:
    st.markdown(f"<h2 style='margin-bottom:0'>TENTE</h2><div style='color:{MID}'>OPEX Cockpit | Demo</div>",
                unsafe_allow_html=True)
    st.divider()
    st.markdown("<div class='navh'>Sichten</div>", unsafe_allow_html=True)
    seite = st.radio("Ansicht", [
        "Globale Sicht", "Einkauf", "Vertrieb", "Lager", "Produktion",
        "Verlagerungssimulation", "Datenmodell und Upload"], label_visibility="collapsed")
    st.divider()
    upload = st.file_uploader("Eigene Datenbasis (xlsx, gleiches Format)", type="xlsx")

D = load(upload.getvalue() if upload else None, DATA_FILE.stat().st_mtime)
PERIODEN = sorted(D["Belastung"].periode.astype(str).unique())

with st.sidebar:
    per = PERIODEN[-1]
    st.caption("Zeitachse in jeder Ansicht unten. Aktualisierung quartalsweise.")
    st.divider()
    st.caption("Alle Werte sind fiktive Testdaten." if not upload else f"Datenbasis: {upload.name}")


@st.cache_data(show_spinner=False)
def page_html(src, mtime, page):
    return build_page(load(src, mtime), page, COCKPIT_H)


def embed(html):
    if hasattr(st, "iframe"):
        st.iframe(html, height=COCKPIT_H + 4)
    else:
        components.html(html, height=COCKPIT_H + 4, scrolling=False)


def seite_komponente(page):
    embed(page_html(upload.getvalue() if upload else None, DATA_FILE.stat().st_mtime, page))


def seite_daten_neu():
    seite_komponente("daten")
    c1, c2 = st.columns([1, 3])
    c1.download_button("Excel-Vorlage herunterladen", DATA_FILE.read_bytes(), "opex_input_vorlage.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
    c2.markdown("<div class='note' style='padding-top:8px'>Eigene Daten im gleichen Format über die Seitenleiste hochladen. "
                "Alle Ansichten aktualisieren sich automatisch.</div>", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def cockpit_html(src, mtime, period, mode):
    return build_html(load(src, mtime), period, COCKPIT_H, mode)


# ======================================================================= Seiten
HINWEIS = {
    "global": "Kompakter Überblick über alle Bereiche. Werk anklicken zeigt die Kerninfos je Bereich.",
    "einkauf": "Werk anklicken zeigt seine Lieferanten, Lieferant anklicken zeigt die belieferten Werke und Alternativen.",
    "vertrieb": "Werk anklicken zeigt seine Kunden, Kunde anklicken zeigt beliefernde und weitere fähige Werke.",
    "lager": "Standort anklicken zeigt die Lagerorte, zweiter Klick auf ein Werk öffnet das Lagerlayout mit Regalfüllung.",
    "produktion": "Werk anklicken zeigt Materialein- und -ausgang, zweiter Klick öffnet das Werkslayout mit Engpässen.",
}


def karte(mode):
    embed(cockpit_html(upload.getvalue() if upload else None, DATA_FILE.stat().st_mtime, per, mode))
    st.markdown(f"<div class='note'>{HINWEIS[mode]} Escape oder die Navigation oben führen zurück. Alle Werte sind fiktive Testdaten.</div>",
                unsafe_allow_html=True)


def unterreiter(optionen, key):
    if hasattr(st, "segmented_control"):
        wahl = st.segmented_control("Ansicht", optionen, default=optionen[0], key=key, label_visibility="collapsed")
        return wahl or optionen[0]
    return st.radio("Ansicht", optionen, horizontal=True, key=key, label_visibility="collapsed")


def seite_lager():
    wahl = unterreiter(["Karte", "Bestandsanalyse"], "sub_lager")
    karte("lager") if wahl == "Karte" else seite_komponente("bestand")


def seite_produktion():
    wahl = unterreiter(["Karte", "Kapazität und Engpässe", "Komplexitätsmatrix"], "sub_prod")
    if wahl == "Karte":
        karte("produktion")
    else:
        seite_komponente("kapa" if wahl.startswith("Kapazität") else "matrix")


{"Globale Sicht": lambda: karte("global"),
 "Einkauf": lambda: karte("einkauf"),
 "Vertrieb": lambda: karte("vertrieb"),
 "Lager": seite_lager,
 "Produktion": seite_produktion,
 "Verlagerungssimulation": lambda: seite_komponente("sim"),
 "Datenmodell und Upload": seite_daten_neu}[seite]()
