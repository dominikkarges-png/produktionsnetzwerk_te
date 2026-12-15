"""
TENTE | OPEX Cockpit: interaktive Kartenkomponente (Netzwerk > Werk > Layout).
Die komplette Interaktion (Zoom, Filter, Zeitachse, Drill-down) läuft im Browser.
Python liefert nur die Daten als JSON und die Bibliotheken (d3, topojson) inline.
"""
import json
from pathlib import Path


APP_DIR = Path(__file__).parent


def _asset(name: str) -> str:
    for p in (APP_DIR / "assets" / name, APP_DIR / "data" / name, APP_DIR / name):
        if p.exists():
            return p.read_text(encoding="utf-8")
    raise FileNotFoundError(name)


def build_payload(D: dict) -> dict:
    sto, lief, pf = D["Standorte"], D["Lieferanten"], D["Produktfamilien"]
    hal, anl, bel, oee = D["Hallen"], D["Anlagen"], D["Belastung"].copy(), D["OEE"].copy()
    bst, flu, kpi = D["Bestaende"].copy(), D["Materialfluss"].copy(), D["KPIs"].copy()
    for df in (bel, oee, bst, flu, kpi):
        df["periode"] = df["periode"].astype(str)
    perioden = sorted(bel.periode.unique())

    aus = bel.groupby(["periode", "standort_id", "anlage_id"], as_index=False).bedarf_h.sum()
    aus = aus.merge(anl[["anlage_id", "kapa_h_quartal", "technologie"]], on="anlage_id")
    aus["u"] = aus.bedarf_h / aus.kapa_h_quartal
    oee["oee"] = oee.verfuegbarkeit * oee.leistung * oee.qualitaet
    pfname = dict(zip(pf.pf_id, pf.produktfamilie))

    flows, plant, stock, mstate, tech = {}, {}, {}, {}, {}
    for p in perioden:
        f = flu[flu.periode == p]
        flows[p] = [[r.von_id, r.nach_id, r.flusstyp, r.materialart, int(r.wert_teur)] for r in f.itertuples()]

        a = aus[aus.periode == p]
        o = oee[oee.periode == p].set_index("anlage_id")
        b = bst[bst.periode == p].set_index("standort_id")
        k = kpi[kpi.periode == p].set_index("standort_id")
        plant[p], stock[p], tech[p] = {}, {}, {}
        for sid, g in a.groupby("standort_id"):
            row = b.loc[sid]
            best = row.rohware_teur + row.halbware_teur + row.fertigware_teur
            plant[p][sid] = dict(
                u=round(g.bedarf_h.sum() / g.kapa_h_quartal.sum(), 4),
                eng=int((g.u >= 0.95).sum()), n=int(len(g)),
                oee=round(float(o.loc[g.anlage_id, "oee"].mean()), 4),
                otd=round(float(k.at[sid, "liefertreue"]), 4),
                scrap=round(float(k.at[sid, "ausschussquote"]), 4),
                rev=int(k.at[sid, "umsatz_teur"]),
                reach=round(best / (row.herstellkosten_quartal_teur / 90), 1),
            )
            t = g.groupby("technologie")[["bedarf_h", "kapa_h_quartal"]].sum()
            tech[p][sid] = [[tn, round(r.bedarf_h / r.kapa_h_quartal, 4)] for tn, r in t.iterrows()]
        for sid, row in b.iterrows():
            stock[p][sid] = [int(row.rohware_teur), int(row.halbware_teur), int(row.fertigware_teur)]
        mix = bel[bel.periode == p].groupby("anlage_id")
        mstate[p] = {}
        for r in a.itertuples():
            oo = o.loc[r.anlage_id]
            mx = mix.get_group(r.anlage_id)
            mstate[p][r.anlage_id] = [
                round(r.u, 4), round(float(oo.oee), 4), round(float(oo.verfuegbarkeit), 3),
                round(float(oo.leistung), 3), round(float(oo.qualitaet), 3), int(r.bedarf_h),
                [[pfname[x], int(h)] for x, h in zip(mx.pf_id, mx.bedarf_h)],
            ]

    halls = {s: [[r.halle_id, r.bezeichnung, r.x, r.y, r.breite, r.tiefe] for r in g.itertuples()]
             for s, g in hal.groupby("standort_id")}
    machines = {s: [[r.anlage_id, r.bezeichnung, r.technologie, r.halle_id, r.x, r.y, r.breite, r.tiefe, int(r.kapa_h_quartal)]
                    for r in g.itertuples()] for s, g in anl.groupby("standort_id")}
    return dict(
        periods=perioden,
        sites=[[r.standort_id, r.name, r.stadt, r.typ, r.land, r.lat, r.lon, int(r.mitarbeiter)] for r in sto.itertuples()],
        suppliers=[[r.lieferant_id, r.name, r.warengruppe, r.stadt, r.lat, r.lon] for r in lief.itertuples()],
        flows=flows, plant=plant, stock=stock, tech=tech, mstate=mstate, halls=halls, machines=machines,
    )


def build_html(D: dict, period: str, height: int = 820) -> str:
    payload = build_payload(D)
    payload["init"] = period
    return (TEMPLATE.replace("/*__D3__*/", _asset("d3.min.js"))
            .replace("/*__TOPO__*/", _asset("topojson-client.min.js"))
            .replace("__WORLD__", _asset("countries-50m.json"))
            .replace("__DATA__", json.dumps(payload, ensure_ascii=False))
            .replace("__HEIGHT__", str(height)))


