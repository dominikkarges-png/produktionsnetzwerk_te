"""
TENTE | OPEX Cockpit (Demo)
Steuerungsebene für den COO: Netzwerk > Werk > Anlage.
Datenbasis: data/opex_input.xlsx (Testdaten) oder eigener Upload im gleichen Format.
Start:  streamlit run streamlit_app.py
"""
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from cockpit import build_html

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
    if seite == "Netzwerk-Cockpit":
        per = PERIODEN[-1]
    else:
        per = st.select_slider("Stichtag (Snapshot)", options=PERIODEN, value=PERIODEN[-1])
    per_idx = PERIODEN.index(per)
    per_prev = PERIODEN[per_idx - 1] if per_idx > 0 else None
    if seite != "Netzwerk-Cockpit":
        st.caption(f"Aktualisierung quartalsweise. Vorperiode: {per_prev or 'keine'}")
    st.divider()
    st.caption("Alle Werte sind fiktive Testdaten." if not upload else f"Datenbasis: {upload.name}")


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


def seite_kapa():
    headline("Kapazität und Engpässe", "Auslastung je Technologie zeigt, wo das Netzwerk Volumen aufnehmen kann und wo nicht")
    a = AUS[AUS.periode == per].groupby(["standort_id", "technologie"], as_index=False)[["bedarf_h", "kapa_h_quartal"]].sum()
    a["auslastung"] = a.bedarf_h / a.kapa_h_quartal
    piv = a.pivot(index="technologie", columns="standort_id", values="auslastung")
    piv.columns = [KURZ[c] for c in piv.columns]
    fig = go.Figure(go.Heatmap(
        z=piv.values, x=piv.columns, y=piv.index, zmin=0.5, zmax=1.1,
        colorscale=[[0, PALE], [0.5, LIGHT], [0.75, MID], [0.83, AMBER], [1, RED]],
        text=[[("" if np.isnan(v) else f"{v*100:.0f} %") for v in row] for row in piv.values],
        texttemplate="%{text}", hoverongaps=False, colorbar=dict(tickformat=".0%")))
    base_layout(fig, 360, title=dict(text=f"Auslastung je Technologie und Werk, Stichtag {per}", font=dict(size=13)))
    st.plotly_chart(fig, width="stretch")

    l, r = st.columns([1, 1])
    with l:
        w = st.selectbox("Werk für Zeitverlauf je Anlage", WERKE.standort_id, format_func=lambda x: NAME[x])
        h = AUS[AUS.standort_id == w].pivot(index="bezeichnung", columns="periode", values="auslastung")
        h = h.loc[h[per].sort_values(ascending=True).index]
        fig = go.Figure(go.Heatmap(z=h.values, x=h.columns, y=h.index, zmin=0.5, zmax=1.1,
                                   colorscale=[[0, PALE], [0.5, LIGHT], [0.75, MID], [0.83, AMBER], [1, RED]],
                                   showscale=False, hovertemplate="%{y}<br>%{x}: %{z:.0%}<extra></extra>"))
        base_layout(fig, max(320, 16 * len(h)))
        st.plotly_chart(fig, width="stretch")
    with r:
        st.markdown("**Engpassanlagen im Netzwerk (≥ 95 %)**")
        e = AUS[(AUS.periode == per) & (AUS.auslastung >= 0.95)].sort_values("auslastung", ascending=False).copy()
        e["Werk"] = e.standort_id.map(KURZ)
        e["luecke_h"] = (e.bedarf_h - e.kapa_h_quartal).clip(lower=0)
        st.dataframe(e[["Werk", "bezeichnung", "auslastung", "luecke_h"]], hide_index=True, width="stretch",
                     column_config={"bezeichnung": "Anlage",
                                    "auslastung": st.column_config.ProgressColumn("Auslastung", format="percent", min_value=0, max_value=1.2),
                                    "luecke_h": st.column_config.NumberColumn("Fehlende h / Quartal", format="%.0f")})
        st.caption("Engpassdefinition und Schwellen sind Annahmen und mit dem Kunden abzustimmen.")


