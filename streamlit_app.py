"""
TENTE | OPEX Cockpit (Demo)
Steuerungsebene für den COO: Netzwerk > Werk > Anlage.
Datenbasis: data/opex_input.xlsx (Testdaten) oder eigener Upload im gleichen Format.
Start:  streamlit run streamlit_app.py
"""
import hmac
import time
from io import BytesIO
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from cockpit import build_html
from pages import build_page
from kpi_zusammenfuehren import zusammenfuehren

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


# ======================================================================= Zugangsschutz
def benutzerliste():
    """Benutzer aus den Streamlit Secrets, Abschnitt [benutzer]:  name = "passwort" """
    try:
        return {str(k).strip().lower(): str(v) for k, v in st.secrets["benutzer"].items()}
    except Exception:
        return {}


def zugang_pruefen():
    if st.session_state.get("benutzer"):
        return
    nutzer = benutzerliste()
    st.markdown(
        f"<style>[data-testid='stSidebar']{{display:none}}"
        f".login{{max-width:420px;margin:12vh auto 8px;border:1px solid #DADDE8;border-top:3px solid {NAVY};border-radius:10px;padding:24px 28px}}"
        f".login h2{{margin:0;font-size:1.5rem;color:{NAVY}}}.login p{{color:{GREY};margin:.3rem 0 0}}</style>"
        "<div class='login'><h2>TENTE | OPEX Cockpit</h2><p>Geschützter Bereich. Bitte anmelden.</p></div>",
        unsafe_allow_html=True)
    _, mitte, _ = st.columns([1, 1.1, 1])
    with mitte:
        if not nutzer:
            st.error("Keine Benutzer hinterlegt. In Streamlit Cloud unter Settings, Secrets einen Abschnitt [benutzer] anlegen.")
            st.stop()
        with st.form("login", border=False):
            name = st.text_input("Benutzername")
            pw = st.text_input("Passwort", type="password")
            ok = st.form_submit_button("Anmelden", type="primary", use_container_width=True)
        if ok:
            soll = nutzer.get(name.strip().lower())
            # Vergleich in konstanter Zeit, auch bei unbekanntem Namen
            treffer = hmac.compare_digest(pw.encode(), (soll or "\x00" * 32).encode()) and soll is not None
            if treffer:
                st.session_state["benutzer"] = name.strip().lower()
                st.rerun()
            time.sleep(1.5)  # bremst Rateversuche
            st.error("Benutzername oder Passwort falsch.")
    st.stop()


zugang_pruefen()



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
        "Kennzahlen", "Verlagerungssimulation", "Datenmodell und Upload"], label_visibility="collapsed")
    st.divider()
    upload = st.file_uploader("Netzwerkmodell ersetzen (opex_input Format)", type="xlsx",
                              help="Nur für das Netzwerkmodell. Kennzahlendateien der Standorte bitte auf der Seite Kennzahlen laden.")

PFLICHTBLAETTER = {"Standorte", "Lieferanten", "Produktfamilien", "Hallen", "Anlagen", "Belastung", "OEE",
                   "Bestaende", "Materialfluss", "KPIs", "Komplexitaetsmatrix"}
if upload is not None:
    try:
        fehlend = PFLICHTBLAETTER - set(pd.ExcelFile(BytesIO(upload.getvalue())).sheet_names)
    except Exception:
        fehlend = PFLICHTBLAETTER
    if fehlend:
        st.sidebar.error("Diese Datei ist kein Netzwerkmodell und wird hier ignoriert. "
                         "Kennzahlendateien der Standorte bitte auf der Seite Kennzahlen unter „Kundendaten laden“ hochladen.")
        upload = None
D = load(upload.getvalue() if upload else None, DATA_FILE.stat().st_mtime)
PERIODEN = sorted(D["Belastung"].periode.astype(str).unique())

