"""
TENTE | OPEX Cockpit (Demo)
Steuerungsebene für den COO: Netzwerk > Werk > Anlage.
Datenbasis: data/opex_input.xlsx (Testdaten) oder eigener Upload im gleichen Format.
Start:  streamlit run app.py
"""
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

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
.block-container {{ padding-top: 3.2rem; padding-bottom: 2rem; }}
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
        "Netzwerk", "Werk im Detail", "Kapazität und Engpässe", "Bestände",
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
    per = st.select_slider("Stichtag (Snapshot)", options=PERIODEN, value=PERIODEN[-1])
    per_idx = PERIODEN.index(per)
    per_prev = PERIODEN[per_idx - 1] if per_idx > 0 else None
    st.caption(f"Aktualisierung quartalsweise. Vorperiode: {per_prev or 'keine'}")
    st.divider()
    st.caption("Alle Werte sind fiktive Testdaten." if not upload else f"Datenbasis: {upload.name}")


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


# ======================================================================= Karte (offline, ohne CDN)
@st.cache_data(show_spinner=False)
def weltlinien():
    import json
    lines = json.loads(datei("world_lines.json").read_text())
    xs, ys = [], []
    for l in lines:
        xs += [p[0] for p in l] + [None]
        ys += [p[1] for p in l] + [None]
    return xs, ys


