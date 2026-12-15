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
    seite = st.radio("Ansicht", [
        "Netzwerk-Cockpit", "Kapazität und Engpässe", "Bestände",
        "Komplexitätsmatrix", "Verlagerungssimulation", "Datenmodell und Upload"], label_visibility="collapsed")
    st.divider()
    upload = st.file_uploader("Eigene Datenbasis (xlsx, gleiches Format)", type="xlsx")

D = load(upload.getvalue() if upload else None, DATA_FILE.stat().st_mtime)
STO, LIEF, PF = D["Standorte"], D["Lieferanten"], D["Produktfamilien"]
HAL, ANL, BEL, OEE = D["Hallen"], D["Anlagen"], D["Belastung"], D["OEE"]
BST, FLU, KPI, KM = D["Bestaende"], D["Materialfluss"], D["KPIs"], D["Komplexitaetsmatrix"]
PERIODEN = sorted(BEL.periode.astype(str).unique())
for df in (BEL, OEE, BST, FLU, KPI):
    df["periode"] = df["periode"].astype(str)
WERKE = STO.loc[STO.typ == "Werk"]
NAME = dict(zip(STO.standort_id, STO.name)) | dict(zip(LIEF.lieferant_id, LIEF.name))
KURZ = dict(zip(STO.standort_id, STO.stadt)) | dict(zip(LIEF.lieferant_id, LIEF.name))
PFNAME = dict(zip(PF.pf_id, PF.produktfamilie))

with st.sidebar:
    per = PERIODEN[-1]
    per_idx = PERIODEN.index(per)
    per_prev = PERIODEN[per_idx - 1] if per_idx > 0 else None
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
def cockpit_html(src, mtime, period):
    return build_html(load(src, mtime), period, COCKPIT_H)


# ======================================================================= Kennzahlen-Engine
@st.cache_data(show_spinner=False)
def auslastung_anlage(_bel, _anl, key):
    b = _bel.groupby(["periode", "standort_id", "anlage_id"], as_index=False).bedarf_h.sum()
    b = b.merge(_anl[["anlage_id", "kapa_h_quartal", "technologie", "bezeichnung", "halle_id"]], on="anlage_id")
    b["auslastung"] = b.bedarf_h / b.kapa_h_quartal
    return b


AUS = auslastung_anlage(BEL, ANL, (upload.name if upload else "default", DATA_FILE.stat().st_mtime))
OEE["oee"] = OEE.verfuegbarkeit * OEE.leistung * OEE.qualitaet


def werk_kpis(p):
    a = AUS[AUS.periode == p]
    g = a.groupby("standort_id").agg(bedarf=("bedarf_h", "sum"), kapa=("kapa_h_quartal", "sum"),
                                     engpaesse=("auslastung", lambda s: int((s >= 0.95).sum())),
                                     anlagen=("anlage_id", "count")).reset_index()
    g["auslastung"] = g.bedarf / g.kapa
    o = OEE[OEE.periode == p].groupby("standort_id").oee.mean().rename("oee")
    b = BST[BST.periode == p].set_index("standort_id")
    b["bestand"] = b.rohware_teur + b.halbware_teur + b.fertigware_teur
    b["reichweite_tage"] = b.bestand / (b.herstellkosten_quartal_teur / 90)
    k = KPI[KPI.periode == p].set_index("standort_id")
    g = g.set_index("standort_id").join(o).join(b[["bestand", "reichweite_tage"]]).join(k[["liefertreue", "ausschussquote", "umsatz_teur"]])
    return g.reset_index()


WK = werk_kpis(per)
WK_PREV = werk_kpis(per_prev) if per_prev else None


def delta(col, sid=None, pct=True, inverse=False):
    if WK_PREV is None:
        return ""
    cur = WK[col].sum() if sid is None else WK.set_index("standort_id").at[sid, col]
    prv = WK_PREV[col].sum() if sid is None else WK_PREV.set_index("standort_id").at[sid, col]
    d = cur - prv
    arrow = "▲" if d > 0 else "▼" if d < 0 else "■"
    txt = f"{d*100:+.1f} Pp".replace(".", ",") if pct else f"{d:+,.0f}".replace(",", ".")
    return f"{arrow} {txt} ggü. Vorperiode"


# ======================================================================= Seiten
def seite_cockpit():
    html = cockpit_html(upload.getvalue() if upload else None, DATA_FILE.stat().st_mtime, per)
    if hasattr(st, "iframe"):
        st.iframe(html, height=COCKPIT_H + 4)
    else:
        components.html(html, height=COCKPIT_H + 4, scrolling=False)
    st.markdown("<div class='note'>Werk anklicken zoomt in die Warenströme des Werks, zweiter Klick öffnet das Layout. "
                "Escape oder die Navigation oben führen zurück. Alle Werte sind fiktive Testdaten.</div>", unsafe_allow_html=True)


{"Netzwerk-Cockpit": seite_cockpit,
 "Kapazität und Engpässe": lambda: seite_komponente("kapa"),
 "Bestände": lambda: seite_komponente("bestand"),
 "Komplexitätsmatrix": lambda: seite_komponente("matrix"),
 "Verlagerungssimulation": lambda: seite_komponente("sim"),
 "Datenmodell und Upload": seite_daten_neu}[seite]()