with st.sidebar:
    per = PERIODEN[-1]
    st.caption("Zeitachse in jeder Ansicht unten. Aktualisierung quartalsweise.")
    st.divider()
    st.caption("Alle Werte sind fiktive Testdaten." if not upload else f"Datenbasis: {upload.name}")
    st.caption(f"Angemeldet als {st.session_state.get('benutzer', '')}")
    if st.button("Abmelden", use_container_width=True):
        st.session_state.clear()
        st.rerun()


@st.cache_data(show_spinner=False)
def page_html(src, mtime, page):
    kpi = None
    if page == "kpi":
        kd = datei_optional("kpi_input.xlsx")
        kpi = pd.read_excel(kd, sheet_name="Kennzahlen") if kd else None
    return build_page(load(src, mtime), page, COCKPIT_H, kpi)


def datei_optional(name):
    for p in (APP_DIR / "data" / name, APP_DIR / name):
        if p.exists():
            return p
    return None


def kpi_mtime():
    kd = datei_optional("kpi_input.xlsx")
    return kd.stat().st_mtime if kd else 0


def embed(html):
    if hasattr(st, "iframe"):
        st.iframe(html, height=COCKPIT_H + 4)
    else:
        components.html(html, height=COCKPIT_H + 4, scrolling=False)


def seite_komponente(page):
    mt = DATA_FILE.stat().st_mtime + (kpi_mtime() if page == "kpi" else 0)
    embed(page_html(upload.getvalue() if upload else None, mt, page))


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


@st.cache_resource
def kpi_speicher():
    """Ablage auf dem App-Server (nur Arbeitsspeicher, kein GitHub, keine Datei).
    Bleibt erhalten, bis die App neu startet oder die Daten gelöscht werden."""
    return {}


def seite_kennzahlen():
    sp = kpi_speicher()
    kd = sp.get("daten")
    titel = ("Kundendaten laden" if kd is None else
             f"Gespeichert: {kd['datei']} | {kd['df'].standort_id.nunique()} Einheiten | Stand {kd['df'].monat.max()} | hochgeladen {kd['zeit']}")
    with st.expander(titel, expanded=kd is None):
        files = st.file_uploader("Kennzahlendatei mit einem Blatt je Standort (xlsx) oder einzelne Standortdateien",
                                 type=["xlsx", "xls", "csv"], accept_multiple_files=True, key="kpi_upload")
        c1, c2 = st.columns([1, 4])
        if files and c1.button("Speichern", type="primary"):
            df, prot = zusammenfuehren([(f.name, f) for f in files])
            if df.empty:
                st.error("Keine Kennzahlen erkannt. Bitte Aufbau prüfen: Category | KPI | Unit | Target | Monatsspalten.")
            else:
                sp["daten"] = {"df": df, "prot": prot, "datei": ", ".join(f.name for f in files),
                               "zeit": pd.Timestamp.now(tz="Europe/Berlin").strftime("%d.%m.%Y %H:%M")}
                st.rerun()
        if kd is not None:
            if c1.button("Daten löschen"):
                sp.pop("daten", None)
                st.rerun()
            c2.dataframe(pd.DataFrame(kd["prot"], columns=["Datei", "Werte", "Fehler"]), hide_index=True, height=120)
            st.caption("Die Daten liegen nur im Arbeitsspeicher der App, nicht auf GitHub. Nach einem Neustart der App einmal neu hochladen.")
    if kd is None:
        st.info("Noch keine Kundendaten gespeichert. Unten sind fiktive Testdaten zu sehen.")
        seite_komponente("kpi")
    else:
        embed(kpi_html(kd["zeit"], kd["df"]))


@st.cache_data(show_spinner=False, hash_funcs={pd.DataFrame: lambda d: len(d)})
def kpi_html(stand, df):
    return build_page(load(None, DATA_FILE.stat().st_mtime), "kpi", COCKPIT_H, df)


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
 "Kennzahlen": seite_kennzahlen,
 "Verlagerungssimulation": lambda: seite_komponente("sim"),
 "Datenmodell und Upload": seite_daten_neu}[seite]()