def bogen(a, b, k=0.18, n=24):
    """Geschwungene Verbindung zwischen zwei Punkten (quadratische Bézierkurve)."""
    (x0, y0), (x1, y1) = a, b
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = x1 - x0, y1 - y0
    cx, cy = mx - dy * k, my + dx * k
    t = np.linspace(0, 1, n)
    return ((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t ** 2 * x1,
            (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t ** 2 * y1)


AUSSCHNITT = {"Europa": dict(x=[-11, 33], y=[35, 63], lat0=50), "Welt": dict(x=[-128, 150], y=[-44, 66], lat0=25)}


def netzwerk_karte(sel=None, show=("Zukauf", "Intercompany", "Distribution"), zoom="Europa", show_lief=True):
    f = FLU[(FLU.periode == per) & FLU.flusstyp.isin(show)]
    if sel:
        f = f[(f.von_id == sel) | (f.nach_id == sel)]
    pos = pd.concat([STO[["standort_id", "lat", "lon"]].rename(columns={"standort_id": "id"}),
                     LIEF[["lieferant_id", "lat", "lon"]].rename(columns={"lieferant_id": "id"})]).set_index("id")
    fig = go.Figure()
    bx, by = weltlinien()
    fig.add_trace(go.Scatter(x=bx, y=by, mode="lines", line=dict(color=LGREY, width=0.7),
                             hoverinfo="skip", showlegend=False))
    col_ft = {"Zukauf": GREY, "Intercompany": NAVY, "Distribution": MID}
    vmax = max(f.wert_teur.max(), 1) if len(f) else 1
    for _, r in f.iterrows():
        a, b = pos.loc[r.von_id], pos.loc[r.nach_id]
        xs, ys = bogen((a.lon, a.lat), (b.lon, b.lat))
        fig.add_trace(go.Scatter(
            x=xs, y=ys, mode="lines", line=dict(width=0.8 + 6 * r.wert_teur / vmax, color=col_ft[r.flusstyp]),
            opacity=0.5 if r.flusstyp != "Intercompany" else 0.85, hoverinfo="text", showlegend=False,
            text=f"{r.flusstyp}: {KURZ[r.von_id]} nach {KURZ[r.nach_id]}<br>{r.materialart} {fmt_int(r.wert_teur)} TEUR / Quartal"))
        # Richtungspunkt kurz vor dem Ziel
        fig.add_trace(go.Scatter(x=[xs[-3]], y=[ys[-3]], mode="markers", hoverinfo="skip", showlegend=False,
                                 marker=dict(size=5, color=col_ft[r.flusstyp])))
    if show_lief:
        fig.add_trace(go.Scatter(
            x=LIEF.lon, y=LIEF.lat, mode="markers", name="Lieferant",
            marker=dict(symbol="triangle-up", size=9, color=LGREY, line=dict(color=GREY, width=1)),
            text=LIEF.name + "<br>" + LIEF.warengruppe, hoverinfo="text", customdata=LIEF.lieferant_id))
    vg = STO[STO.typ == "Vertrieb"]
    fig.add_trace(go.Scatter(
        x=vg.lon, y=vg.lat, mode="markers", name="Vertriebsgesellschaft",
        marker=dict(size=10, color=PALE, line=dict(color=MID, width=1.5)),
        text=vg.name, hoverinfo="text", customdata=vg.standort_id))
    w = WERKE.merge(WK, on="standort_id")
    fig.add_trace(go.Scatter(
        x=w.lon, y=w.lat, mode="markers+text", name="Werk",
        marker=dict(symbol="square", size=12 + 20 * np.sqrt(w.umsatz_teur / w.umsatz_teur.max()),
                    color=[status_of(u)[1] for u in w.auslastung], line=dict(color=NAVY, width=2)),
        text=w.stadt, textposition="top center", textfont=dict(color=NAVY, size=13),
        customdata=w.standort_id,
        hovertext=[f"<b>{n}</b><br>Auslastung {fmt_pct(a)}<br>Engpassanlagen {e}<br>OEE {fmt_pct(o)}"
                   for n, a, e, o in zip(w.name, w.auslastung, w.engpaesse, w.oee)],
        hoverinfo="text"))
    if sel:
        s = pos.loc[sel]
        fig.add_trace(go.Scatter(x=[s.lon], y=[s.lat], mode="markers", hoverinfo="skip", showlegend=False,
                                 marker=dict(size=34, color="rgba(0,0,0,0)", line=dict(color=NAVY, width=2))))
    a = AUSSCHNITT[zoom]
    fig.update_xaxes(range=a["x"], visible=False)
    fig.update_yaxes(range=a["y"], visible=False, scaleanchor="x", scaleratio=1 / np.cos(np.radians(a["lat0"])))
    base_layout(fig, 560, legend=dict(orientation="h", y=0.0, x=0.0, bgcolor="rgba(255,255,255,.8)"),
                dragmode="pan", hovermode="closest")
    return fig


# ======================================================================= Seiten
def seite_netzwerk():
    gesamt_aus = WK.bedarf.sum() / WK.kapa.sum()
    headline("Netzwerk", f"{int(WK.engpaesse.sum())} Anlagen im Netzwerk laufen am Stichtag {per} über 95 % Auslastung")
    c = st.columns(6)
    kpi(c[0], "Umsatz Werke / Quartal", f"{fmt_int(WK.umsatz_teur.sum()/1000)} Mio. €")
    prev_aus = (WK_PREV.bedarf.sum() / WK_PREV.kapa.sum()) if WK_PREV is not None else None
    kpi(c[1], "Auslastung Netzwerk", fmt_pct(gesamt_aus),
        f"{(gesamt_aus - prev_aus)*100:+.1f} Pp ggü. Vorperiode".replace(".", ",") if prev_aus else "")
    kpi(c[2], "Engpassanlagen > 95 %", int(WK.engpaesse.sum()), f"von {int(WK.anlagen.sum())} Anlagen")
    kpi(c[3], "Ø OEE", fmt_pct(WK.oee.mean()))
    kpi(c[4], "Bestand Werke", f"{fmt_int(WK.bestand.sum()/1000)} Mio. €")
    vg_b = BST[(BST.periode == per) & BST.standort_id.str.startswith("VG")]
    kpi(c[5], "Bestand Vertrieb", f"{fmt_int(vg_b.fertigware_teur.sum()/1000)} Mio. €")
    st.write("")

    l, r = st.columns([2.1, 1])
    with r:
        st.markdown("**Filter**")
        zoom = st.radio("Ausschnitt", ["Europa", "Welt"], horizontal=True)
        show = st.multiselect("Flüsse", ["Zukauf", "Intercompany", "Distribution"],
                              default=["Intercompany", "Distribution"])
        show_lief = st.toggle("Lieferanten zeigen", True)
        opts = ["Gesamtnetzwerk"] + STO.standort_id.tolist()
        cur = st.session_state.get("sel_site", "Gesamtnetzwerk")
        sel = st.selectbox("Standort fokussieren (oder auf Karte klicken)", opts,
                           index=opts.index(cur) if cur in opts else 0,
                           format_func=lambda x: x if x == "Gesamtnetzwerk" else NAME[x])
        st.session_state["sel_site"] = sel
        sel = None if sel == "Gesamtnetzwerk" else sel
    with l:
        ev = st.plotly_chart(netzwerk_karte(sel, show, zoom, show_lief), use_container_width=True,
                             on_select="rerun", selection_mode="points", key="map")
        pts = [p for p in (ev.selection.points if ev and ev.selection else []) if p.get("customdata")]
        if pts:
            cd = pts[0]["customdata"]
            cd = cd[0] if isinstance(cd, list) else cd
            if cd in STO.standort_id.values and cd != st.session_state.get("last_click"):
                st.session_state["last_click"] = cd
                st.session_state["sel_site"] = cd
                st.rerun()
        st.markdown(f"<div class='note'>Werksfarbe = Gesamtauslastung, Größe = Umsatz, Linienstärke = Warenwert je Quartal."
                    f"</div>", unsafe_allow_html=True)
        status_legend()
    with r:
        st.markdown("**Werke im Vergleich**")
        t = WK.copy()
        t["Werk"] = t.standort_id.map(KURZ)
        t = t[["Werk", "auslastung", "engpaesse", "oee", "liefertreue", "reichweite_tage"]]
        st.dataframe(t, hide_index=True, use_container_width=True, column_config={
            "auslastung": st.column_config.ProgressColumn("Auslastung", format="percent", min_value=0, max_value=1.2),
            "engpaesse": st.column_config.NumberColumn("Engp.", format="%d"),
            "oee": st.column_config.NumberColumn("OEE", format="percent"),
            "liefertreue": st.column_config.NumberColumn("OTD", format="percent"),
            "reichweite_tage": st.column_config.NumberColumn("RW Tage", format="%.0f")})

    if sel:
        st.write("")
        headline(KURZ[sel], f"Material und Warenströme von und zu {NAME[sel]}")
        f = FLU[FLU.periode == per]
        a, b = st.columns(2)
        inb = f[f.nach_id == sel].groupby(["von_id", "flusstyp"], as_index=False).wert_teur.sum().sort_values("wert_teur")
        outb = f[f.von_id == sel].groupby(["nach_id", "flusstyp"], as_index=False).wert_teur.sum().sort_values("wert_teur")
        for col, df, idc, title in ((a, inb, "von_id", "Eingang (TEUR / Quartal)"), (b, outb, "nach_id", "Ausgang (TEUR / Quartal)")):
            fig = go.Figure(go.Bar(x=df.wert_teur, y=df[idc].map(KURZ), orientation="h",
                                   marker_color=[{"Zukauf": GREY, "Intercompany": NAVY, "Distribution": MID}[x] for x in df.flusstyp],
                                   text=[fmt_int(v) for v in df.wert_teur], textposition="outside"))
            base_layout(fig, 60 + 28 * max(len(df), 2), title=dict(text=title, font=dict(size=13)))
            fig.update_xaxes(showgrid=False, visible=False)
            col.plotly_chart(fig, use_container_width=True)
        if sel in WERKE.standort_id.values:
            st.caption("Detailansicht inklusive Layout unter 'Werk im Detail'.")


def layout_plot(w, p, farbe="Auslastung"):
    h = HAL[HAL.standort_id == w]
    a = AUS[(AUS.periode == p) & (AUS.standort_id == w)].merge(
        ANL[["anlage_id", "x", "y", "breite", "tiefe"]], on="anlage_id").merge(
        OEE[OEE.periode == p][["anlage_id", "oee"]], on="anlage_id")
    fig = go.Figure()
    for _, r in h.iterrows():
        lager = r.halle_id.startswith("L")
        fig.add_shape(type="rect", x0=r.x, y0=r.y, x1=r.x + r.breite, y1=r.y + r.tiefe,
                      line=dict(color=NAVY, width=1.5), fillcolor=XGREY if lager else "#FAFAFD", layer="below")
        fig.add_annotation(x=r.x + 1.5, y=r.y + r.tiefe - 1.5, text=f"<b>{r.bezeichnung}</b>", showarrow=False,
                           xanchor="left", yanchor="top", font=dict(size=11, color=NAVY))
        if lager and w in BST.standort_id.values:
            b = BST[(BST.periode == p) & (BST.standort_id == w)].iloc[0]
            rw = f"Rohware {fmt_int(b.rohware_teur)} T€<br>Halbware {fmt_int(b.halbware_teur)} T€"
            fw = f"Fertigware {fmt_int(b.fertigware_teur)} T€"
            txt = rw if "Roh" in r.bezeichnung else fw if "Fertig" in r.bezeichnung else f"{rw}<br>{fw}"
            fig.add_annotation(x=r.x + r.breite / 2, y=r.y + r.tiefe / 2, text=txt, showarrow=False,
                               font=dict(size=11, color=MID))
    for _, r in a.iterrows():
        if farbe == "Auslastung":
            col = status_of(r.auslastung)[1]
        else:
            col = RED if r.oee < 0.65 else AMBER if r.oee < 0.72 else MID if r.oee < 0.8 else LIGHT
        fig.add_shape(type="rect", x0=r.x, y0=r.y, x1=r.x + r.breite, y1=r.y + r.tiefe,
                      line=dict(color=NAVY, width=0.8), fillcolor=col, layer="below")
    fig.add_trace(go.Scatter(
        x=a.x + a.breite / 2, y=a.y + a.tiefe / 2, mode="text",
        text=[f"{v*100:.0f}" if farbe == "Auslastung" else f"{o*100:.0f}" for v, o in zip(a.auslastung, a.oee)],
        textfont=dict(size=10, color=[("white" if (status_of(v)[1] in (RED, MID) if farbe == "Auslastung" else o < 0.8) else NAVY)
                                       for v, o in zip(a.auslastung, a.oee)]),
        customdata=a.anlage_id,
        hovertext=[f"<b>{b}</b><br>{t}<br>Auslastung {fmt_pct(u)}<br>Bedarf {fmt_int(bh)} h / Kapa {fmt_int(k)} h<br>OEE {fmt_pct(o)}"
                   for b, t, u, bh, k, o in zip(a.bezeichnung, a.technologie, a.auslastung, a.bedarf_h, a.kapa_h_quartal, a.oee)],
        hoverinfo="text", showlegend=False))
    xmax, ymax = (h.x + h.breite).max(), (h.y + h.tiefe).max()
    fig.update_xaxes(visible=False, range=[-3, xmax + 3])
    fig.update_yaxes(visible=False, range=[-3, ymax + 3], scaleanchor="x")
    return base_layout(fig, int(np.clip(60 + 760 * (ymax + 6) / (xmax + 6), 300, 640)))


def seite_werk():
    opts = WERKE.standort_id.tolist()
    cur = st.session_state.get("sel_site")
    w = st.selectbox("Werk", opts, index=opts.index(cur) if cur in opts else 0, format_func=lambda x: NAME[x])
    st.session_state["sel_site"] = w
    k = WK.set_index("standort_id").loc[w]
    a = AUS[(AUS.periode == per) & (AUS.standort_id == w)]
    top = a.sort_values("auslastung", ascending=False).iloc[0]
    headline(NAME[w], f"{int(k.engpaesse)} von {int(k.anlagen)} Anlagen über 95 %, kritischster Engpass {top.bezeichnung} mit {fmt_pct(top.auslastung)}")
    c = st.columns(6)
    kpi(c[0], "Auslastung", fmt_pct(k.auslastung), delta("auslastung", w))
    kpi(c[1], "Ø OEE", fmt_pct(k.oee), delta("oee", w))
    kpi(c[2], "Liefertreue", fmt_pct(k.liefertreue, 1), delta("liefertreue", w))
    kpi(c[3], "Ausschussquote", fmt_pct(k.ausschussquote, 1), delta("ausschussquote", w))
    kpi(c[4], "Bestand", f"{fmt_int(k.bestand)} T€")
    kpi(c[5], "Reichweite", f"{k.reichweite_tage:.0f} Tage")
    st.write("")
    l, r = st.columns([2.2, 1])
    with l:
        farbe = st.radio("Einfärbung Layout", ["Auslastung", "OEE"], horizontal=True)
        ev = st.plotly_chart(layout_plot(w, per, farbe), use_container_width=True, on_select="rerun",
                             selection_mode="points", key=f"lay_{w}")
        if farbe == "Auslastung":
            status_legend()
        else:
            st.markdown(f"<div class='note'>OEE: <span class='legend-dot' style='background:{LIGHT}'></span>≥ 80 %"
                        f"<span class='legend-dot' style='background:{MID}'></span>72 bis 80 %"
                        f"<span class='legend-dot' style='background:{AMBER}'></span>65 bis 72 %"
                        f"<span class='legend-dot' style='background:{RED}'></span>< 65 %</div>", unsafe_allow_html=True)
        st.caption("Beispiellayout. Zahl in der Anlage = Auslastung bzw. OEE in %. Anlage anklicken für Verlauf.")
    pts = [p for p in (ev.selection.points if ev and ev.selection else []) if p.get("customdata")]
    anl_sel = pts[0]["customdata"] if pts else top.anlage_id
    with r:
        st.markdown("**Top Engpässe**")
        t = a.sort_values("auslastung", ascending=False).head(8)[["bezeichnung", "auslastung", "bedarf_h", "kapa_h_quartal"]]
        t["luecke_h"] = (t.bedarf_h - t.kapa_h_quartal).clip(lower=0)
        st.dataframe(t[["bezeichnung", "auslastung", "luecke_h"]], hide_index=True, use_container_width=True,
                     column_config={"bezeichnung": "Anlage",
                                    "auslastung": st.column_config.ProgressColumn("Auslastung", format="percent", min_value=0, max_value=1.2),
                                    "luecke_h": st.column_config.NumberColumn("Fehlende h", format="%.0f")})
        hist = AUS[AUS.anlage_id == anl_sel].sort_values("periode")
        oh = OEE[OEE.anlage_id == anl_sel].sort_values("periode")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=hist.periode, y=hist.auslastung, name="Auslastung", line=dict(color=NAVY, width=2.5)))
        fig.add_trace(go.Scatter(x=oh.periode, y=oh.oee, name="OEE", line=dict(color=MID, width=2, dash="dot")))
        fig.add_hline(y=1.0, line=dict(color=RED, width=1, dash="dash"))
        base_layout(fig, 260, title=dict(text=f"Verlauf {ANL.set_index('anlage_id').at[anl_sel, 'bezeichnung']}", font=dict(size=13)),
                    legend=dict(orientation="h", y=-0.25), yaxis=dict(tickformat=".0%", gridcolor=XGREY))
        st.plotly_chart(fig, use_container_width=True)
        mix = BEL[(BEL.periode == per) & (BEL.anlage_id == anl_sel)]
        st.caption("Produktmix: " + ", ".join(f"{PFNAME[p]} {fmt_int(h)} h" for p, h in zip(mix.pf_id, mix.bedarf_h)))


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
    st.plotly_chart(fig, use_container_width=True)

    l, r = st.columns([1, 1])
    with l:
        w = st.selectbox("Werk für Zeitverlauf je Anlage", WERKE.standort_id, format_func=lambda x: NAME[x])
        h = AUS[AUS.standort_id == w].pivot(index="bezeichnung", columns="periode", values="auslastung")
        h = h.loc[h[per].sort_values(ascending=True).index]
        fig = go.Figure(go.Heatmap(z=h.values, x=h.columns, y=h.index, zmin=0.5, zmax=1.1,
                                   colorscale=[[0, PALE], [0.5, LIGHT], [0.75, MID], [0.83, AMBER], [1, RED]],
                                   showscale=False, hovertemplate="%{y}<br>%{x}: %{z:.0%}<extra></extra>"))
        base_layout(fig, max(320, 16 * len(h)))
        st.plotly_chart(fig, use_container_width=True)
    with r:
        st.markdown("**Engpassanlagen im Netzwerk (≥ 95 %)**")
        e = AUS[(AUS.periode == per) & (AUS.auslastung >= 0.95)].sort_values("auslastung", ascending=False).copy()
        e["Werk"] = e.standort_id.map(KURZ)
        e["luecke_h"] = (e.bedarf_h - e.kapa_h_quartal).clip(lower=0)
        st.dataframe(e[["Werk", "bezeichnung", "auslastung", "luecke_h"]], hide_index=True, use_container_width=True,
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
        st.plotly_chart(fig, use_container_width=True)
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
        st.plotly_chart(fig, use_container_width=True)
        st.markdown("**Reichweite in Tagen**")
        st.dataframe(b.sort_values("reichweite", ascending=False)[["Standort", "gesamt", "reichweite"]], hide_index=True,
                     use_container_width=True, height=230,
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
    st.plotly_chart(fig, use_container_width=True)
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
    st.plotly_chart(fig, use_container_width=True)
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
    st.dataframe(D["Readme"], hide_index=True, use_container_width=True)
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
    st.dataframe(D[blatt].head(200), hide_index=True, use_container_width=True)


{"Netzwerk": seite_netzwerk, "Werk im Detail": seite_werk, "Kapazität und Engpässe": seite_kapa,
 "Bestände": seite_bestand, "Komplexitätsmatrix": seite_matrix, "Verlagerungssimulation": seite_sim,
 "Datenmodell und Upload": seite_daten}[seite]()