TEMPLATE = r"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<style>
:root{--navy:#000055;--mid:#6688BB;--light:#BBCCEE;--pale:#E4E4F6;--grey:#999999;--lgrey:#D2D2D2;--xgrey:#EBEBEB;
--amber:#E8A33D;--red:#C8102E;--land:#E9ECF4;--bg:#F7F8FB;--panel:#FFFFFF;--line:#DADDE8}
*{box-sizing:border-box}
html,body{margin:0;height:__HEIGHT__px;font-family:Calibri,"Segoe UI",system-ui,sans-serif;color:var(--navy);background:#fff;overflow:hidden}
#app{position:relative;width:100%;height:__HEIGHT__px;background:var(--bg);border:1px solid var(--line);border-radius:10px;overflow:hidden}
svg{display:block}
/* Kopfzeile */
#top{position:absolute;left:0;right:0;top:0;height:56px;display:flex;align-items:center;gap:18px;padding:0 18px;
 background:rgba(255,255,255,.92);border-bottom:1px solid var(--line);z-index:20}
#crumbs{display:flex;align-items:center;gap:8px;font-size:15px;white-space:nowrap}
#crumbs span{cursor:pointer;color:var(--mid)}#crumbs span.cur{color:var(--navy);font-weight:700;cursor:default}
#crumbs i{color:var(--lgrey);font-style:normal}
#filters{display:flex;gap:6px;flex-wrap:wrap;margin-left:auto;align-items:center}
.chip{font-size:12.5px;padding:5px 11px;border:1px solid var(--line);border-radius:999px;background:#fff;cursor:pointer;user-select:none;
 color:var(--grey);transition:all .2s;display:flex;align-items:center;gap:6px}
.chip .dot{width:9px;height:9px;border-radius:50%;background:var(--lgrey)}
.chip.on{color:var(--navy);border-color:var(--navy)}
.sep{width:1px;height:22px;background:var(--line);margin:0 4px}
.seg{display:flex;border:1px solid var(--line);border-radius:999px;overflow:hidden}
.seg div{font-size:12.5px;padding:5px 11px;cursor:pointer;color:var(--grey);background:#fff}
.seg div.on{background:var(--navy);color:#fff}
/* Karte */
#stage{position:absolute;left:0;top:56px;right:0;bottom:64px}
#map,#layout{position:absolute;inset:0;transition:opacity .55s ease}
#layout{opacity:0;pointer-events:none}
.land{fill:var(--land);stroke:#fff;stroke-width:.7px;vector-effect:non-scaling-stroke}
.flow{fill:none;stroke-linecap:round;vector-effect:non-scaling-stroke;stroke-dasharray:7 9;animation:dash 1.6s linear infinite;transition:opacity .4s}
.flow:hover{stroke-opacity:1!important}
@keyframes dash{to{stroke-dashoffset:-16}}
.node{transition:opacity .45s}
.lbl{font-size:12px;fill:var(--navy);paint-order:stroke;stroke:#fff;stroke-width:3.5px;stroke-linejoin:round;pointer-events:none}
.lbl.small{font-size:10.5px;fill:var(--mid)}
.vlab rect{fill:#fff;stroke:var(--line)}.vlab text{font-size:10.5px;fill:var(--navy)}
.plant{cursor:pointer}
.plant:hover .badge{fill:#11117a}
/* Panel */
#panel{position:absolute;top:72px;right:16px;bottom:80px;width:356px;background:var(--panel);border:1px solid var(--line);border-radius:10px;
 overflow-y:auto;padding:18px 18px 14px;z-index:15;transition:opacity .3s}
#panel{transition:transform .45s ease, opacity .3s}
#panel.closed{transform:translateX(392px)}
#ptog{position:absolute;top:84px;right:384px;width:26px;height:44px;background:#fff;border:1px solid var(--line);border-right:none;border-radius:8px 0 0 8px;
 z-index:16;cursor:pointer;display:flex;align-items:center;justify-content:center;transition:right .45s ease}
#ptog.closed{right:0}
#ptog:hover{background:var(--bg)}
#panel h2{font-size:19px;margin:0 0 2px}
#panel .sub{font-size:12.5px;color:var(--grey);margin-bottom:14px}
#panel h3{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--grey);margin:18px 0 8px;font-weight:600}
.kpis{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.kpi{border-top:2px solid var(--navy);background:var(--bg);padding:8px 10px}
.kpi .l{font-size:11px;color:var(--grey)}.kpi .v{font-size:21px;font-weight:700;line-height:1.15}.kpi .d{font-size:11px;color:var(--mid)}
.row{display:flex;align-items:center;gap:8px;font-size:13px;padding:5px 0;border-bottom:1px solid var(--xgrey)}
.row.click{cursor:pointer}.row.click:hover{background:var(--bg)}
.row .n{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row .bar{width:72px;height:7px;background:var(--xgrey);border-radius:4px;overflow:hidden}
.row .bar i{display:block;height:100%;border-radius:4px}
.row .v{width:52px;text-align:right;font-variant-numeric:tabular-nums}
.sdot{width:9px;height:9px;border-radius:50%;flex:none}
.btn{display:block;width:100%;margin-top:16px;padding:10px;border:none;border-radius:8px;background:var(--navy);color:#fff;font-size:14px;cursor:pointer;font-family:inherit}
.btn:hover{background:#11117a}
.btn.ghost{background:#fff;color:var(--navy);border:1px solid var(--navy)}
.stock{display:flex;height:12px;border-radius:3px;overflow:hidden;margin:6px 0 4px}
.legend-s{display:flex;gap:12px;font-size:11.5px;color:var(--grey)}
.legend-s b{display:inline-block;width:9px;height:9px;margin-right:4px;vertical-align:middle}
/* Zeitachse */
#time{position:absolute;left:0;right:0;bottom:0;height:64px;display:flex;align-items:center;gap:14px;padding:0 18px;background:#fff;border-top:1px solid var(--line);z-index:20}
#play{width:34px;height:34px;border-radius:50%;border:1px solid var(--navy);background:#fff;color:var(--navy);cursor:pointer;font-size:13px;flex:none}
#play.on{background:var(--navy);color:#fff}
#ticks{flex:1;display:flex;position:relative;height:40px;align-items:center}
#ticks:before{content:"";position:absolute;left:0;right:0;top:50%;height:2px;background:var(--xgrey)}
.tick{flex:1;text-align:center;position:relative;cursor:pointer;font-size:12px;color:var(--grey);padding-top:26px}
.tick:before{content:"";position:absolute;left:50%;top:13px;width:10px;height:10px;margin-left:-5px;border-radius:50%;background:#fff;border:2px solid var(--lgrey);transition:all .2s}
.tick.on{color:var(--navy);font-weight:700}.tick.on:before{background:var(--navy);border-color:var(--navy);transform:scale(1.25)}
#legend{display:flex;gap:14px;font-size:11.5px;color:var(--grey);white-space:nowrap}
#legend b{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:5px;vertical-align:-1px}
/* Tooltip */
#tip{position:absolute;pointer-events:none;background:#fff;border:1px solid var(--line);border-radius:8px;padding:8px 11px;font-size:12.5px;
 line-height:1.45;opacity:0;transition:opacity .15s;z-index:50;max-width:260px}
#tip b{font-size:13px}
#nav{position:absolute;left:16px;top:72px;z-index:16;display:flex;flex-direction:column;gap:10px;align-items:flex-start}
#back{display:none;align-items:center;gap:8px;padding:8px 14px 8px 11px;background:var(--navy);color:#fff;border-radius:999px;font-size:13.5px;cursor:pointer;white-space:nowrap}
#back:hover{background:#11117a}
#back svg{flex:none}
#zoomctl{display:flex;flex-direction:column;border:1px solid var(--line);border-radius:10px;overflow:hidden;background:#fff}
#zoomctl div{width:40px;height:40px;display:flex;align-items:center;justify-content:center;cursor:pointer;font-size:20px;color:var(--navy);user-select:none}
#zoomctl div+div{border-top:1px solid var(--line)}
#zoomctl div:hover{background:var(--bg)}
.hall{fill:#fff;stroke:var(--navy);stroke-width:1.2}
.hall.store{fill:#F1F2F7}
.hlab{font-size:12px;font-weight:700;fill:var(--navy)}
.mach{cursor:pointer;transition:fill .5s}
.mach:hover{stroke-width:2.2}
.mtxt{font-size:10.5px;pointer-events:none;font-variant-numeric:tabular-nums}
.slab{font-size:11.5px;fill:var(--mid)}
</style></head>
<body><div id="app">
 <div id="top">
  <div id="crumbs"></div>
  <div id="filters"></div>
 </div>
 <div id="stage"><svg id="map"></svg><svg id="layout"></svg></div>
 <div id="nav"><div id="back"></div>
  <div id="zoomctl"><div id="zin" title="Hineinzoomen">+</div><div id="zout" title="Herauszoomen, am Anschlag eine Ebene zurück">&minus;</div><div id="zhome" title="Ansicht zurücksetzen">&#x2922;</div></div></div>
 <div id="panel"></div><div id="ptog" title="Seitenleiste ein- oder ausblenden"></div>
 <div id="time"><button id="play" title="Zeitverlauf abspielen">&#9654;</button><div id="ticks"></div><div id="legend"></div></div>
 <div id="tip"></div>
</div>
<script>/*__D3__*/</script>
<script>/*__TOPO__*/</script>
<script>
const WORLD = __WORLD__;
const D = __DATA__;
const C = {navy:"#000055",mid:"#6688BB",light:"#BBCCEE",pale:"#E4E4F6",grey:"#999999",lgrey:"#D2D2D2",xgrey:"#EBEBEB",amber:"#E8A33D",red:"#C8102E"};
const FT = {"Zukauf":C.grey,"Intercompany":C.navy,"Distribution":C.mid};
const S = {period:D.init, level:0, plant:null, machine:null, color:"u", mflow:true, fitK:1,
  show:{Vertrieb:true,Lieferanten:false,Zukauf:false,Intercompany:true,Distribution:true,"Bestände":false,"Auslastung":true}};
const de = (x,d=0)=>x.toLocaleString("de-DE",{minimumFractionDigits:d,maximumFractionDigits:d});
const pct = (x,d=0)=>de(x*100,d)+" %";
const teur = x=> x>=1000 ? de(x/1000,1)+" Mio. €" : de(x)+" T€";
const stat = u=> u>=1 ? C.red : u>=.95 ? C.amber : u>=.8 ? C.mid : C.light;
const statO = o=> o<.65 ? C.red : o<.72 ? C.amber : o<.8 ? C.mid : C.light;
const txtOn = col=> (col===C.red||col===C.mid) ? "#fff" : C.navy;

// ------------------------------------------------------------ Stammdaten
const SITES = D.sites.map(s=>({id:s[0],name:s[1],city:s[2],type:s[3],land:s[4],lat:s[5],lon:s[6],ma:s[7]}));
const SUP = D.suppliers.map(s=>({id:s[0],name:s[1],group:s[2],city:s[3],lat:s[4],lon:s[5],type:"Lieferant"}));
const ALL = {}; SITES.forEach(s=>ALL[s.id]=s); SUP.forEach(s=>ALL[s.id]=s);
const PLANTS = SITES.filter(s=>s.type==="Werk");

// ------------------------------------------------------------ Grundgerüst
const stage = document.getElementById("stage");
let W = stage.clientWidth, H = stage.clientHeight;
let PANEL_W = 372; const PANEL_FULL = 372; const PANEL_X0 = 270;
const svg = d3.select("#map").attr("width",W).attr("height",H);
const proj = d3.geoMercator().fitExtent([[20,20],[W-PANEL_W-30,H-20]], {type:"MultiPoint",coordinates:[[-130,-48],[155,72]]});
const path = d3.geoPath(proj);
const gZoom = svg.append("g");
const gLand = gZoom.append("g");
const gFlow = gZoom.append("g");
const gNode = gZoom.append("g");
const gVlab = gZoom.append("g");
const countries = topojson.feature(WORLD, WORLD.objects.countries);
gLand.selectAll("path").data(countries.features.filter(f=>f.id!=="010")).join("path").attr("class","land").attr("d",path);
const P = id=>{const s=ALL[id];return proj([s.lon,s.lat]);};
let K = 1;
const zoom = d3.zoom().scaleExtent([.6,80]).on("zoom",e=>{gZoom.attr("transform",e.transform);K=e.transform.k;rescale();});
svg.call(zoom).on("dblclick.zoom",null);

const tip = d3.select("#tip");
function showTip(ev,html){const r=document.getElementById("app").getBoundingClientRect();
  tip.html(html).style("opacity",1);
  let x=ev.clientX-r.left+14,y=ev.clientY-r.top+14; const tw=tip.node().offsetWidth;
  if(x+tw>r.width-10)x=ev.clientX-r.left-tw-14; tip.style("left",x+"px").style("top",y+"px");}
const hideTip=()=>tip.style("opacity",0);

// ------------------------------------------------------------ Hilfsfunktionen Kurven
function curve(a,b){const [x0,y0]=a,[x1,y1]=b,dx=x1-x0,dy=y1-y0;const cx=(x0+x1)/2-dy*.2,cy=(y0+y1)/2+dx*.2;
  return {d:`M${x0},${y0}Q${cx},${cy} ${x1},${y1}`,mid:[.25*x0+.5*cx+.25*x1,.25*y0+.5*cy+.25*y1]};}

// ------------------------------------------------------------ Knoten zeichnen
const factory = "M-8,7V-1l4.5-3.2V-.5L1-3.7V-.5l4-3V-9h3v16Z";
function arcPath(u){const a=Math.min(u,1)*2*Math.PI;return d3.arc()({innerRadius:18.5,outerRadius:22,startAngle:0,endAngle:a});}

const supSel = gNode.selectAll(".sup").data(SUP).join("g").attr("class","node sup");
supSel.append("path").attr("d",d3.symbol(d3.symbolTriangle,70)).attr("fill",C.lgrey).attr("stroke",C.grey);
supSel.append("text").attr("class","lbl small").attr("y",16).attr("text-anchor","middle").text(d=>d.name);
supSel.on("mousemove",(e,d)=>showTip(e,`<b>${d.name}</b><br>Lieferant | ${d.group}<br>${d.city}`)).on("mouseleave",hideTip);

const vgSel = gNode.selectAll(".vg").data(SITES.filter(s=>s.type==="Vertrieb")).join("g").attr("class","node vg");
vgSel.append("circle").attr("r",6.5).attr("fill",C.pale).attr("stroke",C.mid).attr("stroke-width",1.6);
vgSel.append("text").attr("class","lbl small").attr("y",19).attr("text-anchor","middle").text(d=>d.city);
vgSel.on("mousemove",(e,d)=>{const st=D.stock[S.period][d.id];
  showTip(e,`<b>${d.name}</b><br>Vertriebsgesellschaft | ${d.city}<br>Fertigware ${teur(st?st[2]:0)}`);}).on("mouseleave",hideTip);

const plSel = gNode.selectAll(".plant").data(PLANTS).join("g").attr("class","node plant");
plSel.append("circle").attr("r",22).attr("fill","#fff").attr("stroke",C.xgrey).attr("stroke-width",1);
plSel.append("path").attr("class","ring");
plSel.append("circle").attr("class","badge").attr("r",16).attr("fill",C.navy);
plSel.append("path").attr("d",factory).attr("fill","#fff");
plSel.append("text").attr("class","lbl").attr("y",38).attr("text-anchor","middle").style("font-weight",700).text(d=>d.city);
plSel.append("text").attr("class","lbl small ulab").attr("y",52).attr("text-anchor","middle");
plSel.on("mousemove",(e,d)=>{const p=D.plant[S.period][d.id];
  showTip(e,`<b>${d.name}</b><br>Auslastung ${pct(p.u)} | Engpassanlagen ${p.eng} von ${p.n}<br>OEE ${pct(p.oee)} | Liefertreue ${pct(p.otd,1)}<br><span style="color:${C.mid}">${S.level===1&&S.plant===d.id?"Klick öffnet das Werkslayout":"Klick zoomt ins Werk"}</span>`);})
 .on("mouseleave",hideTip)
 .on("click",(e,d)=>{e.stopPropagation();hideTip(); if(S.level===1&&S.plant===d.id) toLayout(); else toPlant(d.id);});

// Bestandsbalken (gestapelt Roh / Halb / Fertig)
const allNodes = gNode.selectAll(".plant,.vg");
allNodes.append("g").attr("class","stockbar");

function rescale(){
  const sz = K<1.4?.72:K<2.5?.86:1;
  gNode.selectAll(".node").attr("transform",d=>{const p=proj([d.lon,d.lat]);return `translate(${p[0]},${p[1]}) scale(${(d.type==="Werk"?sz:Math.max(sz,.85))/K})`;});
  plSel.each(function(d){const a=P(d.id); const up=PLANTS.some(o=>o.id!==d.id&&o.lat<d.lat&&Math.hypot((P(o.id)[0]-a[0])*K,(P(o.id)[1]-a[1])*K)<95*sz);
    d3.select(this).select(".lbl:not(.small)").attr("y",up?-34:38); d3.select(this).select(".ulab").attr("y",up?-48:52);});
  gVlab.selectAll(".vlab").style("display",d=>Math.hypot((d.a[0]-d.b[0])*K,(d.a[1]-d.b[1])*K)>130?null:"none");
  gVlab.selectAll(".vlab").attr("transform",d=>`translate(${d.mid[0]},${d.mid[1]}) scale(${1/K})`);
  const lab = K>2.6 || S.level>0;
  vgSel.select("text").style("opacity",d=>(lab||K>1.8)?1:0);
  supSel.select("text").style("opacity",d=>(S.level===1)?1:K>3?1:0);
  if(S.level===1){ const c=P(S.plant);
    gNode.selectAll(".vg,.sup").select(".lbl").style("opacity",d=>{const q=P(d.id);return Math.hypot((q[0]-c[0])*K,(q[1]-c[1])*K)<60?0:1;}); }
}

// ------------------------------------------------------------ Aktualisierung je Zustand
function update(anim=true){
  const per=S.period, pl=D.plant[per], st=D.stock[per];
  const t = d3.transition().duration(anim?650:0);
  // Werke: Ring = Auslastung
  plSel.select(".ring").transition(t).attr("d",d=>arcPath(pl[d.id].u)).attr("fill",d=>stat(pl[d.id].u))
      .style("opacity",S.show["Auslastung"]?1:0);
  plSel.select(".ulab").text(d=>S.show["Auslastung"]?`${pct(pl[d.id].u)} | ${pl[d.id].eng} Engpässe`:"");
  // Fokus
  const partners = new Set();
  if(S.plant){partners.add(S.plant); D.flows[per].forEach(f=>{if(f[0]===S.plant)partners.add(f[1]); if(f[1]===S.plant)partners.add(f[0]);});}
  const vis = d=>{ if(d.type==="Lieferant" && !S.show["Lieferanten"] && !(S.plant&&partners.has(d.id))) return 0;
                   if(d.type==="Vertrieb" && !S.show["Vertrieb"] && !(S.plant&&partners.has(d.id))) return 0;
                   if(S.plant) return partners.has(d.id)?1:.13; return 1;};
  gNode.selectAll(".node").style("opacity",vis).style("pointer-events",d=>vis(d)>.5?"all":"none");
  // Flüsse
  let fl = D.flows[per].filter(f=>S.show[f[2]] || (S.plant && (f[0]===S.plant||f[1]===S.plant)));
  if(S.plant) fl = fl.filter(f=>f[0]===S.plant||f[1]===S.plant);
  const vmax = d3.max(D.flows[per],f=>f[4]);
  const wsc = d3.scaleSqrt().domain([0,vmax]).range([.8,7.5]);
  const key = f=>f[0]+">"+f[1]+">"+f[3];
  const fs = gFlow.selectAll(".flow").data(fl,key);
  fs.exit().transition().duration(300).style("opacity",0).remove();
  const fe = fs.enter().append("path").attr("class","flow").style("opacity",0)
     .attr("d",f=>curve(P(f[0]),P(f[1])).d).attr("stroke",f=>FT[f[2]]).attr("stroke-width",f=>wsc(f[4]))
     .on("mousemove",(e,f)=>showTip(e,`<b>${f[2]}</b><br>${ALL[f[0]].city||ALL[f[0]].name} nach ${ALL[f[1]].city||ALL[f[1]].name}<br>${f[3]} | ${teur(f[4])} je Quartal`))
     .on("mouseleave",hideTip);
  fe.merge(fs).transition(t).style("opacity",f=>f[2]==="Intercompany"?.9:.6).attr("stroke-width",f=>wsc(f[4]));
  // Wertelabels in der Werksansicht
  const vl = S.level===1 ? fl.map(f=>({k:key(f),f,a:P(f[0]),b:P(f[1]),mid:curve(P(f[0]),P(f[1])).mid})) : [];
  const vs = gVlab.selectAll(".vlab").data(vl,d=>d.k);
  vs.exit().remove();
  const ve = vs.enter().append("g").attr("class","vlab");
  ve.append("rect").attr("rx",4).attr("height",17).attr("y",-9);
  ve.append("text").attr("y",4).attr("text-anchor","middle");
  ve.merge(vs).select("text").text(d=>teur(d.f[4]));
  ve.merge(vs).each(function(){const g=d3.select(this),w=g.select("text").node().getComputedTextLength()+10;g.select("rect").attr("x",-w/2).attr("width",w);});
  // Bestände
  const smax = d3.max(Object.values(st),v=>v[0]+v[1]+v[2]);
  const hs = d3.scaleLinear().domain([0,smax]).range([0,72]);
  allNodes.select(".stockbar").each(function(d){
    const v = st[d.id]||[0,0,0], g=d3.select(this), x = d.type==="Werk"?27:11;
    const segs=[[v[0],C.navy,"Rohware"],[v[1],C.mid,"Halbware"],[v[2],C.light,"Fertigware"]]; let y=0;
    const data = segs.map(s=>{const o={v:s[0],c:s[1],n:s[2],y0:y,h:hs(s[0])};y+=o.h;return o;});
    const r=g.selectAll("rect").data(data).join(en=>en.append("rect").attr("x",x).attr("width",10).attr("y",0).attr("height",0));
    r.attr("fill",s=>s.c).transition(t).attr("y",s=>-s.y0-s.h+8).attr("height",S.show["Bestände"]?s=>s.h:0);
    g.on("mousemove",e=>{showTip(e,`<b>Bestand ${d.city}</b><br>Rohware ${teur(v[0])}<br>Halbware ${teur(v[1])}<br>Fertigware ${teur(v[2])}`);e.stopPropagation();}).on("mouseleave",hideTip);
  });
  rescale();
  renderPanel();
  if(S.level===2) drawLayout(false);
  renderCrumbs();
}

// ------------------------------------------------------------ Kamera
function fitTo(points, maxK=14, dur=1300){
  const xs=points.map(p=>p[0]), ys=points.map(p=>p[1]);
  let [x0,x1,y0,y1]=[d3.min(xs),d3.max(xs),d3.min(ys),d3.max(ys)];
  const availW=W-PANEL_W-60, availH=H-60;
  const k=Math.max(.6,Math.min(maxK,.8*Math.min(availW/Math.max(x1-x0,1),availH/Math.max(y1-y0,1))));
  const cx=(x0+x1)/2, cy=(y0+y1)/2;
  const t=d3.zoomIdentity.translate(30+availW/2,30+availH/2).scale(k).translate(-cx,-cy); S.fitK=k;
  return svg.transition().duration(dur).ease(d3.easeCubicInOut).call(zoom.transform,t);
}
function home(dur=1300){ fitTo(PLANTS.map(s=>P(s.id)),14,dur); }
function world(){ fitTo(SITES.map(s=>P(s.id)).concat(SUP.map(s=>P(s.id))),14); }
function europe(){ fitTo([proj([-10,36]),proj([29,61])]); }

// ------------------------------------------------------------ Ebenen
function toNetwork(){
  const fromLayout=S.level===2; S.level=0; S.plant=null; S.machine=null;
  if(fromLayout) swapToMap();
  update(); home();
}
function toPlant(id){
  const fromLayout=S.level===2; S.level=1; S.plant=id; S.machine=null;
  if(fromLayout) swapToMap();
  update();
  const me=ALL[id];
  const near=[...new Set(D.flows[S.period].filter(f=>f[0]===id||f[1]===id).flatMap(f=>[f[0],f[1]]))]
     .filter(o=>d3.geoDistance([me.lon,me.lat],[ALL[o].lon,ALL[o].lat])*6371<2200);
  const pts=near.map(P); const c=P(id);
  pts.push([c[0]-14,c[1]-10],[c[0]+14,c[1]+10]); fitTo(pts,40);
}
function toLayout(){
  S.level=2; S.machine=null;
  const p=P(S.plant);
  const t=d3.zoomIdentity.translate((W-PANEL_W)/2,H/2).scale(70).translate(-p[0],-p[1]);
  svg.transition().duration(900).ease(d3.easeCubicIn).call(zoom.transform,t);
  d3.select("#map").transition().delay(350).duration(550).style("opacity",0);
  drawLayout(true);
  d3.select("#layout").style("pointer-events","all").style("transform","scale(.94)")
    .transition().delay(650).duration(600).style("opacity",1).style("transform","scale(1)");
  renderPanel(); renderCrumbs();
}
function swapToMap(){
  d3.select("#layout").transition().duration(400).style("opacity",0).on("end",function(){d3.select(this).style("pointer-events","none");});
  d3.select("#map").transition().duration(500).style("opacity",1);
}

// ------------------------------------------------------------ Werkslayout (Hallenplan)
const lsvg = d3.select("#layout").attr("width",W).attr("height",H);
const ldefs = lsvg.append("defs");
ldefs.html(`
 <pattern id="grid5" width="10" height="10" patternUnits="userSpaceOnUse"><path d="M10 0H0V10" fill="none" stroke="#E3E6EF" stroke-width=".5"/></pattern>
 <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#D2D2D2" stroke-width="1"/></pattern>
 <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0,0L10,5L0,10z" fill="#6688BB"/></marker>`);
const lz = lsvg.append("g");
const lzoom = d3.zoom().scaleExtent([.7,10]).on("zoom",e=>{lz.attr("transform",e.transform); LK=e.transform.k; LT=e.transform; placeBadges();});
let LT=d3.zoomIdentity;
let LK=1, wheelOut=0;
lsvg.call(lzoom).on("dblclick.zoom",null);
lsvg.on("wheel.level",e=>{ if(S.level!==2) return; if(e.deltaY>0 && LK<=.72){ if(++wheelOut>5){wheelOut=0;toPlant(S.plant);} } else wheelOut=0; });
let layoutFor=null, LG=null, hallLabels=[];
const lBadge = lsvg.append("g");   // Plaketten in konstanter Größe über dem Plan
const lHead = lsvg.append("g");    // fester Titel
function placeBadges(){
  lBadge.selectAll(".ov").attr("transform",d=>`translate(${LT.applyX(d.ax)},${LT.applyY(d.ay)})`);
  lBadge.selectAll(".bd").attr("transform",d=>`translate(${LT.applyX(d.cx)},${LT.applyY(d.cy)})`)
    .style("display",d=>(d.crit || d.w*LT.k>=40 && d.h*LT.k>=18)?null:"none");
  lBadge.selectAll(".bid").attr("transform",d=>`translate(${LT.applyX(d.cx)},${LT.applyY(d.ty)})`)
    .style("display",d=>(d.w*LT.k>=30)?null:"none");
}

function machineGlyph(g,kind,x,y,w,h,col){
  // Darstellung je Technologie in normierten Koordinaten u (Längsachse) und v (Querachse)
  const hor = w>=h, L = hor?w:h, Q = hor?h:w;
  const R = (u0,u1,v0,v1)=> hor ? [x+u0*w, y+v0*h, (u1-u0)*w, (v1-v0)*h] : [x+v0*w, y+u0*h, (v1-v0)*w, (u1-u0)*h];
  const Pt = (u,v)=> hor ? [x+u*w, y+v*h] : [x+v*w, y+u*h];
  const line = txtOn(col)==="#fff" ? "rgba(255,255,255,.75)" : "rgba(0,0,85,.55)";
  const rect=(r,fill,op=1,rx=1.5)=>g.append("rect").attr("x",r[0]).attr("y",r[1]).attr("width",Math.max(r[2],.5)).attr("height",Math.max(r[3],.5))
      .attr("rx",rx).attr("fill",fill).attr("fill-opacity",op).attr("stroke",C.navy).attr("stroke-width",.9).attr("class","part");
  const circ=(p,r,fill,stroke=C.navy)=>g.append("circle").attr("cx",p[0]).attr("cy",p[1]).attr("r",r).attr("fill",fill).attr("stroke",stroke).attr("stroke-width",.9).attr("class","part");
  const ln=(a,b,st=line,wd=1)=>g.append("line").attr("x1",a[0]).attr("y1",a[1]).attr("x2",b[0]).attr("y2",b[1]).attr("stroke",st).attr("stroke-width",wd);
  if(kind==="SG"){ // Spritzguss: Schließeinheit, Plastifizierzylinder, Trichter
    rect(R(0,.46,.08,.92),col); rect(R(.46,.96,.32,.68),col); circ(Pt(.74,.5),Q*.2,col);
    [.14,.3].forEach(u=>ln(Pt(u,.14),Pt(u,.86))); ln(Pt(.04,.25),Pt(.42,.25)); ln(Pt(.04,.75),Pt(.42,.75));
  } else if(kind==="ST"){ // Presse: Rahmen, Tisch, Säulen
    rect(R(.08,.92,.08,.92),col); rect(R(.3,.7,.3,.7),"#fff",.35);
    [[.18,.18],[.82,.18],[.18,.82],[.82,.82]].forEach(p=>circ(Pt(...p),Q*.07,"#fff"));
  } else if(kind==="SW"){ // Schweißzelle: Schutzzaun, Drehtisch, Roboter
    g.append("rect").attr("x",x).attr("y",y).attr("width",w).attr("height",h).attr("fill","none").attr("stroke",C.navy).attr("stroke-dasharray","3 2").attr("stroke-width",.9);
    circ(Pt(.34,.5),Q*.28,col); circ(Pt(.74,.5),Q*.13,col); ln(Pt(.74,.5),Pt(.45,.42),C.navy,2);
    ln(Pt(.2,.5),Pt(.48,.5));
  } else if(kind==="MV"){ // Montagelinie vollautomatisch: Transferband mit Stationen
    rect(R(0,1,.36,.64),col,.55); const n=Math.max(3,Math.round(L/(Q*1.1)));
    d3.range(n).forEach(i=>{const u0=(i+.15)/n,u1=(i+.85)/n; rect(R(u0,u1,.1,.9),col);});
  } else if(kind==="MH"){ // Montage halbautomatisch: Band und Arbeitsplätze mit Werker
    rect(R(0,1,.55,.8),col,.55); const n=3;
    d3.range(n).forEach(i=>{const u0=(i+.12)/n,u1=(i+.88)/n; rect(R(u0,u1,.08,.5),col); circ(Pt((u0+u1)/2,.93),Q*.08,"#fff");});
  } else if(kind==="MM"){ // Handarbeitsplatz: Werkbank und Werker
    rect(R(.04,.96,.12,.62),col); circ(Pt(.32,.85),Q*.11,"#fff"); circ(Pt(.68,.85),Q*.11,"#fff");
  } else if(kind==="PU"){ // PU-Gießkarussell mit Formen
    const c=Pt(.5,.5), r=Math.min(w,h)*.42; circ(c,r,col); circ(c,r*.35,"#fff",C.navy);
    d3.range(8).forEach(i=>{const a=i/8*2*Math.PI; circ([c[0]+Math.cos(a)*r*.7,c[1]+Math.sin(a)*r*.7],r*.14,"#fff");});
  } else rect(R(0,1,0,1),col);
}

function buildLayoutStatic(){
  const id=S.plant, halls=D.halls[id]||[], ms=D.machines[id]||[];
  lz.selectAll("*").remove();
  const xmax=d3.max(halls,h=>h[2]+h[4]), ymax=d3.max(halls,h=>h[3]+h[5]);
  const availW=W-PANEL_W-110, availH=H-120;
  const sc=Math.min(availW/(xmax+30), availH/(ymax+12));
  const ox=76+(availW-(xmax+30)*sc)/2+4*sc, oy=70+(availH-ymax*sc)/2;
  const X=x=>ox+x*sc, Y=(y,h)=>oy+(ymax-y-h)*sc;
  LG={sc,X,Y,xmax,ymax,ox,oy};
  // Kopf
  lHead.selectAll("*").remove();
  lHead.append("text").attr("x",PANEL_X0).attr("y",34).style("font-size","18px").style("font-weight",700).attr("fill",C.navy).text("Werkslayout "+ALL[id].city);
  lHead.append("text").attr("x",PANEL_X0).attr("y",53).attr("class","slab").attr("id","lsub");
  // Werksgelände mit Raster
  lz.append("rect").attr("x",X(-6)).attr("y",Y(-8,ymax+14)).attr("width",(xmax+26)*sc).attr("height",(ymax+14)*sc).attr("fill","url(#grid5)").attr("rx",6);
  // Hallen
  const gh=lz.append("g"); hallLabels=[];
  halls.forEach(h=>{const [hid,name,hx,hy,hw,hd]=h, x=X(hx), y=Y(hy,hd), w=hw*sc, d=hd*sc;
    const typ=hid[0];
    gh.append("rect").attr("x",x).attr("y",y).attr("width",w).attr("height",d)
      .attr("fill",typ==="B"?"url(#hatch)":typ==="L"?"#F4F5F9":"#FFFFFF").attr("stroke",C.navy).attr("stroke-width",1.4);
    // Stützenraster
    if(typ!=="B"){ const st=12; for(let cx=hx+st;cx<hx+hw-1;cx+=st) for(let cy=hy+st;cy<hy+hd-1;cy+=st)
        gh.append("rect").attr("x",X(cx)-1.6).attr("y",Y(cy,0)-1.6).attr("width",3.2).attr("height",3.2).attr("fill",C.lgrey); }
    // Regalzeilen im Lager
    if(typ==="L"){ const along = hd>=hw; const n=Math.max(3,Math.floor((along?hw:hd)/5.5));
      for(let i=0;i<n;i++){ const t=3+i*((along?hw:hd)-6)/n;
        if(along) gh.append("rect").attr("x",X(hx+t)).attr("y",Y(hy+4,hd-14)).attr("width",1.6*sc).attr("height",(hd-14)*sc).attr("fill","#DDE1EC").attr("stroke","#C5CADB").attr("stroke-width",.6);
        else gh.append("rect").attr("x",X(hx+4)).attr("y",Y(hy+t,1.6)).attr("width",(hw-8)*sc).attr("height",1.6*sc).attr("fill","#DDE1EC").attr("stroke","#C5CADB").attr("stroke-width",.6);}
    }
    hallLabels.push({ax:x,ay:y,name});
  });
  // Fahrwege: größte freie Zone zwischen den Anlagenreihen je Fertigungshalle
  const ga=lz.append("g");
  halls.filter(h=>h[0][0]==="H").forEach(h=>{const [hid,,hx,hy,hw,hd]=h; const m=ms.filter(x=>x[3]===hid);
    if(!m.length) return; const iv=m.map(x=>[x[5],x[5]+x[7]]).sort((a,b)=>a[0]-b[0]);
    let best=[hy+2,iv[0][0]], end=iv[0][1];
    iv.forEach(v=>{ if(v[0]-end>best[1]-best[0]) best=[end,v[0]]; end=Math.max(end,v[1]); });
    if(hy+hd-7-end>best[1]-best[0]) best=[end,hy+hd-7];
    const y0=best[0]+.6, y1=best[1]-.6; if(y1-y0<2) return;
    ga.append("rect").attr("x",X(hx+1)).attr("y",Y(y0,y1-y0)).attr("width",(hw-2)*sc).attr("height",(y1-y0)*sc).attr("fill","#F7F8FB");
    [y0,y1].forEach(yy=>ga.append("line").attr("x1",X(hx+1)).attr("x2",X(hx+hw-1)).attr("y1",Y(yy,0)).attr("y2",Y(yy,0)).attr("stroke",C.amber).attr("stroke-width",1.2).attr("stroke-dasharray","8 5").attr("opacity",.75));
  });
  // Tore Wareneingang und Versand an der Außenwand der Lager
  const gg=lz.append("g");
  halls.filter(h=>h[0][0]==="L").forEach(h=>{const [hid,name,hx,hy,hw,hd]=h; const xr=hx+hw;
    const tore = /Roh/.test(name)?[["Wareneingang",.5]]:/Fertig/.test(name)?[["Versand",.5]]:[["Versand",.3],["Wareneingang",.72]];
    tore.forEach(t=>{ const yc=hy+hd*t[1];
      gg.append("rect").attr("x",X(xr)-2).attr("y",Y(yc+4,0)).attr("width",4).attr("height",8*sc).attr("fill","#fff");
      [0,1,2].forEach(i=>gg.append("rect").attr("x",X(xr)+2).attr("y",Y(yc+3.4-i*2.6,0)).attr("width",5*sc).attr("height",1.8*sc).attr("fill",C.xgrey).attr("stroke",C.lgrey));
      gg.append("text").attr("x",X(xr)+6*sc+6).attr("y",Y(yc,0)+4).attr("class","slab").style("font-weight",600).text(t[0]);
    });
  });
  // Materialfluss zwischen Bereichen
  const gf=lz.append("g").attr("id","mflow");
  const ctr=h=>[X(h[2]+h[4]/2),Y(h[3]+h[5]/2,0)];
  const L=halls.filter(h=>h[0][0]==="L"), Hs=halls.filter(h=>h[0][0]==="H");
  const ein=L.find(h=>/Roh/.test(h[1]))||L[0], aus=L.find(h=>/Fertig|Versand/.test(h[1]))||L[0];
  const mont=Hs.filter(h=>/Montage/.test(h[1])), fert=Hs.filter(h=>!/Montage/.test(h[1]));
  const pairs=[]; fert.forEach(f=>{pairs.push([ein,f]); (mont.length?mont:[aus]).forEach(m=>pairs.push([f,m]));}); mont.forEach(m=>pairs.push([m,aus]));
  if(!fert.length) mont.forEach(m=>pairs.push([ein,m]));
  pairs.forEach(([a,b],i)=>{ if(!a||!b||a===b) return; const p=ctr(a),q=ctr(b),dx=q[0]-p[0],dy=q[1]-p[1];
    const cx=(p[0]+q[0])/2-dy*.18, cy=(p[1]+q[1])/2+dx*.18;
    gf.append("path").attr("d",`M${p[0]},${p[1]}Q${cx},${cy} ${q[0]},${q[1]}`).attr("fill","none").attr("stroke",C.mid).attr("stroke-width",2)
      .attr("stroke-opacity",.55).attr("stroke-dasharray","7 6").attr("vector-effect","non-scaling-stroke").attr("marker-end","url(#arr)").style("animation","dash 1.6s linear infinite");});
  gf.style("display",S.mflow?null:"none").style("pointer-events","none");
  // Nordpfeil und Maßstab
  const sx=X(0), sy=Y(-5,0)+18; const m20=20*sc;
  lz.append("rect").attr("x",sx).attr("y",sy).attr("width",m20/2).attr("height",4).attr("fill",C.navy);
  lz.append("rect").attr("x",sx+m20/2).attr("y",sy).attr("width",m20/2).attr("height",4).attr("fill","#fff").attr("stroke",C.navy);
  lz.append("text").attr("x",sx+m20+6).attr("y",sy+5).attr("class","slab").text("20 m");
  const nx=X(xmax)+30, ny=Y(ymax,0)+6;
  lz.append("path").attr("d",`M${nx},${ny}l7,18l-7,-5l-7,5z`).attr("fill",C.navy);
  lz.append("text").attr("x",nx).attr("y",ny+32).attr("text-anchor","middle").attr("class","slab").style("font-weight",700).text("N");
  // Anlagen
  lz.append("g").attr("id","machines");
  layoutFor=id;
}

function drawLayout(reset){
  if(reset||layoutFor!==S.plant||!LG) { buildLayoutStatic(); lsvg.call(lzoom.transform,d3.zoomIdentity); }
  const {sc,X,Y}=LG, id=S.plant, ms=D.machines[id]||[], st=D.stock[S.period][id], ms_=D.mstate[S.period];
  lHead.select("#lsub").text(`Beispiellayout | Einfärbung nach ${S.color==="u"?"Auslastung":"OEE"} | Hineinzoomen zeigt Kennzahlen je Anlage`);
  lz.select("#mflow").style("display",S.mflow?null:"none");
  // Lagerbestände als Etikett
  lBadge.selectAll("*").remove();
  (D.halls[id]||[]).filter(h=>h[0][0]==="L").forEach(h=>{ if(!st) return;
    const lines=/Roh/.test(h[1])?[["Rohware",st[0]],["Halbware",st[1]]]:/Fertig/.test(h[1])?[["Fertigware",st[2]]]:[["Rohware",st[0]],["Halbware",st[1]],["Fertigware",st[2]]];
    const ax=X(h[2]+h[4]/2), ay=Y(h[3]+h[5]/2,0), cx=0, cy=0, hh=lines.length*16+10;
    const g=lBadge.append("g").attr("class","ov").datum({ax,ay}).style("pointer-events","none");
    g.append("rect").attr("x",cx-62).attr("y",cy-hh/2).attr("width",124).attr("height",hh).attr("rx",6).attr("fill","#fff").attr("stroke",C.line||"#DADDE8");
    lines.forEach((l,i)=>{g.append("text").attr("x",cx-54).attr("y",cy-hh/2+19+i*16).attr("class","slab").text(l[0]);
      g.append("text").attr("x",cx+54).attr("y",cy-hh/2+19+i*16).attr("text-anchor","end").style("font-size","11.5px").style("font-weight",700).attr("fill",C.navy).text(teur(l[1]));});
  });
  const gm=lz.select("#machines"); gm.selectAll("*").remove(); const badges=[];
  ms.forEach(m=>{ const v=ms_[m[0]], val=S.color==="u"?v[0]:v[1], col=S.color==="u"?stat(v[0]):statO(v[1]);
    const x=X(m[4]), y=Y(m[5],m[7]), w=m[6]*sc, h=m[7]*sc, kind=m[0].split("-")[1].replace(/\d+/g,"");
    const g=gm.append("g").attr("class","mg").style("cursor","pointer");
    g.append("rect").attr("x",x-2).attr("y",y-2).attr("width",w+4).attr("height",h+4).attr("rx",3)
      .attr("fill",col).attr("fill-opacity",.16).attr("stroke",S.machine===m[0]?C.navy:"none").attr("stroke-width",2.2);
    machineGlyph(g,kind,x,y,w,h,col);
    badges.push({id:m[0],cx:x+w/2,cy:y+h/2,ty:y+h+11,w,h,col,txt:de(val*100)+" %",crit:S.color==="u"?v[0]>=.95:v[1]<.65,sid:m[0].split("-")[1]});
    g.on("mousemove",e=>showTip(e,`<b>${m[1]}</b><br>${m[2]}<br>Auslastung ${pct(v[0])} | OEE ${pct(v[1])}<br>Bedarf ${de(v[5])} h | Kapazität ${de(m[8])} h`))
     .on("mouseleave",hideTip).on("click",e=>{e.stopPropagation();S.machine=m[0];drawLayout(false);renderPanel();});
  });
  hallLabels.forEach(l=>{const g=lBadge.append("g").attr("class","ov").datum(l).style("pointer-events","none");
    g.append("text").attr("class","hlab").attr("x",7).attr("y",15).text(l.name);});
  const bd=lBadge.selectAll(".bd").data(badges).join("g").attr("class","bd").style("pointer-events","none");
  bd.append("rect").attr("x",-20).attr("y",-9).attr("width",40).attr("height",18).attr("rx",9).attr("fill","#fff").attr("stroke",d=>d.col).attr("stroke-width",1.8);
  bd.append("text").attr("y",4).attr("text-anchor","middle").attr("class","mtxt").style("font-weight",700).attr("fill",C.navy).text(d=>d.txt);
  lBadge.selectAll(".bid").data(badges).join("text").attr("class","bid").attr("text-anchor","middle").style("font-size","9.5px").attr("fill",C.grey).style("pointer-events","none").text(d=>d.sid);
  placeBadges();
}

// ------------------------------------------------------------ Panel
function qlab(p){const [y,m]=p.split("-");return "Q"+Math.ceil(+m/3)+" "+y.slice(2);}
function kpi(l,v,d=""){return `<div class="kpi"><div class="l">${l}</div><div class="v">${v}</div><div class="d">${d}</div></div>`;}
function prevP(){const i=D.periods.indexOf(S.period);return i>0?D.periods[i-1]:null;}
function dpp(cur,prev,inv=false){if(prev==null)return "";const d=(cur-prev)*100;return (d>=0?"+":"")+de(d,1)+" Pp ggü. Vorquartal";}
function urow(name,u,click,col){col=col||stat(u);return `<div class="row ${click?"click":""}" ${click?`data-go="${click}"`:""}><span class="sdot" style="background:${col}"></span><span class="n">${name}</span><span class="bar"><i style="width:${Math.min(u/1.2,1)*100}%;background:${col}"></i></span><span class="v">${pct(u)}</span></div>`;}
function renderPanel(){
  const per=S.period, pl=D.plant[per], pv=prevP(), plp=pv?D.plant[pv]:null, el=document.getElementById("panel"); let h="";
  if(S.level===0){
    const ids=Object.keys(pl), u=d3.sum(ids,i=>pl[i].u*pl[i].n)/d3.sum(ids,i=>pl[i].n);
    const eng=d3.sum(ids,i=>pl[i].eng), n=d3.sum(ids,i=>pl[i].n);
    const stk=d3.sum(Object.values(D.stock[per]),v=>v[0]+v[1]+v[2]);
    const worst=ids.sort((a,b)=>pl[b].eng-pl[a].eng)[0];
    h+=`<h2>Produktionsnetzwerk</h2><div class="sub">${PLANTS.length} Werke, ${SITES.length-PLANTS.length} Vertriebsgesellschaften | Stichtag ${per}</div>`;
    h+=`<div class="kpis">${kpi("Auslastung Netzwerk",pct(u))}${kpi("Engpassanlagen",eng,"von "+n+" Anlagen über 95 %")}${kpi("Bestand gesamt",teur(stk))}${kpi("Umsatz Werke",teur(d3.sum(ids,i=>pl[i].rev)),"je Quartal")}</div>`;
    h+=`<h3>Werke nach Auslastung</h3>`;
    PLANTS.slice().sort((a,b)=>pl[b.id].u-pl[a.id].u).forEach(p=>h+=urow(p.city+(pl[p.id].eng?` <span style="color:${C.grey}">(${pl[p.id].eng} Engp.)</span>`:""),pl[p.id].u,p.id));
    h+=`<h3>Kernaussage</h3><div style="font-size:13px;line-height:1.5">Engpässe konzentrieren sich auf <b>${ALL[worst].city}</b> mit ${pl[worst].eng} Anlagen über 95 %. Werk anklicken, um Warenströme und Layout zu sehen.</div>`;
  } else if(S.level===1){
    const p=pl[S.plant], q=plp?plp[S.plant]:null, s=D.stock[per][S.plant], tot=s[0]+s[1]+s[2], fl=D.flows[per];
    h+=`<h2>${ALL[S.plant].city}</h2><div class="sub">${ALL[S.plant].name} | ${de(ALL[S.plant].ma)} Mitarbeiter</div>`;
    h+=`<div class="kpis">${kpi("Auslastung",pct(p.u),dpp(p.u,q&&q.u))}${kpi("OEE",pct(p.oee),dpp(p.oee,q&&q.oee))}${kpi("Liefertreue",pct(p.otd,1),dpp(p.otd,q&&q.otd))}${kpi("Reichweite Bestand",de(p.reach)+" Tage")}</div>`;
    h+=`<h3>Bestand ${teur(tot)}</h3><div class="stock"><i style="width:${s[0]/tot*100}%;background:${C.navy}"></i><i style="width:${s[1]/tot*100}%;background:${C.mid}"></i><i style="width:${s[2]/tot*100}%;background:${C.light}"></i></div>
       <div class="legend-s"><span><b style="background:${C.navy}"></b>Roh ${teur(s[0])}</span><span><b style="background:${C.mid}"></b>Halb ${teur(s[1])}</span><span><b style="background:${C.light}"></b>Fertig ${teur(s[2])}</span></div>`;
    h+=`<h3>Auslastung je Technologie</h3>`; D.tech[per][S.plant].slice().sort((a,b)=>b[1]-a[1]).forEach(t=>h+=urow(t[0],t[1]));
    const inn=fl.filter(f=>f[1]===S.plant).sort((a,b)=>b[4]-a[4]).slice(0,5), out=fl.filter(f=>f[0]===S.plant).sort((a,b)=>b[4]-a[4]).slice(0,5);
    const fr=(f,o)=>`<div class="row"><span class="sdot" style="background:${FT[f[2]]}"></span><span class="n">${ALL[o].city||ALL[o].name}</span><span style="color:${C.grey};font-size:12px">${f[3]}</span><span class="v" style="width:72px">${teur(f[4])}</span></div>`;
    h+=`<h3>Wareneingang je Quartal</h3>`+inn.map(f=>fr(f,f[0])).join("");
    h+=`<h3>Warenausgang je Quartal</h3>`+out.map(f=>fr(f,f[1])).join("");
    h+=`<button class="btn" id="golayout">Werkslayout öffnen</button>`;
  } else {
    const ms=D.machines[S.plant], st=D.mstate[per];
    if(S.machine){
      const m=ms.find(x=>x[0]===S.machine), v=st[m[0]];
      h+=`<h2>${m[1]}</h2><div class="sub">${m[2]} | ${ALL[S.plant].city}</div>`;
      h+=`<div class="kpis">${kpi("Auslastung",pct(v[0]),de(v[5])+" h von "+de(m[8])+" h")}${kpi("OEE",pct(v[1]))}${kpi("Verfügbarkeit",pct(v[2],1))}${kpi("Leistung | Qualität",pct(v[3])+" | "+pct(v[4]))}</div>`;
      h+=`<h3>Verlauf Auslastung und OEE</h3><svg id="spark" width="318" height="150"></svg>`;
      h+=`<h3>Produktmix am Stichtag</h3>`; const tot=d3.sum(v[6],x=>x[1]);
      v[6].sort((a,b)=>b[1]-a[1]).forEach(x=>h+=urow(x[0]+` <span style="color:${C.grey}">${de(x[1])} h</span>`,x[1]/tot*1.2,null,C.mid).replace(/>\d+ %</,">"+pct(x[1]/tot)+"<"));
      h+=`<button class="btn ghost" id="mback">Zurück zur Werksübersicht</button>`;
    } else {
      const arr=ms.map(m=>[m,st[m[0]]]).sort((a,b)=>b[1][0]-a[1][0]);
      const eng=arr.filter(a=>a[1][0]>=.95).length;
      h+=`<h2>Layout ${ALL[S.plant].city}</h2><div class="sub">${ms.length} Anlagen | ${eng} über 95 % Auslastung</div>`;
      h+=`<div style="display:flex;gap:8px;margin-bottom:6px"><div class="seg"><div data-c="u" class="${S.color==="u"?"on":""}">Auslastung</div><div data-c="o" class="${S.color==="o"?"on":""}">OEE</div></div>
          <div class="chip ${S.mflow?"on":""}" id="mfl"><span class="dot" style="background:${S.mflow?C.mid:C.xgrey}"></span>Materialfluss</div></div>`;
      h+=`<h3>Top Engpässe</h3>`; arr.slice(0,8).forEach(a=>h+=urow(a[0][1],a[1][0],"m:"+a[0][0]));
      h+=`<h3>OEE niedrigste Anlagen</h3>`; arr.slice().sort((a,b)=>a[1][1]-b[1][1]).slice(0,5).forEach(a=>h+=urow(a[0][1],a[1][1],"m:"+a[0][0],statO(a[1][1])));
      h+=`<button class="btn ghost" id="lback">Zurück zu Warenströmen</button>`;
    }
  }
  el.innerHTML=h;
  el.querySelectorAll("[data-go]").forEach(r=>r.onclick=()=>{const g=r.dataset.go; if(g.startsWith("m:")){S.machine=g.slice(2);drawLayout(false);renderPanel();} else toPlant(g);});
  const gl=el.querySelector("#golayout"); if(gl) gl.onclick=toLayout;
  const lb=el.querySelector("#lback"); if(lb) lb.onclick=()=>toPlant(S.plant);
  const mb=el.querySelector("#mback"); if(mb) mb.onclick=()=>{S.machine=null;drawLayout(false);renderPanel();};
  const mf=el.querySelector("#mfl"); if(mf) mf.onclick=()=>{S.mflow=!S.mflow;drawLayout(false);renderPanel();};
  el.querySelectorAll(".seg div[data-c]").forEach(b=>b.onclick=()=>{S.color=b.dataset.c;drawLayout(false);renderPanel();});
  if(S.level===2&&S.machine) spark();
}
function spark(){
  const sv=d3.select("#spark"), w=318, h=150, m={l:34,r:8,t:10,b:22};
  const data=D.periods.map(p=>({p,u:D.mstate[p][S.machine][0],o:D.mstate[p][S.machine][1]}));
  const x=d3.scalePoint().domain(D.periods).range([m.l,w-m.r]);
  const y=d3.scaleLinear().domain([.4,Math.max(1.15,d3.max(data,d=>d.u))]).range([h-m.b,m.t]);
  sv.append("g").attr("transform",`translate(0,${h-m.b})`).call(d3.axisBottom(x).tickValues(D.periods.filter((_,i)=>i%2===1)).tickFormat(qlab).tickSize(0)).call(g=>g.select(".domain").remove()).selectAll("text").attr("fill",C.grey).style("font-size","10px");
  sv.append("g").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickFormat(d3.format(".0%")).tickSize(-(w-m.l-m.r))).call(g=>g.select(".domain").remove()).call(g=>g.selectAll("line").attr("stroke",C.xgrey)).selectAll("text").attr("fill",C.grey).style("font-size","10px");
  sv.append("line").attr("x1",m.l).attr("x2",w-m.r).attr("y1",y(1)).attr("y2",y(1)).attr("stroke",C.red).attr("stroke-dasharray","4 3");
  sv.append("path").datum(data).attr("fill","none").attr("stroke",C.navy).attr("stroke-width",2.4).attr("d",d3.line().x(d=>x(d.p)).y(d=>y(d.u)));
  sv.append("path").datum(data).attr("fill","none").attr("stroke",C.mid).attr("stroke-width",2).attr("stroke-dasharray","5 3").attr("d",d3.line().x(d=>x(d.p)).y(d=>y(d.o)));
  sv.append("circle").attr("cx",x(S.period)).attr("cy",y(D.mstate[S.period][S.machine][0])).attr("r",4).attr("fill",C.navy);
  sv.append("text").attr("x",w-m.r).attr("y",m.t+2).attr("text-anchor","end").style("font-size","10.5px").attr("fill",C.navy).text("Auslastung");
  sv.append("text").attr("x",w-m.r).attr("y",m.t+17).attr("text-anchor","end").style("font-size","10.5px").attr("fill",C.mid).text("OEE");
}

// ------------------------------------------------------------ Kopfzeile, Filter, Zeitachse
function renderCrumbs(){
  const c=[["Netzwerk",toNetwork]]; if(S.plant) c.push([ALL[S.plant].city,()=>toPlant(S.plant)]); if(S.level===2) c.push(["Layout",null]);
  const el=document.getElementById("crumbs"); el.innerHTML="";
  c.forEach((x,i)=>{ if(i){const s=document.createElement("i");s.textContent="/";el.appendChild(s);}
    const s=document.createElement("span"); s.textContent=x[0]; if(i===c.length-1) s.className="cur"; else s.onclick=x[1]; el.appendChild(s);});
  document.getElementById("filters").style.visibility = S.level===2?"hidden":"visible";
  const bk=document.getElementById("back");
  bk.style.display = S.level? "flex":"none";
  bk.innerHTML = `<svg width="14" height="14" viewBox="0 0 14 14"><path d="M9 2L4 7l5 5" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`+
    (S.level===2 ? "Zurück zu "+ALL[S.plant].city : S.level===1 ? "Zurück zum Netzwerk" : "");
}
function renderFilters(){
  const el=document.getElementById("filters"); el.innerHTML="";
  const grp=[["Vertrieb",C.pale,C.mid],["Lieferanten",C.lgrey,C.grey],null,["Zukauf",C.grey],["Intercompany",C.navy],["Distribution",C.mid],null,["Bestände",C.navy],["Auslastung",C.amber]];
  grp.forEach(g=>{ if(!g){const s=document.createElement("div");s.className="sep";el.appendChild(s);return;}
    const c=document.createElement("div"); c.className="chip"+(S.show[g[0]]?" on":"");
    c.innerHTML=`<span class="dot" style="background:${S.show[g[0]]?g[1]:C.xgrey};${g[2]?"border:1.5px solid "+g[2]:""}"></span>${g[0]}`;
    c.onclick=()=>{S.show[g[0]]=!S.show[g[0]];renderFilters();update();}; el.appendChild(c);});
  const s=document.createElement("div");s.className="sep";el.appendChild(s);
  const seg=document.createElement("div");seg.className="seg";
  [["Werke",home],["Welt",world],["Europa",europe]].forEach(v=>{const d=document.createElement("div");d.textContent=v[0];d.onclick=()=>{if(S.level)toNetwork();setTimeout(v[1],S.level?0:0);};seg.appendChild(d);});
  el.appendChild(seg);
}
function renderTicks(){
  const el=document.getElementById("ticks"); el.innerHTML="";
  D.periods.forEach(p=>{const t=document.createElement("div");t.className="tick"+(p===S.period?" on":"");
    const [y,m]=p.split("-"); t.textContent="Q"+Math.ceil(+m/3)+" "+y; t.onclick=()=>{S.period=p;renderTicks();update();}; el.appendChild(t);});
}
let timer=null;
document.getElementById("play").onclick=function(){
  if(timer){clearInterval(timer);timer=null;this.classList.remove("on");this.innerHTML="&#9654;";return;}
  this.classList.add("on");this.innerHTML="&#10073;&#10073;";
  const step=()=>{const i=D.periods.indexOf(S.period);S.period=D.periods[(i+1)%D.periods.length];renderTicks();update();};
  if(S.period===D.periods[D.periods.length-1]) {S.period=D.periods[0];renderTicks();update();}
  timer=setInterval(step,1700);
};
document.getElementById("legend").innerHTML=[[C.light,"Reserve < 80 %"],[C.mid,"80 bis 95 %"],[C.amber,"95 bis 100 %"],[C.red,"Engpass > 100 %"]].map(l=>`<span><b style="background:${l[0]}"></b>${l[1]}</span>`).join("");
document.getElementById("zin").onclick=()=>S.level===2?lsvg.transition().duration(400).call(lzoom.scaleBy,1.5):svg.transition().duration(400).call(zoom.scaleBy,1.6);
document.getElementById("zout").onclick=()=>{
  if(S.level===2){ if(LK<=.75) toPlant(S.plant); else lsvg.transition().duration(400).call(lzoom.scaleBy,1/1.5); }
  else if(S.level===1){ if(K<=S.fitK*.5) toNetwork(); else svg.transition().duration(400).call(zoom.scaleBy,1/1.6); }
  else svg.transition().duration(400).call(zoom.scaleBy,1/1.6);
};
document.getElementById("zhome").onclick=()=>S.level===2?lsvg.transition().duration(500).call(lzoom.transform,d3.zoomIdentity):S.level===1?toPlant(S.plant):home();
document.getElementById("back").onclick=()=>{ if(S.level===2) toPlant(S.plant); else if(S.level===1) toNetwork(); };
svg.on("click",()=>{ if(S.level===1) toNetwork(); });
document.addEventListener("keydown",e=>{if(e.key==="Escape"){ if(S.level===2) toPlant(S.plant); else if(S.level===1) toNetwork(); }});

const ptog=document.getElementById("ptog");
function setPanel(open){ S.panelOpen=open; PANEL_W = open?PANEL_FULL:0;
  document.getElementById("panel").classList.toggle("closed",!open); ptog.classList.toggle("closed",!open);
  ptog.innerHTML=`<svg width="10" height="14" viewBox="0 0 10 14"><path d="${open?"M3 2l5 5-5 5":"M7 2L2 7l5 5"}" fill="none" stroke="#000055" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  if(S.level===2) drawLayout(true);
  else if(S.level===1) toPlant(S.plant);
}
ptog.onclick=()=>setPanel(!S.panelOpen);
setPanel(true);
renderFilters(); renderTicks(); update(false); home(0);
</script></body></html>"""