def seite_bestand():
    b = BST[BST.periode == per].copy()
    b["Standort"] = b.standort_id.map(KURZ)
    b["gesamt"] = b.rohware_teur + b.halbware_teur + b.fertigware_teur
    b["reichweite"] = b.gesamt / (b.herstellkosten_quartal_teur / 90)
    top = b.sort_values("gesamt", ascending=False).iloc[0]
    headline("Bestände", f"{fmt_int(b.gesamt.sum()/1000)} Mio. € im Netzwerk gebunden, davon {fmt_pct(top.gesamt / b.gesamt.sum())} in {top.Standort}")
    l, r = st.columns([1.5, 1])
    with l:
        b = b.sort_values("gesamt", ascending=True)
        fig = go.Figure()
        for c, lab, col in (("rohware_teur", "Rohware", NAVY), ("halbware_teur", "Halbware", MID), ("fertigware_teur", "Fertigware", LIGHT)):
            fig.add_trace(go.Bar(y=b.Standort, x=b[c], name=lab, orientation="h", marker_color=col))
        base_layout(fig, 520, barmode="stack", title=dict(text=f"Bestand je Standort in TEUR, Stichtag {per}", font=dict(size=13)),
                    legend=dict(orientation="h", y=-0.08), xaxis=dict(gridcolor=XGREY))
        st.plotly_chart(fig, width="stretch")
    with r:
        t = BST.copy()
        t["gesamt"] = t.rohware_teur + t.halbware_teur + t.fertigware_teur
        t["Typ"] = np.where(t.standort_id.str.startswith("VG"), "Vertrieb", "Werke")
        g = t.groupby(["periode", "Typ"], as_index=False).gesamt.sum()
        fig = go.Figure()
        for typ, col in (("Werke", NAVY), ("Vertrieb", MID)):
            s = g[g.Typ == typ]
            fig.add_trace(go.Scatter(x=s.periode, y=s.gesamt, name=typ, mode="lines+markers", line=dict(color=col, width=2.5)))
        base_layout(fig, 260, title=dict(text="Bestandsentwicklung in TEUR", font=dict(size=13)), legend=dict(orientation="h", y=-0.25),
                    yaxis=dict(gridcolor=XGREY))
        st.plotly_chart(fig, width="stretch")
        st.markdown("**Reichweite in Tagen**")
        st.dataframe(b.sort_values("reichweite", ascending=False)[["Standort", "gesamt", "reichweite"]], hide_index=True,
                     width="stretch", height=230,
                     column_config={"gesamt": st.column_config.NumberColumn("Bestand T€", format="%.0f"),
                                    "reichweite": st.column_config.ProgressColumn("Reichweite Tage", format="%.0f", min_value=0, max_value=150)})


def seite_matrix():
    headline("Komplexitätsmatrix", "Welcher Standort kann welche Produktfamilie fertigen und mit welcher Last")
    m = KM.set_index("standort_id")
    vol = BEL[BEL.periode == per].groupby(["standort_id", "pf_id"]).bedarf_h.sum()
    werke = [w for w in m.index]
    pfs = [c for c in m.columns]
    code = {"S": 2, "Q": 1, "-": 0}
    z = [[code.get(str(m.at[w, p]).strip(), 0) for w in werke] for p in pfs]
    txt = []
    for p in pfs:
        row = []
        for w in werke:
            s = str(m.at[w, p]).strip()
            h = vol.get((w, p), 0)
            row.append({"S": "Serie", "Q": "qualifiziert", "-": ""}.get(s, s) + (f"<br>{fmt_int(h)} h" if h else ""))
        txt.append(row)
    fig = go.Figure(go.Heatmap(
        z=z, x=[KURZ[w] for w in werke], y=[PFNAME[p] for p in pfs], zmin=0, zmax=2,
        colorscale=[[0, "white"], [0.5, LIGHT], [1, NAVY]], showscale=False, xgap=3, ygap=3,
        text=txt, texttemplate="%{text}", textfont=dict(size=12), hoverinfo="skip"))
    base_layout(fig, 430)
    fig.update_xaxes(side="top")
    fig.update_yaxes(autorange="reversed")
    st.plotly_chart(fig, width="stretch")
    st.markdown(f"<div class='note'><span class='legend-dot' style='background:{NAVY}'></span>Serienfertigung"
                f"<span class='legend-dot' style='background:{LIGHT}'></span>qualifiziert / Backup"
                f"<span class='legend-dot' style='background:white;border:1px solid {LGREY}'></span>nicht möglich"
                f" | Stunden = Kapazitätsbedarf am Stichtag</div>", unsafe_allow_html=True)
    st.write("")
    c = st.columns(3)
    einzel = [PFNAME[p] for p in pfs if sum(1 for w in werke if str(m.at[w, p]).strip() in ("S", "Q")) == 1]
    ohne_backup = [PFNAME[p] for p in pfs if sum(1 for w in werke if str(m.at[w, p]).strip() == "S") == 1
                   and sum(1 for w in werke if str(m.at[w, p]).strip() == "Q") == 0]
    kpi(c[0], "Produktfamilien mit nur einem Standort", len(einzel), ", ".join(einzel) or "keine")
    kpi(c[1], "Serie ohne qualifizierten Backup", len(ohne_backup), ", ".join(ohne_backup) or "keine")
    kpi(c[2], "Ø Standorte je Produktfamilie",
        f"{np.mean([sum(1 for w in werke if str(m.at[w, p]).strip() in ('S','Q')) for p in pfs]):.1f}".replace(".", ","))


def seite_sim():
    headline("Verlagerungssimulation", "Was passiert mit der Auslastung, wenn Volumen zwischen Werken verschoben wird")
    m = KM.set_index("standort_id")
    c = st.columns(5)
    pf = c[0].selectbox("Produktfamilie", PF.pf_id, format_func=lambda x: PFNAME[x])
    quellen = [w for w in m.index if str(m.at[w, pf]).strip() == "S"]
    von = c[1].selectbox("Von Werk", quellen, format_func=lambda x: KURZ[x])
    ziele = [w for w in m.index if w != von and str(m.at[w, pf]).strip() in ("S", "Q")]
    if not ziele:
        st.warning("Kein weiteres Werk ist für diese Produktfamilie qualifiziert. Verlagerung erfordert Neuqualifizierung.")
        return
    nach = c[2].selectbox("Nach Werk", ziele, format_func=lambda x: KURZ[x])
    anteil = c[3].slider("Anteil Volumen", 0, 100, 30, 5, format="%d %%") / 100
    faktor = c[4].number_input("Zeitfaktor Zielwerk", 0.6, 2.0, 1.15, 0.05,
                               help="Mehr oder weniger Stunden je Stück im Zielwerk, z. B. wegen geringerer Automatisierung")
    b = BEL[BEL.periode == per].merge(ANL[["anlage_id", "technologie"]], on="anlage_id")
    move = b[(b.standort_id == von) & (b.pf_id == pf)].groupby("technologie").bedarf_h.sum() * anteil
    base = AUS[AUS.periode == per].groupby(["standort_id", "technologie"])[["bedarf_h", "kapa_h_quartal"]].sum()
    rows, fehlt = [], []
    for tech, h in move.items():
        for w, sign, f in ((von, -1, 1.0), (nach, 1, faktor)):
            if (w, tech) not in base.index:
                fehlt.append(tech)
                continue
            bd, kp = base.loc[(w, tech)]
            rows.append([KURZ[w], tech, bd / kp, (bd + sign * h * f) / kp])
    r = pd.DataFrame(rows, columns=["Werk", "Technologie", "vorher", "nachher"])
    if fehlt:
        st.warning(f"Technologie im Zielwerk nicht vorhanden: {', '.join(sorted(set(fehlt)))}. Volumen wäre zuzukaufen oder Anlage aufzubauen.")
    if r.empty:
        return
    r["label"] = r.Werk + " | " + r.Technologie
    fig = go.Figure()
    fig.add_trace(go.Bar(y=r.label, x=r.vorher, name="Ist", orientation="h", marker_color=LGREY,
                         text=[fmt_pct(v) for v in r.vorher], textposition="outside", textfont=dict(color=GREY)))
    fig.add_trace(go.Bar(y=r.label, x=r.nachher, name="nach Verlagerung", orientation="h",
                         marker_color=[status_of(v)[1] for v in r.nachher],
                         text=[fmt_pct(v) for v in r.nachher], textposition="outside"))
    fig.add_vline(x=1.0, line=dict(color=RED, dash="dash", width=1))
    base_layout(fig, 120 + 55 * len(r), barmode="group", xaxis=dict(tickformat=".0%", gridcolor=XGREY),
                legend=dict(orientation="h", y=-0.15))
    st.plotly_chart(fig, width="stretch")
    ueber = r[r.nachher >= 1.0]
    if len(ueber):
        st.error("Nach Verlagerung überlastet: " + "; ".join(f"{x.label} {fmt_pct(x.nachher)}" for x in ueber.itertuples()))
    else:
        st.success(f"Verlagerung von {fmt_pct(anteil)} {PFNAME[pf]} nach {KURZ[nach]} ist kapazitiv darstellbar.")
    st.caption(f"Verschobenes Volumen: {fmt_int(move.sum())} h im Quellwerk, {fmt_int(move.sum()*faktor)} h im Zielwerk. "
               "Vereinfachte Logik auf Technologieebene; Werkzeuge, Rüstaufwand und Logistikkosten sind nicht enthalten.")


def seite_daten():
    headline("Datenmodell und Upload", "Eine Excel-Datei mit elf Datenblättern speist das komplette Cockpit")
    st.markdown("**Blätter, Inhalt und Quellsystem**")
    st.dataframe(D["Readme"], hide_index=True, width="stretch")
    st.markdown("**Verknüpfungslogik**")
    st.code(
        "Standorte (standort_id) ─┬─ Hallen ── Anlagen (anlage_id) ─┬─ Belastung (periode, anlage_id, pf_id, bedarf_h)\n"
        "                         │                                  └─ OEE (periode, anlage_id)\n"
        "                         ├─ Bestaende (periode, standort_id)\n"
        "                         ├─ KPIs (periode, standort_id)\n"
        "                         ├─ Komplexitaetsmatrix (standort_id x pf_id)\n"
        "                         └─ Materialfluss (periode, von_id, nach_id)  ── Lieferanten (lieferant_id)\n"
        "Produktfamilien (pf_id) ── Belastung, Komplexitaetsmatrix", language=None)
    st.markdown("**Vorlage herunterladen**")
    st.download_button("Excel-Vorlage mit Testdaten", DATA_FILE.read_bytes(), "opex_input_vorlage.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    blatt = st.selectbox("Blatt ansehen", [s for s in D if s != "Readme"])
    st.dataframe(D[blatt].head(200), hide_index=True, width="stretch")


{"Netzwerk-Cockpit": seite_cockpit, "Kapazität und Engpässe": seite_kapa,
 "Bestände": seite_bestand, "Komplexitätsmatrix": seite_matrix, "Verlagerungssimulation": seite_sim,
 "Datenmodell und Upload": seite_daten}[seite]()
