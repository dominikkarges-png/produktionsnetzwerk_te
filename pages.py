"""
TENTE | OPEX Cockpit: Analyseseiten im Design des Netzwerk-Cockpits.
Seiten: kapa, bestand, matrix, sim, daten. Interaktion komplett im Browser.
"""
import json

import pandas as pd

from cockpit import _asset


def build_pages_payload(D: dict) -> dict:
    sto, pf, anl = D["Standorte"], D["Produktfamilien"], D["Anlagen"]
    bel, bst = D["Belastung"].copy(), D["Bestaende"].copy()
    km = D["Komplexitaetsmatrix"]
    for df in (bel, bst):
        df["periode"] = df["periode"].astype(str)
    per = sorted(bel.periode.unique())
    b = bel.merge(anl[["anlage_id", "technologie", "bezeichnung", "kapa_h_quartal"]], on="anlage_id")

    tech_pf, mach, stock, kapa = {}, {}, {}, {}
    for (s, t), g in anl.groupby(["standort_id", "technologie"]):
        kapa.setdefault(s, {})[t] = int(g.kapa_h_quartal.sum())
    for p in per:
        x = b[b.periode == p]
        tech_pf[p] = [[s, t, f, round(h)] for (s, t, f), h in x.groupby(["standort_id", "technologie", "pf_id"]).bedarf_h.sum().items()]
        m = x.groupby(["anlage_id", "standort_id", "bezeichnung", "technologie", "kapa_h_quartal"], as_index=False).bedarf_h.sum()
        mach[p] = [[r.anlage_id, r.standort_id, r.bezeichnung, r.technologie, int(r.bedarf_h), int(r.kapa_h_quartal)] for r in m.itertuples()]
        y = bst[bst.periode == p]
        stock[p] = {r.standort_id: [int(r.rohware_teur), int(r.halbware_teur), int(r.fertigware_teur), int(r.herstellkosten_quartal_teur)]
                    for r in y.itertuples()}
    matrix = {r["standort_id"]: {c: str(r[c]).strip() for c in km.columns if c != "standort_id"} for _, r in km.iterrows()}
    sheets = []
    rd = D["Readme"].set_index("blatt")
    for name, df in D.items():
        if name == "Readme":
            continue
        info = rd.loc[name] if name in rd.index else None
        sheets.append(dict(
            name=name, rows=int(len(df)), cols=[str(c) for c in df.columns],
            sample=json.loads(df.head(5).to_json(orient="values", force_ascii=False)),
            inhalt=str(info.inhalt) if info is not None else "", freq=str(info.aktualisierung) if info is not None else "",
            quelle=str(info.quellsystem_vorschlag) if info is not None else ""))
    return dict(
        periods=per,
        sites=[[r.standort_id, r.stadt, r.typ, r.name] for r in sto.itertuples()],
        pf=[[r.pf_id, r.produktfamilie] for r in pf.itertuples()],
        techpf=tech_pf, mach=mach, stock=stock, kapa=kapa, matrix=matrix, sheets=sheets,
    )


def build_page(D: dict, page: str, height: int = 820, kpi=None) -> str:
    data = build_pages_payload(D)
    data["page"] = page
    if page == "kpi":
        data["kpi"] = [] if kpi is None else [[r.standort_id, r.kategorie, r.kpi, r.einheit, r.ziel_text,
                       None if pd.isna(r.ziel_op) else r.ziel_op, None if pd.isna(r.ziel_wert) else float(r.ziel_wert), str(r.monat), float(r.wert)]
                      for r in kpi.itertuples()]
        if data["kpi"]:
            data["periods"] = sorted({r[7] for r in data["kpi"]})
            from kpi_zusammenfuehren import standort_info
            data["korte"] = {u: standort_info(u) for u in {r[0] for r in data["kpi"]}}
    world = _asset("countries-50m.json") if page == "kpi" else "null"
    topo = _asset("topojson-client.min.js") if page == "kpi" else ""
    return (TEMPLATE.replace("/*__D3__*/", _asset("d3.min.js")).replace("/*__TOPO__*/", topo)
            .replace("__WORLD__", world)
            .replace("__DATA__", json.dumps(data, ensure_ascii=False))
            .replace("__HEIGHT__", str(height)))


TEMPLATE = r"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<style>
:root{--navy:#000055;--mid:#6688BB;--light:#BBCCEE;--pale:#E4E4F6;--grey:#999999;--lgrey:#D2D2D2;--xgrey:#EBEBEB;
--amber:#E8A33D;--red:#C8102E;--bg:#F7F8FB;--line:#DADDE8}
*{box-sizing:border-box}
html,body{margin:0;height:__HEIGHT__px;font-family:Calibri,"Segoe UI",system-ui,sans-serif;color:var(--navy);background:#fff;overflow:hidden}
#app{position:relative;width:100%;height:__HEIGHT__px;background:var(--bg);border:1px solid var(--line);border-radius:10px;overflow:hidden;display:flex;flex-direction:column}
#top{height:56px;flex:none;display:flex;align-items:center;gap:16px;padding:0 20px;background:#fff;border-bottom:1px solid var(--line)}
#title{font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#title b{font-weight:700}
#filters{display:flex;gap:6px;margin-left:auto;align-items:center;flex-wrap:nowrap}
.chip{font-size:12.5px;padding:5px 11px;border:1px solid var(--line);border-radius:999px;background:#fff;cursor:pointer;user-select:none;color:var(--grey);
 transition:all .2s;display:inline-flex;align-items:center;gap:6px;white-space:nowrap}
.chip .dot{width:9px;height:9px;border-radius:50%;background:var(--lgrey)}
.chip.on{color:var(--navy);border-color:var(--navy)}
.chip.solid.on{background:var(--navy);color:#fff}
.chip.dis{opacity:.35;pointer-events:none}
#body{flex:1;min-height:0;padding:16px 20px;display:grid;gap:14px;overflow:hidden}
.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:14px 16px;min-height:0;min-width:0;display:flex;flex-direction:column;overflow:hidden}
.card h3{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--grey);margin:0 0 10px;font-weight:600;display:flex;align-items:center;gap:8px}
.card h3 .r{margin-left:auto;text-transform:none;letter-spacing:0;font-weight:400}
.kpis{display:grid;gap:12px}
.kpi{background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px 16px;border-top:3px solid var(--navy)}
.kpi .l{font-size:11.5px;color:var(--grey);text-transform:uppercase;letter-spacing:.04em}
.kpi .v{font-size:27px;font-weight:700;line-height:1.15;margin-top:2px;font-variant-numeric:tabular-nums}
.kpi .d{font-size:12px;color:var(--mid);margin-top:2px}
.kpi.alert{border-top-color:var(--red)}.kpi.warn{border-top-color:var(--amber)}
.row{display:flex;align-items:center;gap:8px;font-size:13px;padding:6px 4px;border-bottom:1px solid var(--xgrey);border-radius:4px}
.row.click{cursor:pointer}.row.click:hover,.row.sel{background:var(--bg)}
.row .n{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.row .s{color:var(--grey);font-size:12px;white-space:nowrap}
.row .bar{width:90px;height:7px;background:var(--xgrey);border-radius:4px;overflow:hidden;flex:none}
.row .bar i{display:block;height:100%;border-radius:4px;transition:width .5s}
.row .v{width:56px;text-align:right;font-variant-numeric:tabular-nums;flex:none}
.sdot{width:9px;height:9px;border-radius:50%;flex:none}
.scroll{overflow-y:auto;min-height:0;flex:1}
.legend{display:flex;gap:14px;font-size:11.5px;color:var(--grey);flex-wrap:wrap}
.legend b{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
#time{height:64px;flex:none;display:flex;align-items:center;gap:14px;padding:0 20px;background:#fff;border-top:1px solid var(--line)}
#play{width:34px;height:34px;border-radius:50%;border:1px solid var(--navy);background:#fff;color:var(--navy);cursor:pointer;font-size:13px;flex:none}
#play.on{background:var(--navy);color:#fff}
#ticks{flex:1;display:flex;position:relative;height:40px;align-items:center}
#ticks:before{content:"";position:absolute;left:0;right:0;top:50%;height:2px;background:var(--xgrey)}
.tick{flex:1;text-align:center;position:relative;cursor:pointer;font-size:12px;color:var(--grey);padding-top:26px}
.tick:before{content:"";position:absolute;left:50%;top:13px;width:10px;height:10px;margin-left:-5px;border-radius:50%;background:#fff;border:2px solid var(--lgrey);transition:all .2s}
.tick.on{color:var(--navy);font-weight:700}.tick.on:before{background:var(--navy);border-color:var(--navy);transform:scale(1.25)}
#tip{position:absolute;pointer-events:none;background:#fff;border:1px solid var(--line);border-radius:8px;padding:8px 11px;font-size:12.5px;line-height:1.45;opacity:0;transition:opacity .15s;z-index:50;max-width:280px}
svg text{font-family:inherit}
.ax text{fill:var(--grey);font-size:11px}.ax line{stroke:var(--xgrey)}.ax .domain{display:none}
.cell{cursor:pointer;transition:stroke .15s}
.verdict{border-radius:10px;padding:14px 16px;font-size:14.5px;line-height:1.45;display:flex;gap:12px;align-items:flex-start}
.verdict.ok{background:#EEF2FA;border:1px solid var(--light)}
.verdict.bad{background:#FCEEF0;border:1px solid #F1B9C2}
.verdict .ic{width:26px;height:26px;border-radius:50%;flex:none;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700}
.cands{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.cand{border:1px solid var(--line);border-top:4px solid var(--mid);border-radius:10px;padding:10px 12px;cursor:pointer;transition:all .2s;background:#fff}
.cand:hover{background:var(--bg)}.cand.sel{border-color:var(--navy);box-shadow:inset 0 0 0 1px var(--navy)}
.cand .cc{font-size:14.5px;font-weight:700}.cand .cs{font-size:13px;font-weight:700;margin-top:2px;text-transform:uppercase;letter-spacing:.03em}
.cand .ct{font-size:12.5px;margin-top:2px}.cand .cq{font-size:11.5px;color:var(--grey);margin-top:4px}
.kt{border-collapse:separate;border-spacing:3px;width:100%;font-size:12px;table-layout:fixed}
.kt th{font-size:11px;color:var(--grey);font-weight:600;text-align:center;padding:2px 2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;position:sticky;top:0;background:#fff;z-index:1}
.kt th.kh,.kt td.kh{text-align:left}.kt td.kh b{display:block;font-size:12.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.kt td.kh span{font-size:11px;color:var(--grey)}
.kt th.kz,.kt td.kz{text-align:center;color:var(--grey);white-space:nowrap}
.kt tr.kc td{font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:var(--grey);font-weight:600;padding:10px 0 2px}
.kcell{border-radius:6px;padding:7px 2px;text-align:center;font-weight:700;cursor:pointer;font-variant-numeric:tabular-nums;transition:transform .15s;white-space:nowrap}
.kcell:hover{transform:scale(1.05)}.kcell.sel{box-shadow:0 0 0 2.5px var(--navy)}
.kcell i{font-style:normal;font-size:8px;margin-left:3px;opacity:.75}
.kcell.na{background:#fff;border:1px dashed var(--lgrey);color:var(--grey);font-weight:400;font-size:11px;cursor:default}
.ctl{display:flex;flex-direction:column;gap:6px;margin-bottom:14px}
.ctl label{font-size:11.5px;color:var(--grey);text-transform:uppercase;letter-spacing:.04em}
.ctl .opts{display:flex;flex-wrap:wrap;gap:6px}
input[type=range]{width:100%;accent-color:#000055}
.rv{font-size:22px;font-weight:700}
.tbl{width:100%;border-collapse:collapse;font-size:12px}
.tbl th{text-align:left;color:var(--grey);font-weight:600;border-bottom:1px solid var(--line);padding:6px 8px;white-space:nowrap}
.tbl td{padding:6px 8px;border-bottom:1px solid var(--xgrey);white-space:nowrap;max-width:160px;overflow:hidden;text-overflow:ellipsis}
.ent{cursor:pointer}
.ent rect.box{fill:#fff;stroke:var(--line);stroke-width:1.2;transition:all .2s}
.ent:hover rect.box,.ent.sel rect.box{stroke:var(--navy);stroke-width:2}
.tag{display:inline-block;font-size:11px;padding:2px 8px;border-radius:999px;background:var(--pale);color:var(--navy);margin-right:4px}
.tag.red{background:#FCE3E7;color:var(--red)}.tag.amb{background:#FDF0DC;color:#9A6512}
</style></head>
<body><div id="app">
 <div id="top"><div id="title"></div><div id="filters"></div></div>
 <div id="body"></div>
 <div id="time"><button id="play" title="Zeitverlauf abspielen">&#9654;</button><div id="ticks"></div><div class="legend" id="tlegend"></div></div>
 <div id="tip"></div>
</div>
<script>/*__D3__*/</script>
<script>/*__TOPO__*/</script>
<script>
const WORLD = __WORLD__;
const D = __DATA__;
const C = {navy:"#000055",mid:"#6688BB",light:"#BBCCEE",pale:"#E4E4F6",grey:"#999999",lgrey:"#D2D2D2",xgrey:"#EBEBEB",amber:"#E8A33D",red:"#C8102E"};
const de=(x,d=0)=>x.toLocaleString("de-DE",{minimumFractionDigits:d,maximumFractionDigits:d});
const pct=(x,d=0)=>de(x*100,d)+" %";
const teur=x=>Math.abs(x)>=1000?de(x/1000,1)+" Mio. €":de(x)+" T€";
const stat=u=>u>=1?C.red:u>=.95?C.amber:u>=.8?C.mid:C.light;
const ucol=d3.scaleLinear().domain([.5,.8,.9,.97,1.05]).range([C.pale,C.light,C.mid,C.amber,C.red]).clamp(true);
const SITE={}; D.sites.forEach(s=>SITE[s[0]]={id:s[0],city:s[1],type:s[2],name:s[3]});
const PLANTS=D.sites.filter(s=>s[2]==="Werk").map(s=>s[0]);
const PFN={}; D.pf.forEach(p=>PFN[p[0]]=p[1]);
const S={period:D.periods[D.periods.length-1], plants:new Set(PLANTS), sel:null, view:"alle"};
const $=id=>document.getElementById(id);
const tip=d3.select("#tip");
function showTip(e,h){const r=$("app").getBoundingClientRect();tip.html(h).style("opacity",1);let x=e.clientX-r.left+14;const tw=tip.node().offsetWidth;
 if(x+tw>r.width-10)x=e.clientX-r.left-tw-14;tip.style("left",x+"px").style("top",(e.clientY-r.top+14)+"px");}
const hideTip=()=>tip.style("opacity",0);
function qlab(p){const [y,m]=p.split("-");return D.page==="kpi"?new Date(+y,+m-1,1).toLocaleDateString("de-DE",{month:"short",year:"2-digit"}):"Q"+Math.ceil(+m/3)+" "+y;}
function prevP(){const i=D.periods.indexOf(S.period);return i>0?D.periods[i-1]:null;}
function title(t,k){$("title").innerHTML=`<b>${t}</b> | ${k}`;}
function kpi(l,v,d="",cls=""){return `<div class="kpi ${cls}"><div class="l">${l}</div><div class="v">${v}</div><div class="d">${d}</div></div>`;}
function chips(list,isOn,onClick){const el=$("filters");el.innerHTML="";list.forEach(c=>{if(c==="|"){const s=document.createElement("div");s.style.cssText="width:1px;height:22px;background:#DADDE8;margin:0 4px";el.appendChild(s);return;}
 const d=document.createElement("div");d.className="chip"+(isOn(c)?" on":"");d.innerHTML=`<span class="dot" style="background:${isOn(c)?(c.col||C.navy):C.xgrey}"></span>${c.label}`;d.onclick=()=>onClick(c);el.appendChild(d);});}
function ticks(show=true){$("time").style.display=show?"flex":"none";const el=$("ticks");el.innerHTML="";
 D.periods.forEach(p=>{const t=document.createElement("div");t.className="tick"+(p===S.period?" on":"");t.textContent=qlab(p);t.onclick=()=>{S.period=p;ticks();render();};el.appendChild(t);});}
let timer=null;
$("play").onclick=function(){if(timer){clearInterval(timer);timer=null;this.classList.remove("on");this.innerHTML="&#9654;";return;}
 this.classList.add("on");this.innerHTML="&#10073;&#10073;";timer=setInterval(()=>{const i=D.periods.indexOf(S.period);S.period=D.periods[(i+1)%D.periods.length];ticks();render();},1700);};
const statusLegend=`<span><b style="background:${C.light}"></b>Reserve &lt; 80 %</span><span><b style="background:${C.mid}"></b>80 bis 95 %</span><span><b style="background:${C.amber}"></b>95 bis 100 %</span><span><b style="background:${C.red}"></b>Engpass &gt; 100 %</span>`;
function plantChips(){chips(PLANTS.map(p=>({id:p,label:SITE[p].city})),c=>S.plants.has(c.id),c=>{if(S.plants.has(c.id)&&S.plants.size>1)S.plants.delete(c.id);else S.plants.add(c.id);plantChips();render();});}
function size(el){const r=el.getBoundingClientRect();return [r.width,r.height];}

// =====================================================================  KAPAZITÄT
function pageKapa(){
  const per=S.period, M=D.mach[per].filter(m=>S.plants.has(m[1])), pv=prevP();
  const totB=d3.sum(M,m=>m[4]), totK=d3.sum(M,m=>m[5]), u=totB/totK;
  const eng=M.filter(m=>m[4]/m[5]>=.95), gap=d3.sum(M,m=>Math.max(0,m[4]-m[5])), free=d3.sum(M,m=>Math.max(0,.85*m[5]-m[4]));
  let uPrev=null; if(pv){const Mp=D.mach[pv].filter(m=>S.plants.has(m[1]));uPrev=d3.sum(Mp,m=>m[4])/d3.sum(Mp,m=>m[5]);}
  const worstT=d3.rollups(M,v=>d3.sum(v,m=>m[4])/d3.sum(v,m=>m[5]),m=>m[3]).sort((a,b)=>b[1]-a[1])[0];
  title("Kapazität und Engpässe",`${eng.length} Anlagen über 95 %, größter Druck in der Technologie ${worstT[0]} mit ${pct(worstT[1])}`);
  const B=$("body"); B.style.gridTemplateColumns="1.55fr 1fr"; B.style.gridTemplateRows="auto 1fr 1fr";
  B.innerHTML=`<div class="kpis" style="grid-column:1/3;grid-template-columns:repeat(4,1fr)">
    ${kpi("Auslastung",pct(u),uPrev?((u-uPrev)*100>=0?"+":"")+de((u-uPrev)*100,1)+" Pp ggü. Vorquartal":"")}
    ${kpi("Engpassanlagen",eng.length,"von "+M.length+" Anlagen über 95 %",eng.length?"alert":"")}
    ${kpi("Fehlende Stunden",de(gap)+" h","Bedarf über Kapazität je Quartal",gap?"warn":"")}
    ${kpi("Freie Kapazität",de(free)+" h","bis 85 % Zielauslastung je Quartal")}</div>
   <div class="card" style="grid-row:2/4"><h3>Auslastung je Technologie und Werk<span class="r">Zelle anklicken filtert das Ranking</span></h3><div id="heat" style="flex:1;min-height:0"></div><div class="legend" style="margin-top:8px">${statusLegend}</div></div>
   <div class="card"><h3>Engpassranking<span class="r" id="rkf"></span></h3><div class="scroll" id="rank"></div></div>
   <div class="card"><h3 id="sph">Verlauf</h3><div id="spark" style="flex:1;min-height:0"></div></div>`;
  $("tlegend").innerHTML="";
  // Heatmap
  const techs=[...new Set(M.map(m=>m[3]))].sort(), plants=PLANTS.filter(p=>S.plants.has(p));
  const agg=d3.rollup(M,v=>[d3.sum(v,m=>m[4]),d3.sum(v,m=>m[5]),v.length],m=>m[1],m=>m[3]);
  const el=$("heat"),[w,h]=size(el),ml=170,mt=30;
  const x=d3.scaleBand().domain(plants).range([ml,w-6]).padding(.08), y=d3.scaleBand().domain(techs).range([mt,h-4]).padding(.1);
  const svg=d3.select(el).append("svg").attr("width",w).attr("height",h);
  svg.append("g").selectAll("text").data(plants).join("text").attr("x",p=>x(p)+x.bandwidth()/2).attr("y",18).attr("text-anchor","middle").style("font-size","12.5px").style("font-weight",700).attr("fill",C.navy).text(p=>SITE[p].city);
  svg.append("g").selectAll("text").data(techs).join("text").attr("x",ml-12).attr("y",t=>y(t)+y.bandwidth()/2+4).attr("text-anchor","end").style("font-size","12.5px").attr("fill",C.navy).text(t=>t);
  const cells=[];plants.forEach(p=>techs.forEach(t=>{const a=agg.get(p)?.get(t);cells.push({p,t,a});}));
  const g=svg.append("g").selectAll("g").data(cells).join("g").attr("class","cell");
  g.append("rect").attr("x",d=>x(d.p)).attr("y",d=>y(d.t)).attr("width",x.bandwidth()).attr("height",y.bandwidth()).attr("rx",6)
    .attr("fill",d=>d.a?stat(d.a[0]/d.a[1]):"#fff").attr("stroke",d=>S.sel&&S.sel.p===d.p&&S.sel.t===d.t?C.navy:d.a?"none":C.xgrey).attr("stroke-width",2.5).attr("stroke-dasharray",d=>d.a?null:"4 3");
  g.append("text").attr("x",d=>x(d.p)+x.bandwidth()/2).attr("y",d=>y(d.t)+y.bandwidth()/2+1).attr("text-anchor","middle").style("font-size","15px").style("font-weight",700)
    .attr("fill",d=>d.a&&[C.mid,C.red].includes(stat(d.a[0]/d.a[1]))?"#fff":C.navy).text(d=>d.a?pct(d.a[0]/d.a[1]):"");
  g.append("text").attr("x",d=>x(d.p)+x.bandwidth()/2).attr("y",d=>y(d.t)+y.bandwidth()/2+16).attr("text-anchor","middle").style("font-size","10.5px")
    .attr("fill",d=>d.a&&[C.mid,C.red].includes(stat(d.a[0]/d.a[1]))?"#fff":C.navy).style("opacity",.75).text(d=>d.a?d.a[2]+" Anlagen":"");
  g.filter(d=>d.a).on("mousemove",(e,d)=>showTip(e,`<b>${SITE[d.p].city} | ${d.t}</b><br>Auslastung ${pct(d.a[0]/d.a[1])}<br>Bedarf ${de(d.a[0])} h | Kapazität ${de(d.a[1])} h`)).on("mouseleave",hideTip)
   .on("click",(e,d)=>{S.sel=(S.sel&&S.sel.p===d.p&&S.sel.t===d.t)?null:{p:d.p,t:d.t};S.mach=null;render();});
  // Ranking
  let R=M.slice(); if(S.sel) R=R.filter(m=>m[1]===S.sel.p&&m[3]===S.sel.t);
  R.sort((a,b)=>b[4]/b[5]-a[4]/a[5]);
  $("rkf").innerHTML=S.sel?`<span class="tag">${SITE[S.sel.p].city} | ${S.sel.t}</span>`:"alle Anlagen";
  if(!S.mach||!R.find(m=>m[0]===S.mach)) S.mach=R[0]&&R[0][0];
  $("rank").innerHTML=R.slice(0,40).map(m=>{const uu=m[4]/m[5];return `<div class="row click ${S.mach===m[0]?"sel":""}" data-m="${m[0]}"><span class="sdot" style="background:${stat(uu)}"></span><span class="n">${m[2]}</span><span class="s">${SITE[m[1]].city}</span><span class="bar"><i style="width:${Math.min(uu/1.15,1)*100}%;background:${stat(uu)}"></i></span><span class="v">${pct(uu)}</span></div>`;}).join("");
  $("rank").querySelectorAll(".row").forEach(r=>r.onclick=()=>{S.mach=r.dataset.m;render();});
  // Verlauf
  if(S.mach){ const ser=D.periods.map(p=>{const m=D.mach[p].find(q=>q[0]===S.mach);return {p,u:m[4]/m[5]};});
    const m0=M.find(q=>q[0]===S.mach); $("sph").innerHTML=`Verlauf ${m0[2]} | ${SITE[m0[1]].city}`;
    const e2=$("spark"),[w2,h2]=size(e2),mm={l:40,r:26,t:12,b:24};
    const sv=d3.select(e2).append("svg").attr("width",w2).attr("height",h2);
    const xs=d3.scalePoint().domain(D.periods).range([mm.l,w2-mm.r]), ys=d3.scaleLinear().domain([Math.min(.5,d3.min(ser,d=>d.u)-.05),Math.max(1.12,d3.max(ser,d=>d.u)+.03)]).range([h2-mm.b,mm.t]);
    sv.append("g").attr("class","ax").attr("transform",`translate(0,${h2-mm.b})`).call(d3.axisBottom(xs).tickFormat(p=>qlab(p).replace(" 20"," ")).tickSize(0).tickPadding(8));
    sv.append("g").attr("class","ax").attr("transform",`translate(${mm.l},0)`).call(d3.axisLeft(ys).ticks(4).tickFormat(d3.format(".0%")).tickSize(-(w2-mm.l-mm.r)));
    sv.append("rect").attr("x",mm.l).attr("width",w2-mm.l-mm.r).attr("y",ys(Math.max(1.12,d3.max(ser,d=>d.u)+.03))).attr("height",ys(1)-ys(Math.max(1.12,d3.max(ser,d=>d.u)+.03))).attr("fill","#FCEEF0");
    sv.append("line").attr("x1",mm.l).attr("x2",w2-mm.r).attr("y1",ys(1)).attr("y2",ys(1)).attr("stroke",C.red).attr("stroke-dasharray","4 3");
    sv.append("path").datum(ser).attr("fill",C.pale).attr("fill-opacity",.6).attr("d",d3.area().x(d=>xs(d.p)).y0(h2-mm.b).y1(d=>ys(d.u)).curve(d3.curveMonotoneX));
    sv.append("path").datum(ser).attr("fill","none").attr("stroke",C.navy).attr("stroke-width",2.5).attr("d",d3.line().x(d=>xs(d.p)).y(d=>ys(d.u)).curve(d3.curveMonotoneX));
    sv.selectAll("circle").data(ser).join("circle").attr("cx",d=>xs(d.p)).attr("cy",d=>ys(d.u)).attr("r",d=>d.p===S.period?6:3.5).attr("fill",d=>stat(d.u)).attr("stroke","#fff").attr("stroke-width",1.5)
      .on("mousemove",(e,d)=>showTip(e,`${qlab(d.p)}: ${pct(d.u)}`)).on("mouseleave",hideTip);
  }
}

// =====================================================================  BESTÄNDE
function pageBestand(){
  const per=S.period, st=D.stock[per], pv=prevP(), stp=pv?D.stock[pv]:null;
  const ids=Object.keys(st).filter(id=>S.view==="alle"||(S.view==="werke"?SITE[id].type==="Werk":SITE[id].type==="Vertrieb"));
  const tot=id=>st[id][0]+st[id][1]+st[id][2], reach=id=>tot(id)/(st[id][3]/90);
  const sum=d3.sum(ids,tot), sumP=stp?d3.sum(ids,id=>stp[id][0]+stp[id][1]+stp[id][2]):null;
  const sw=d3.sum(ids.filter(i=>SITE[i].type==="Werk"),tot), sv_=d3.sum(ids.filter(i=>SITE[i].type==="Vertrieb"),tot);
  const top=ids.slice().sort((a,b)=>tot(b)-tot(a))[0];
  const avgR=d3.sum(ids,tot)/d3.sum(ids,id=>st[id][3]/90);
  title("Bestände",`${teur(sum)} gebunden, ${pct(tot(top)/sum)} davon in ${SITE[top].city}, Reichweite im Mittel ${de(avgR)} Tage`);
  chips([{id:"alle",label:"Alle Standorte"},{id:"werke",label:"Werke"},{id:"vertrieb",label:"Vertrieb"}],c=>S.view===c.id,c=>{S.view=c.id;pageChips();render();});
  const B=$("body"); B.style.gridTemplateColumns="1.25fr 1fr"; B.style.gridTemplateRows="auto 1fr 1fr";
  const dv=sumP?(sum-sumP)/sumP:0;
  B.innerHTML=`<div class="kpis" style="grid-column:1/3;grid-template-columns:repeat(4,1fr)">
   ${kpi("Bestand gesamt",teur(sum),sumP?(dv>=0?"+":"")+de(dv*100,1)+" % ggü. Vorquartal":"",dv>.03?"warn":"")}
   ${kpi("davon Werke",teur(sw),pct(sw/sum)+" des Bestands")}
   ${kpi("davon Vertrieb",teur(sv_),pct(sv_/sum)+" des Bestands")}
   ${kpi("Reichweite",de(avgR)+" Tage","gewichteter Mittelwert")}</div>
   <div class="card" style="grid-row:2/4"><h3>Bestand je Standort<span class="r legend"><span><b style="background:${C.navy}"></b>Rohware</span><span><b style="background:${C.mid}"></b>Halbware</span><span><b style="background:${C.light}"></b>Fertigware</span></span></h3><div id="bars" style="flex:1;min-height:0"></div></div>
   <div class="card"><h3>Entwicklung über die Zeit</h3><div id="area" style="flex:1;min-height:0"></div></div>
   <div class="card"><h3>Reichweite in Tagen<span class="r">Zielkorridor 45 bis 75 Tage (Annahme)</span></h3><div id="reach" style="flex:1;min-height:0"></div></div>`;
  $("tlegend").innerHTML="";
  // gestapelte Balken
  const el=$("bars"),[w,h]=size(el),ml=110,mr=70;
  const srt=ids.slice().sort((a,b)=>tot(b)-tot(a));
  const y=d3.scaleBand().domain(srt).range([4,h-22]).padding(.28), x=d3.scaleLinear().domain([0,d3.max(srt,tot)]).nice().range([ml,w-mr]);
  const svg=d3.select(el).append("svg").attr("width",w).attr("height",h);
  svg.append("g").attr("class","ax").attr("transform",`translate(0,${h-22})`).call(d3.axisBottom(x).ticks(5).tickFormat(v=>teur(v)).tickSize(-(h-26)));
  srt.forEach(id=>{let x0=0;[[0,C.navy,"Rohware"],[1,C.mid,"Halbware"],[2,C.light,"Fertigware"]].forEach(([i,c,n])=>{const v=st[id][i]; if(!v) return;
     svg.append("rect").attr("x",x(x0)).attr("y",y(id)).attr("height",y.bandwidth()).attr("width",0).attr("fill",c).attr("rx",i===2||(!st[id][2]&&i===1)?3:0)
       .on("mousemove",e=>showTip(e,`<b>${SITE[id].city}</b><br>${n} ${teur(v)}`)).on("mouseleave",hideTip)
       .transition().duration(600).attr("width",x(x0+v)-x(x0)); x0+=v;});
    svg.append("text").attr("x",ml-10).attr("y",y(id)+y.bandwidth()/2+4).attr("text-anchor","end").style("font-size","12.5px").attr("fill",C.navy).style("font-weight",SITE[id].type==="Werk"?700:400).text(SITE[id].city);
    svg.append("text").attr("x",x(tot(id))+6).attr("y",y(id)+y.bandwidth()/2+4).style("font-size","11.5px").attr("fill",C.navy).text(teur(tot(id)));});
  // Fläche über Zeit
  const e2=$("area"),[w2,h2]=size(e2),mm={l:62,r:26,t:10,b:24};
  const ser=D.periods.map(p=>{const s=D.stock[p];const r={p,rw:0,hw:0,fw:0};ids.forEach(id=>{r.rw+=s[id][0];r.hw+=s[id][1];r.fw+=s[id][2];});return r;});
  const stack=d3.stack().keys(["rw","hw","fw"])(ser);
  const xs=d3.scalePoint().domain(D.periods).range([mm.l,w2-mm.r]), ys=d3.scaleLinear().domain([0,d3.max(ser,d=>d.rw+d.hw+d.fw)*1.08]).range([h2-mm.b,mm.t]);
  const s2=d3.select(e2).append("svg").attr("width",w2).attr("height",h2);
  s2.append("g").attr("class","ax").attr("transform",`translate(0,${h2-mm.b})`).call(d3.axisBottom(xs).tickFormat(p=>qlab(p).replace(" 20"," ")).tickSize(0).tickPadding(8));
  s2.append("g").attr("class","ax").attr("transform",`translate(${mm.l},0)`).call(d3.axisLeft(ys).ticks(4).tickFormat(v=>teur(v)).tickSize(-(w2-mm.l-mm.r)));
  s2.selectAll(".ar").data(stack).join("path").attr("fill",(d,i)=>[C.navy,C.mid,C.light][i]).attr("fill-opacity",.92).attr("d",d3.area().x(d=>xs(d.data.p)).y0(d=>ys(d[0])).y1(d=>ys(d[1])).curve(d3.curveMonotoneX));
  s2.append("line").attr("x1",xs(per)).attr("x2",xs(per)).attr("y1",mm.t).attr("y2",h2-mm.b).attr("stroke",C.navy).attr("stroke-dasharray","3 3");
  // Reichweite: Punkt auf Korridor
  const e3=$("reach"),[w3,h3]=size(e3),rs=ids.slice().sort((a,b)=>reach(b)-reach(a)).slice(0,9);
  const y3=d3.scaleBand().domain(rs).range([2,h3-20]).padding(.35), x3=d3.scaleLinear().domain([0,Math.max(120,d3.max(rs,reach)*1.08)]).range([110,w3-40]);
  const s3=d3.select(e3).append("svg").attr("width",w3).attr("height",h3);
  s3.append("rect").attr("x",x3(45)).attr("width",x3(75)-x3(45)).attr("y",0).attr("height",h3-20).attr("fill",C.pale).attr("opacity",.7);
  s3.append("g").attr("class","ax").attr("transform",`translate(0,${h3-20})`).call(d3.axisBottom(x3).ticks(6).tickSize(0).tickPadding(6));
  rs.forEach(id=>{const r=reach(id),c=r>75?C.red:r<45?C.amber:C.navy;
    s3.append("line").attr("x1",x3(0)).attr("x2",x3(r)).attr("y1",y3(id)+y3.bandwidth()/2).attr("y2",y3(id)+y3.bandwidth()/2).attr("stroke",C.lgrey).attr("stroke-width",2);
    s3.append("circle").attr("cx",x3(r)).attr("cy",y3(id)+y3.bandwidth()/2).attr("r",6).attr("fill",c);
    s3.append("text").attr("x",100).attr("y",y3(id)+y3.bandwidth()/2+4).attr("text-anchor","end").style("font-size","12px").attr("fill",C.navy).text(SITE[id].city);
    s3.append("text").attr("x",x3(r)+10).attr("y",y3(id)+y3.bandwidth()/2+4).style("font-size","11.5px").attr("fill",c).style("font-weight",700).text(de(r));});
}

// =====================================================================  KOMPLEXITÄTSMATRIX
function pageMatrix(){
  const per=S.period, M=D.matrix, pfs=D.pf.map(p=>p[0]), plants=PLANTS.filter(p=>M[p]);
  const hrs={}; D.techpf[per].forEach(([s,t,f,h])=>{hrs[s+"|"+f]=(hrs[s+"|"+f]||0)+h;});
  const cnt=f=>plants.filter(p=>M[p][f]==="S"||M[p][f]==="Q").length, nS=f=>plants.filter(p=>M[p][f]==="S").length, nQ=f=>plants.filter(p=>M[p][f]==="Q").length;
  const single=pfs.filter(f=>cnt(f)===1), noBack=pfs.filter(f=>nS(f)===1&&nQ(f)===0);
  const flex=d3.sum(pfs,cnt)/(pfs.length*plants.length);
  title("Komplexitätsmatrix",single.length?`${single.length} Produktfamilie${single.length>1?"n hängen":" hängt"} an nur einem Standort, ${noBack.length} ohne qualifizierten Backup`:"Jede Produktfamilie ist an mindestens zwei Standorten abgesichert");
  $("filters").innerHTML=`<div class="legend"><span><b style="background:${C.navy}"></b>Serienfertigung</span><span><b style="background:#fff;border:1.5px dashed ${C.mid}"></b>qualifiziert / Backup</span><span><b style="background:#fff;border:1px solid ${C.xgrey}"></b>nicht möglich</span></div>`;
  const B=$("body"); B.style.gridTemplateColumns="1fr"; B.style.gridTemplateRows="auto 1fr";
  B.innerHTML=`<div class="kpis" style="grid-template-columns:repeat(4,1fr)">
   ${kpi("Single Source",single.length,single.map(f=>PFN[f]).join(", ")||"keine",single.length?"alert":"")}
   ${kpi("Serie ohne Backup",noBack.length,noBack.map(f=>PFN[f]).join(", ")||"keine",noBack.length?"warn":"")}
   ${kpi("Ø Standorte je Produktfamilie",de(d3.mean(pfs,cnt),1))}
   ${kpi("Flexibilitätsgrad",pct(flex),"Anteil möglicher Kombinationen")}</div>
   <div class="card"><h3>Standort und Produktfamilie<span class="r">Stunden = Kapazitätsbedarf am Stichtag | Zeile oder Spalte überfahren hebt hervor</span></h3><div id="mx" style="flex:1;min-height:0"></div></div>`;
  $("tlegend").innerHTML="";
  const el=$("mx"),[w,h]=size(el),ml=190,mr=180,mt=58;
  const x=d3.scaleBand().domain(plants).range([ml,w-mr]).padding(.07), y=d3.scaleBand().domain(pfs).range([mt,h-6]).padding(.1);
  const svg=d3.select(el).append("svg").attr("width",w).attr("height",h);
  const hmax=d3.max(Object.values(hrs));
  // Kopf mit Werksauslastung
  plants.forEach(p=>{const m=D.mach[per].filter(q=>q[1]===p),u=d3.sum(m,q=>q[4])/d3.sum(m,q=>q[5]),cx=x(p)+x.bandwidth()/2;
    svg.append("text").attr("x",cx).attr("y",18).attr("text-anchor","middle").style("font-size","13.5px").style("font-weight",700).attr("fill",C.navy).text(SITE[p].city);
    svg.append("rect").attr("x",cx-34).attr("y",28).attr("width",68).attr("height",6).attr("rx",3).attr("fill",C.xgrey);
    svg.append("rect").attr("x",cx-34).attr("y",28).attr("width",68*Math.min(u/1.1,1)).attr("height",6).attr("rx",3).attr("fill",stat(u));
    svg.append("text").attr("x",cx).attr("y",48).attr("text-anchor","middle").style("font-size","10.5px").attr("fill",C.grey).text("Auslastung "+pct(u));});
  const hl=svg.append("g");
  pfs.forEach(f=>{svg.append("text").attr("x",ml-14).attr("y",y(f)+y.bandwidth()/2+5).attr("text-anchor","end").style("font-size","13.5px").attr("fill",C.navy).style("font-weight",600).text(PFN[f]);
    const tg=single.includes(f)?["Single Source",C.red,"#FCE3E7"]:noBack.includes(f)?["ohne Backup","#9A6512","#FDF0DC"]:cnt(f)>=3?["robust",C.navy,C.pale]:["abgesichert",C.navy,C.pale];
    const tx=w-mr+18; svg.append("rect").attr("x",tx).attr("y",y(f)+y.bandwidth()/2-11).attr("width",104).attr("height",22).attr("rx",11).attr("fill",tg[2]);
    svg.append("text").attr("x",tx+52).attr("y",y(f)+y.bandwidth()/2+4).attr("text-anchor","middle").style("font-size","11.5px").style("font-weight",600).attr("fill",tg[1]).text(tg[0]);});
  const cells=[];plants.forEach(p=>pfs.forEach(f=>cells.push({p,f,s:M[p][f],h:hrs[p+"|"+f]||0})));
  const g=svg.append("g").selectAll("g").data(cells).join("g").attr("class","cell");
  g.append("rect").attr("x",d=>x(d.p)).attr("y",d=>y(d.f)).attr("width",x.bandwidth()).attr("height",y.bandwidth()).attr("rx",8)
    .attr("fill",d=>d.s==="S"?C.navy:"#fff").attr("stroke",d=>d.s==="Q"?C.mid:C.xgrey).attr("stroke-width",d=>d.s==="Q"?1.6:1).attr("stroke-dasharray",d=>d.s==="Q"?"5 4":null);
  g.filter(d=>d.s==="S").append("text").attr("x",d=>x(d.p)+14).attr("y",d=>y(d.f)+y.bandwidth()/2-2).style("font-size","12px").attr("fill","rgba(255,255,255,.75)").text("Serie");
  g.filter(d=>d.s==="S").append("text").attr("x",d=>x(d.p)+14).attr("y",d=>y(d.f)+y.bandwidth()/2+15).style("font-size","15px").style("font-weight",700).attr("fill","#fff").text(d=>de(d.h)+" h");
  g.filter(d=>d.s==="S").append("rect").attr("x",d=>x(d.p)+x.bandwidth()-14-60).attr("y",d=>y(d.f)+y.bandwidth()/2-3).attr("width",60).attr("height",6).attr("rx",3).attr("fill","rgba(255,255,255,.2)");
  g.filter(d=>d.s==="S").append("rect").attr("x",d=>x(d.p)+x.bandwidth()-14-60).attr("y",d=>y(d.f)+y.bandwidth()/2-3).attr("width",d=>60*d.h/hmax).attr("height",6).attr("rx",3).attr("fill",C.light);
  g.filter(d=>d.s==="Q").append("text").attr("x",d=>x(d.p)+x.bandwidth()/2).attr("y",d=>y(d.f)+y.bandwidth()/2+5).attr("text-anchor","middle").style("font-size","12.5px").attr("fill",C.mid).text("qualifiziert");
  g.on("mouseenter",(e,d)=>{hl.selectAll("*").remove();
      hl.append("rect").attr("x",ml-180).attr("y",y(d.f)-3).attr("width",w-ml+180-mr+130).attr("height",y.bandwidth()+6).attr("rx",8).attr("fill",C.pale).attr("opacity",.55);
      hl.append("rect").attr("x",x(d.p)-3).attr("y",mt-56).attr("width",x.bandwidth()+6).attr("height",h-mt+52).attr("rx",8).attr("fill",C.pale).attr("opacity",.55);
      showTip(e,`<b>${PFN[d.f]} in ${SITE[d.p].city}</b><br>${d.s==="S"?"Serienfertigung, "+de(d.h)+" h Bedarf":d.s==="Q"?"qualifiziert, aktuell kein Volumen":"nicht möglich"}`);})
   .on("mouseleave",()=>{hl.selectAll("*").remove();hideTip();});
}

// =====================================================================  VERLAGERUNGSSIMULATION
function pageSim(){
  const per=S.period, M=D.matrix, plants=PLANTS.filter(p=>M[p]);
  if(!S.sim){ // Einstieg mit einem Fall, in dem mindestens ein Werk übernehmen kann
    S.sim={pf:"PF_MED",von:null,nach:null,ant:30,fak:1.15};
    const tp0=D.techpf[per], b0=d3.rollup(tp0,v=>d3.sum(v,d=>d[3]),d=>d[0],d=>d[1]);
    outer: for(const [pf] of D.pf) for(const v of plants.filter(p=>M[p][pf]==="S")){
      const mv=d3.rollup(tp0.filter(d=>d[0]===v&&d[2]===pf),x=>d3.sum(x,d=>d[3])*.3,d=>d[1]);
      for(const n of plants.filter(p=>p!==v&&M[p][pf]!=="-")){
        let ok=mv.size>0; mv.forEach((h,t)=>{ if(!(D.kapa[n]&&D.kapa[n][t])||((b0.get(n)?.get(t)||0)+h*1.15)/D.kapa[n][t]>=.95) ok=false; });
        if(ok){ S.sim.pf=pf; S.sim.von=v; S.sim.nach=n; break outer; } } } }
  const sm=S.sim;
  const quellen=plants.filter(p=>M[p][sm.pf]==="S"); if(!quellen.includes(sm.von)) sm.von=quellen[0];
  const tp=D.techpf[per], kap=D.kapa;
  const base=d3.rollup(tp,v=>d3.sum(v,d=>d[3]),d=>d[0],d=>d[1]);
  const move=d3.rollup(tp.filter(d=>d[0]===sm.von&&d[2]===sm.pf),v=>d3.sum(v,d=>d[3])*sm.ant/100,d=>d[1]);
  const tot=d3.sum([...move.values()]);
  // Bewertung je möglichem Zielwerk
  function evalTarget(n){
    const q=M[n][sm.pf], rows=[], fehlt=[];
    move.forEach((h,t)=>{ if(kap[n]&&kap[n][t]) rows.push({w:n,t,vor:(base.get(n)?.get(t)||0)/kap[n][t],nach:((base.get(n)?.get(t)||0)+h*sm.fak)/kap[n][t]}); else fehlt.push(t); });
    const maxZ=d3.max(rows,r=>r.nach)||0;
    let st,col,txt;
    if(q==="-"){st="nicht qualifiziert";col=C.grey;txt="Neuqualifizierung nötig";}
    else if(fehlt.length){st="Technologie fehlt";col=C.red;txt=fehlt.join(", ");}
    else if(maxZ>=1){st="Engpass";col=C.red;txt="max. "+pct(maxZ);}
    else if(maxZ>=.95){st="knapp";col=C.amber;txt="max. "+pct(maxZ);}
    else {st="möglich";col=C.mid;txt="max. "+pct(maxZ);}
    return {n,q,rows,fehlt,maxZ,st,col,txt,ok:st==="möglich"||st==="knapp"};
  }
  const cand=plants.filter(p=>p!==sm.von).map(evalTarget).sort((a,b)=>(b.ok-a.ok)||(a.q==="-")-(b.q==="-")||a.maxZ-b.maxZ);
  const good=cand.filter(c=>c.st==="möglich"), knapp=cand.filter(c=>c.st==="knapp");
  if(!cand.find(c=>c.n===sm.nach)) sm.nach=(cand[0]||{}).n;
  const sel=cand.find(c=>c.n===sm.nach);
  const srcRows=[]; move.forEach((h,t)=>srcRows.push({w:sm.von,t,vor:(base.get(sm.von)?.get(t)||0)/kap[sm.von][t],nach:((base.get(sm.von)?.get(t)||0)-h)/kap[sm.von][t]}));
  title("Verlagerungssimulation", good.length?`${sm.ant} % ${PFN[sm.pf]} aus ${SITE[sm.von].city}: ${good.length} Werk${good.length>1?"e können":" kann"} übernehmen, am besten ${SITE[good[0].n].city}`
        : knapp.length?`${sm.ant} % ${PFN[sm.pf]} aus ${SITE[sm.von].city}: nur knapp darstellbar in ${knapp.map(c=>SITE[c.n].city).join(", ")}`
        : `${sm.ant} % ${PFN[sm.pf]} aus ${SITE[sm.von].city}: kein Werk kann ohne Investition übernehmen`);
  $("filters").innerHTML="";
  const B=$("body"); B.style.gridTemplateColumns="300px 1fr"; B.style.gridTemplateRows="auto 1fr";
  const opt=(arr,cur,key,lab)=>arr.map(a=>`<div class="chip solid ${a===cur?"on":""}" data-k="${key}" data-v="${a}">${lab(a)}</div>`).join("");
  B.innerHTML=`<div class="card" style="grid-row:1/3;overflow-y:auto">
     <div class="ctl"><label>Welche Produktfamilie?</label><div class="opts">${opt(D.pf.map(p=>p[0]),sm.pf,"pf",f=>PFN[f])}</div></div>
     <div class="ctl"><label>Aus welchem Werk?</label><div class="opts">${quellen.length?opt(quellen,sm.von,"von",p=>SITE[p].city):`<span class="tag red">keine Serienfertigung</span>`}</div></div>
     <div class="ctl"><label>Wie viel Volumen?</label><div class="rv" id="antv">${sm.ant} %</div><input type="range" min="5" max="100" step="5" value="${sm.ant}" id="ant">
       <div style="font-size:12px;color:#999">${de(tot)} h je Quartal im Quellwerk</div></div>
     <div class="ctl"><label>Zeitfaktor Zielwerk</label><div class="rv" id="fakv">${de(sm.fak,2)}</div><input type="range" min="0.7" max="1.8" step="0.05" value="${sm.fak}" id="fak">
       <div style="font-size:12px;color:#999">mehr Stunden je Stück im Zielwerk, z. B. bei geringerer Automatisierung</div></div>
   </div>
   <div class="card"><h3>Wohin lässt sich verlagern?<span class="r">Karte anklicken für Details</span></h3>
     <div class="cands">${cand.map(c=>`<div class="cand ${c.n===sm.nach?"sel":""}" data-t="${c.n}" style="border-top-color:${c.col}">
        <div class="cc">${SITE[c.n].city}</div><div class="cs" style="color:${c.col===C.grey?C.grey:c.col===C.mid?C.navy:c.col}">${c.st}</div>
        <div class="ct">${c.txt}</div><div class="cq">${c.q==="S"?"Serie":c.q==="Q"?"qualifiziert":"nicht qualifiziert"}</div></div>`).join("")}</div></div>
   <div class="card">${sel?`<div class="verdict ${sel.ok?"ok":"bad"}"><div class="ic" style="background:${sel.ok?C.navy:C.red}">${sel.ok?"&#10003;":"!"}</div><div>${
      sel.st==="nicht qualifiziert"?`${SITE[sel.n].city} ist für ${PFN[sm.pf]} nicht qualifiziert. Verlagerung erfordert Werkzeuge, Freigaben und Anlaufzeit.`:
      sel.fehlt.length?`In ${SITE[sel.n].city} fehlt die Technologie <b>${sel.fehlt.join(", ")}</b>. Zukauf oder Anlageninvest nötig.`:
      sel.ok?`${SITE[sel.n].city} nimmt ${de(tot*sm.fak)} h auf. Höchste Last danach ${pct(sel.maxZ)}, ${SITE[sm.von].city} wird um ${de(tot)} h entlastet.`:
      `${SITE[sel.n].city} gerät in Engpässe: <b>${sel.rows.filter(r=>r.nach>=1).map(r=>r.t+" "+pct(r.nach)).join(", ")}</b>.`}</div></div>`:""}
     <h3 style="margin-top:14px">Auslastung vorher und nachher je Technologie<span class="r legend"><span><b style="background:${C.lgrey};border-radius:50%"></b>Ist</span><span><b style="background:${C.navy};border-radius:50%"></b>nach Verlagerung</span></span></h3>
     <div id="db" style="flex:1;min-height:0"></div>
     <div style="font-size:11.5px;color:#999;margin-top:4px">Vereinfachte Logik auf Technologieebene. Werkzeuge, Rüstaufwand und Logistikkosten sind nicht enthalten.</div></div>`;
  B.style.gridTemplateRows="auto 1fr";
  $("tlegend").innerHTML="";
  B.querySelectorAll(".chip[data-k]").forEach(c=>c.onclick=()=>{sm[c.dataset.k]=c.dataset.v;render();});
  B.querySelectorAll(".cand").forEach(c=>c.onclick=()=>{sm.nach=c.dataset.t;render();});
  const ant=$("ant"),fak=$("fak");
  ant.oninput=()=>{$("antv").textContent=ant.value+" %";}; ant.onchange=()=>{sm.ant=+ant.value;render();};
  fak.oninput=()=>{$("fakv").textContent=de(+fak.value,2);}; fak.onchange=()=>{sm.fak=+fak.value;render();};
  const rows=srcRows.concat(sel?sel.rows:[]);
  const el=$("db"),[w,h]=size(el); if(!rows.length) return;
  const lab=r=>SITE[r.w].city+" | "+r.t;
  const y=d3.scaleBand().domain(rows.map(lab)).range([4,Math.min(h-24,rows.length*44+4)]).padding(.3);
  const x=d3.scaleLinear().domain([Math.min(.3,d3.min(rows,r=>Math.min(r.vor,r.nach))-.05),Math.max(1.15,d3.max(rows,r=>Math.max(r.vor,r.nach))+.05)]).range([250,w-110]);
  const svg=d3.select(el).append("svg").attr("width",w).attr("height",h);
  const yb=y.range()[1];
  svg.append("rect").attr("x",x(1)).attr("width",x.range()[1]-x(1)).attr("y",0).attr("height",yb).attr("fill","#FCEEF0");
  svg.append("rect").attr("x",x(.95)).attr("width",x(1)-x(.95)).attr("y",0).attr("height",yb).attr("fill","#FDF4E6");
  svg.append("g").attr("class","ax").attr("transform",`translate(0,${yb})`).call(d3.axisBottom(x).ticks(6).tickFormat(d3.format(".0%")).tickSize(-yb));
  rows.forEach(r=>{const cy=y(lab(r))+y.bandwidth()/2;
    svg.append("text").attr("x",236).attr("y",cy+4).attr("text-anchor","end").style("font-size","12.5px").attr("fill",C.navy).style("font-weight",r.w===sm.nach?700:400).text(lab(r));
    svg.append("line").attr("x1",x(r.vor)).attr("x2",x(r.vor)).attr("y1",cy).attr("y2",cy).attr("stroke",r.nach>r.vor?stat(r.nach):C.mid).attr("stroke-width",4).attr("stroke-linecap","round").transition().duration(700).attr("x2",x(r.nach));
    svg.append("circle").attr("cx",x(r.vor)).attr("cy",cy).attr("r",7).attr("fill",C.lgrey);
    svg.append("circle").attr("cx",x(r.vor)).attr("cy",cy).attr("r",8).attr("fill",stat(r.nach)).attr("stroke",C.navy).attr("stroke-width",1.5).transition().duration(700).attr("cx",x(r.nach));
    svg.append("text").attr("x",x(Math.max(r.nach,r.vor))+14).attr("y",cy+4).style("font-size","12px").style("font-weight",700).attr("fill",C.navy).text(pct(r.vor)+" auf "+pct(r.nach));});
}

// =====================================================================  DATENMODELL
function pageDaten(){
  title("Datenmodell",`${D.sheets.length} Datenblätter in einer Excel-Datei speisen das komplette Cockpit`);
  $("filters").innerHTML=`<div class="legend"><span><b style="background:${C.navy}"></b>Stammdaten</span><span><b style="background:${C.mid}"></b>Bewegungsdaten je Stichtag</span></div>`;
  const B=$("body"); B.style.gridTemplateColumns="1.35fr 1fr"; B.style.gridTemplateRows="1fr";
  B.innerHTML=`<div class="card"><h3>Datenblätter und Verknüpfungen<span class="r">Blatt anklicken für Details</span></h3><div id="er" style="flex:1;min-height:0"></div></div><div class="card" id="det"></div>`;
  const pos={Kunden:[0,0],Standorte:[0,1.5],Lieferanten:[0,3],Produktfamilien:[0,4.5],
    Absatz:[1,0],Bestaende:[1,0.9],KPIs:[1,1.8],Materialfluss:[1,2.7],Komplexitaetsmatrix:[1,4.5],
    Hallen:[2,0.6],Lager:[2,1.8],Lagerbelegung:[2,3],Anlagen:[3,0.6],Belastung:[3,1.8],OEE:[3,3]};
  const stam=new Set(["Standorte","Lieferanten","Produktfamilien","Hallen","Anlagen","Komplexitaetsmatrix","Kunden","Lager"]);
  const links=[["Standorte","Hallen","standort_id"],["Hallen","Anlagen","halle_id"],["Anlagen","Belastung","anlage_id"],["Anlagen","OEE","anlage_id"],["Standorte","Bestaende","standort_id"],["Standorte","KPIs","standort_id"],
    ["Standorte","Materialfluss","von_id / nach_id"],["Lieferanten","Materialfluss","von_id"],["Produktfamilien","Komplexitaetsmatrix","pf_id"],["Standorte","Komplexitaetsmatrix","standort_id"],["Produktfamilien","Belastung","pf_id"],
    ["Kunden","Absatz","kunde_id"],["Standorte","Absatz","werk_id"],["Standorte","Lager","standort_id"],["Hallen","Lager","halle_id"],["Lager","Lagerbelegung","lager_id"]];
  const el=$("er"),[w,h]=size(el),bw=Math.min(178,(w-40)/4-22),bh=50;
  const X=c=>20+c*((w-40-bw)/3), Y=r=>10+r*((h-20-bh)/4.5);
  const svg=d3.select(el).append("svg").attr("width",w).attr("height",h);
  S.sheet=S.sheet||"Anlagen";
  const lg=svg.append("g");
  const drawLinks=()=>{lg.selectAll("*").remove();links.forEach(([a,b,k])=>{const pa=pos[a],pb=pos[b];const x1=X(pa[0])+bw,y1=Y(pa[1])+bh/2,x2=X(pb[0]),y2=Y(pb[1])+bh/2;
    const on=S.sheet===a||S.sheet===b; const mx=(x1+x2)/2;
    const sameCol=pa[0]===pb[0]; const d=sameCol?`M${X(pa[0])+bw/2},${Y(pa[1])+(pb[1]>pa[1]?bh:0)}L${X(pb[0])+bw/2},${Y(pb[1])+(pb[1]>pa[1]?0:bh)}`:`M${x1},${y1}C${mx},${y1} ${mx},${y2} ${x2},${y2}`;
    lg.append("path").attr("d",d).attr("fill","none").attr("stroke",on?C.navy:C.lgrey).attr("stroke-width",on?2:1.2);
    if(on){const p=lg.select("path:last-child").node(),m=p.getPointAtLength(p.getTotalLength()/2);
      lg.append("rect").attr("x",m.x-44).attr("y",m.y-9).attr("width",88).attr("height",18).attr("rx",9).attr("fill","#fff").attr("stroke",C.navy);
      lg.append("text").attr("x",m.x).attr("y",m.y+4).attr("text-anchor","middle").style("font-size","10.5px").attr("fill",C.navy).text(k);}});};
  const ents=svg.append("g").selectAll("g").data(D.sheets).join("g").attr("class",d=>"ent"+(d.name===S.sheet?" sel":"")).attr("transform",d=>`translate(${X(pos[d.name][0])},${Y(pos[d.name][1])})`);
  ents.append("rect").attr("class","box").attr("width",bw).attr("height",bh).attr("rx",9);
  ents.append("rect").attr("width",5).attr("height",bh).attr("rx",2).attr("fill",d=>stam.has(d.name)?C.navy:C.mid);
  ents.append("text").attr("x",16).attr("y",22).style("font-size","13.5px").style("font-weight",700).attr("fill",C.navy).text(d=>d.name);
  ents.append("text").attr("x",16).attr("y",40).style("font-size","11.5px").attr("fill",C.grey).text(d=>de(d.rows)+" Zeilen | "+d.cols.length+" Spalten");
  ents.on("click",(e,d)=>{S.sheet=d.name;ents.attr("class",x=>"ent"+(x.name===S.sheet?" sel":""));drawLinks();detail();});
  drawLinks();
  function detail(){const s=D.sheets.find(x=>x.name===S.sheet);
    $("det").innerHTML=`<h3>${stam.has(s.name)?"Stammdaten":"Bewegungsdaten je Stichtag"}</h3><div style="font-size:21px;font-weight:700">${s.name}</div>
     <div style="font-size:13.5px;margin:6px 0 12px;line-height:1.45">${s.inhalt}</div>
     <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:14px">
       <div class="kpi" style="padding:9px 12px"><div class="l">Aktualisierung</div><div style="font-size:15px;font-weight:700;margin-top:3px">${s.freq}</div></div>
       <div class="kpi" style="padding:9px 12px"><div class="l">Quellsystem (Vorschlag)</div><div style="font-size:13.5px;font-weight:700;margin-top:3px">${s.quelle}</div></div></div>
     <h3>Spalten</h3><div style="margin-bottom:12px">${s.cols.map(c=>`<span class="tag" style="margin-bottom:5px">${c}</span>`).join("")}</div>
     <h3>Beispielzeilen</h3><div class="scroll" style="overflow:auto"><table class="tbl"><tr>${s.cols.map(c=>`<th>${c}</th>`).join("")}</tr>${s.sample.map(r=>`<tr>${r.map(v=>`<td>${v==null?"":typeof v==="number"?de(v,Number.isInteger(v)?0:2):v}</td>`).join("")}</tr>`).join("")}</table></div>`;}
  detail();
}

// =====================================================================  KENNZAHLEN
function kpiMap(el,units,k,val,status,SC,fv){
  const [w,h]=size(el), O=D.korte||{};
  const pts=units.filter(u=>O[u]&&O[u][3]!=null).map(u=>({u,info:O[u],v:val(u,k.k)}));
  const svg=d3.select(el).append("svg").attr("width",w).attr("height",h);
  if(!pts.length){svg.append("text").attr("x",20).attr("y",30).attr("fill",C.grey).text("Keine Standortkoordinaten hinterlegt.");return;}
  const proj=d3.geoNaturalEarth1().fitExtent([[60,50],[w-60,h-60]],{type:"MultiPoint",coordinates:pts.map(p=>[p.info[4],p.info[3]])});
  if(WORLD){ const land=topojson.feature(WORLD,WORLD.objects.countries);
    svg.append("g").selectAll("path").data(land.features.filter(f=>f.id!=="010")).join("path").attr("d",d3.geoPath(proj)).attr("fill","#E9ECF4").attr("stroke","#fff").attr("stroke-width",.6); }
  pts.forEach(p=>{const q=proj([p.info[4],p.info[3]]);p.x0=q[0];p.y0=q[1];p.x=q[0];p.y=q[1];});
  // nahe Standorte auseinanderziehen, Hinweislinie zeigt den echten Ort
  for(let it=0;it<120;it++) for(let i=0;i<pts.length;i++) for(let j=i+1;j<pts.length;j++){
    const a=pts[i],b=pts[j],dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy)||.01,min=74;
    if(d<min){const m=(min-d)/2,ux=dx/d||1,uy=dy/d; a.x-=ux*m;a.y-=uy*m;b.x+=ux*m;b.y+=uy*m;} }
  const g=svg.append("g");
  pts.forEach(p=>{ if(Math.hypot(p.x-p.x0,p.y-p.y0)>3){ g.append("line").attr("x1",p.x0).attr("y1",p.y0).attr("x2",p.x).attr("y2",p.y).attr("stroke",C.grey).attr("stroke-dasharray","3 2"); }
    g.append("circle").attr("cx",p.x0).attr("cy",p.y0).attr("r",3).attr("fill",C.navy); });
  const nodes=g.selectAll(".kn").data(pts).join("g").attr("class","kn").style("cursor","pointer").attr("transform",p=>`translate(${p.x},${p.y})`);
  nodes.append("circle").attr("r",26).attr("fill",p=>SC[status(k,p.v)]||C.lgrey).attr("stroke",p=>S.ksel.u===p.u?C.navy:"#fff").attr("stroke-width",p=>S.ksel.u===p.u?3:2);
  nodes.append("text").attr("text-anchor","middle").attr("y",-2).style("font-size",p=>p.u.length>4?"9.5px":"11.5px").style("font-weight",700).attr("fill",p=>status(k,p.v)==="knapp"?C.navy:"#fff").text(p=>p.u.replace(/-Chev\.?$/i,"-Ch."));
  nodes.append("text").attr("text-anchor","middle").attr("y",11).style("font-size","10.5px").attr("fill",p=>status(k,p.v)==="knapp"?C.navy:"#fff").text(p=>p.v==null?"":fv(p.v));
  nodes.append("text").attr("text-anchor","middle").attr("y",42).style("font-size","11px").attr("fill",C.navy).style("paint-order","stroke").style("stroke","#fff").style("stroke-width","3px").text(p=>p.info[1]);
  nodes.on("mousemove",(e,p)=>showTip(e,`<b>${p.u} | ${p.info[0]}</b><br>${p.info[1]}<br>${k.k}: ${p.v==null?"keine Daten":fv(p.v)+" "+k.u}`)).on("mouseleave",hideTip)
       .on("click",(e,p)=>{S.ksel={k:k.k,u:p.u};render();});
  const ohne=units.filter(u=>!O[u]||O[u][3]==null);
  if(ohne.length) svg.append("text").attr("x",14).attr("y",h-12).style("font-size","11px").attr("fill",C.grey).text("Ohne Standort auf der Karte: "+ohne.join(", "));
}

const TOL=.05;   // Toleranz für "knapp verfehlt": 5 % relativ zum Zielwert
function pageKpi(){
  const R=D.kpi||[], per=S.period;
  if(!R.length){ title("Kennzahlen","Keine Kennzahlendatei geladen"); $("body").innerHTML=`<div class="card"><div class="msg">kpi_input.xlsx fehlt. Standortdateien in kpi_rohdaten ablegen und kpi_zusammenfuehren.py ausführen.</div></div>`; return; }
  // Zeilen: [einheit, kategorie, kpi, einheit_mass, ziel_text, op, ziel, monat, wert]
  const units=[...new Set(R.map(r=>r[0]))].sort(), cats=[...new Set(R.map(r=>r[1]))];
  S.kcats=S.kcats||new Set(cats);
  const kpis=[...new Map(R.filter(r=>S.kcats.has(r[1])).map(r=>[r[2],{k:r[2],cat:r[1],u:r[3],t:r[4],op:r[5],z:r[6]}])).values()]
     .sort((a,b)=>cats.indexOf(a.cat)-cats.indexOf(b.cat));
  const fv=v=>Math.abs(v)>=1e6?de(v/1e6,1)+" Mio.":Math.abs(v)>=1e4?de(v/1e3,0)+" T":de(v,Number.isInteger(v)?0:1);
  const val=(u,k,m=per)=>{const r=R.find(x=>x[0]===u&&x[2]===k&&x[7]===m);return r?r[8]:null;};
  const meets=(op,z,v)=>op==="<"?v<z:op==="<="?v<=z:op===">"?v>z:op===">="?v>=z:v===z;
  const better=(op,a,b)=>op&&op[0]==="<"?a<b:a>b;
  function status(k,v){ if(v==null||k.z==null||!k.op) return null; if(meets(k.op,k.z,v)) return "ok";
    const tol=Math.abs(k.z)*TOL; return Math.abs(v-k.z)<=tol?"knapp":"verfehlt"; }
  const SC={ok:C.mid,knapp:C.amber,verfehlt:C.red};
  const SL={ok:"im Ziel",knapp:"knapp verfehlt",verfehlt:"verfehlt"};
  const cells=[]; kpis.forEach(k=>units.forEach(u=>{const v=val(u,k.k);cells.push({k,u,v,s:status(k,v)});}));
  const have=cells.filter(c=>c.s), nOk=have.filter(c=>c.s==="ok").length, nKn=have.filter(c=>c.s==="knapp").length, nVf=have.filter(c=>c.s==="verfehlt").length;
  const worst=d3.rollups(have.filter(c=>c.s==="verfehlt"),v=>v.length,c=>c.k.k).sort((a,b)=>b[1]-a[1])[0];
  title("Kennzahlen",`${nOk} von ${have.length} Werten im Ziel${worst?`, größter Handlungsbedarf bei ${worst[0]} (${worst[1]} Einheiten verfehlt)`:""}`);
  chips(cats.map(c=>({id:c,label:c})),c=>S.kcats.has(c.id),c=>{ if(S.kcats.has(c.id)&&S.kcats.size>1) S.kcats.delete(c.id); else S.kcats.add(c.id); render(); });
  S.kview=S.kview||"matrix";
  const seg=document.createElement("div"); seg.style.cssText="display:flex;border:1px solid #DADDE8;border-radius:999px;overflow:hidden;margin-left:8px";
  [["matrix","Matrix"],["karte","Karte"]].forEach(([id,l])=>{const d=document.createElement("div");d.textContent=l;
    d.style.cssText=`font-size:12.5px;padding:5px 12px;cursor:pointer;${S.kview===id?"background:#000055;color:#fff":"background:#fff;color:#999"}`;
    d.onclick=()=>{S.kview=id;render();}; seg.appendChild(d);});
  $("filters").appendChild(seg);
  if(!S.ksel||!cells.find(c=>c.k.k===S.ksel.k&&c.u===S.ksel.u)) S.ksel={k:(cells.find(c=>c.s==="verfehlt")||cells[0]).k.k,u:(cells.find(c=>c.s==="verfehlt")||cells[0]).u};
  const B=$("body"); B.style.gridTemplateColumns="2.1fr 1fr"; B.style.gridTemplateRows="auto 1fr";
  const [yy,mm]=per.split("-"); const mlab=new Date(+yy,+mm-1,1).toLocaleDateString("de-DE",{month:"long",year:"numeric"});
  B.innerHTML=`<div class="kpis" style="grid-column:1/3;grid-template-columns:repeat(4,1fr)">
    ${kpi("Im Ziel",nOk,pct(nOk/Math.max(have.length,1))+" aller Werte")}
    ${kpi("Knapp verfehlt",nKn,"bis 5 % neben dem Ziel",nKn?"warn":"")}
    ${kpi("Verfehlt",nVf,"mehr als 5 % neben dem Ziel",nVf?"alert":"")}
    ${kpi("Datenstand",mlab,units.length+" Einheiten | "+kpis.length+" Kennzahlen")}</div>
   <div class="card"><h3>${S.kview==="karte"?`Standorte | <select id="kpick" style="font:inherit;font-size:12.5px;text-transform:none;letter-spacing:0;color:#000055;border:1px solid #DADDE8;border-radius:6px;padding:3px 6px">${kpis.map(x=>`<option ${x.k===S.ksel.k?"selected":""}>${x.k}</option>`).join("")}</select>`:"Aktuelle Werte je Einheit"}<span class="r legend"><span><b style="background:${C.mid}"></b>im Ziel</span><span><b style="background:${C.amber}"></b>knapp</span><span><b style="background:${C.red}"></b>verfehlt</span></span></h3>${S.kview==="karte"?`<div id="kmap" style="flex:1;min-height:0"></div>`:`<div class="scroll" id="kmx" style="overflow:auto"></div>`}</div>
   <div class="card" id="kdet"></div>`;
  // Matrix als Tabelle
  let h=`<table class="kt"><colgroup><col style="width:128px"><col style="width:42px">${units.map(()=>"<col>").join("")}</colgroup><tr><th class="kh">Kennzahl</th><th class="kz">Ziel</th>${units.map(u=>`<th title="${u}">${u}</th>`).join("")}</tr>`;
  let lastCat=null;
  kpis.forEach(k=>{ if(k.cat!==lastCat){ h+=`<tr class="kc"><td colspan="${units.length+2}">${k.cat}</td></tr>`; lastCat=k.cat; }
    h+=`<tr><td class="kh"><b>${k.k}</b><span>${k.u}</span></td><td class="kz">${k.t}</td>`;
    units.forEach(u=>{const c=cells.find(x=>x.k.k===k.k&&x.u===u), sel=S.ksel.k===k.k&&S.ksel.u===u;
      if(c.v==null){ h+=`<td><div class="kcell na">keine Daten</div></td>`; return; }
      const i=D.periods.indexOf(per), pv=i>0?val(u,k.k,D.periods[i-1]):null;
      const tr=pv==null||pv===c.v?"":better(k.op,c.v,pv)?`<i title="besser als Vormonat">&#9650;</i>`:`<i title="schlechter als Vormonat">&#9660;</i>`;
      const col=SC[c.s]||C.lgrey;
      h+=`<td><div class="kcell ${sel?"sel":""}" data-k="${k.k}" data-u="${u}" style="background:${col};color:${c.s==="knapp"?C.navy:"#fff"}">${fv(c.v)}${tr}</div></td>`;});
    h+=`</tr>`;});
  if(S.kview==="matrix"){ $("kmx").innerHTML=h+`</table>`;
    $("kmx").querySelectorAll(".kcell[data-k]").forEach(e=>e.onclick=()=>{S.ksel={k:e.dataset.k,u:e.dataset.u};render();}); }
  // Detail
  const k=kpis.find(x=>x.k===S.ksel.k)||kpis[0], u=S.ksel.u, v=val(u,k.k), s=status(k,v);
  const ser=D.periods.map(p=>({p,v:val(u,k.k,p)})).filter(d=>d.v!=null), avg=d3.mean(ser,d=>d.v);
  const okM=ser.filter(d=>meets(k.op,k.z,d.v)).length;
  $("kdet").innerHTML=`<h3>${k.cat} | ${u}</h3><div style="font-size:21px;font-weight:700">${k.k}</div><div style="font-size:12.5px;color:${C.grey};margin-bottom:10px">${k.u} | Ziel ${k.t}</div>
    <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px">
      <div class="kpi" style="padding:8px 11px;border-top-color:${SC[s]||C.navy}"><div class="l">Aktuell</div><div class="v" style="font-size:22px">${v==null?"":fv(v)}</div><div class="d">${SL[s]||""}</div></div>
      <div class="kpi" style="padding:8px 11px"><div class="l">Ø Zeitraum</div><div class="v" style="font-size:22px">${avg==null?"":fv(avg)}</div><div class="d">${ser.length} Monate</div></div>
      <div class="kpi" style="padding:8px 11px"><div class="l">Monate im Ziel</div><div class="v" style="font-size:22px">${okM} / ${ser.length}</div></div></div>
    <h3 style="margin-top:14px">Verlauf</h3><div id="kline" style="height:170px"></div>
    <h3 style="margin-top:10px">Vergleich der Einheiten im ${mlab.split(" ")[0]}</h3><div class="scroll" id="krank"></div>`;
  const el=$("kline"),[w,hh]=size(el),m={l:40,r:16,t:10,b:22};
  const sv=d3.select(el).append("svg").attr("width",w).attr("height",hh);
  const x=d3.scalePoint().domain(D.periods).range([m.l,w-m.r]);
  const ext=d3.extent(ser.map(d=>d.v).concat([k.z]));const pad=(ext[1]-ext[0])*.15||1;
  const y=d3.scaleLinear().domain([Math.max(0,ext[0]-pad),ext[1]+pad]).range([hh-m.b,m.t]);
  sv.append("g").attr("class","ax").attr("transform",`translate(0,${hh-m.b})`).call(d3.axisBottom(x).tickFormat(p=>new Date(+p.slice(0,4),+p.slice(5)-1,1).toLocaleDateString("de-DE",{month:"short"})).tickSize(0).tickPadding(7));
  sv.append("g").attr("class","ax").attr("transform",`translate(${m.l},0)`).call(d3.axisLeft(y).ticks(4).tickSize(-(w-m.l-m.r)));
  const bad=k.op&&k.op[0]==="<"?[y(k.z),m.t]:[hh-m.b,y(k.z)];
  sv.append("rect").attr("x",m.l).attr("width",w-m.l-m.r).attr("y",Math.min(...bad)).attr("height",Math.abs(bad[0]-bad[1])).attr("fill","#FCEEF0").attr("opacity",.8);
  sv.append("line").attr("x1",m.l).attr("x2",w-m.r).attr("y1",y(k.z)).attr("y2",y(k.z)).attr("stroke",C.red).attr("stroke-dasharray","4 3");
  sv.append("text").attr("x",w-m.r).attr("y",y(k.z)-4).attr("text-anchor","end").style("font-size","10.5px").attr("fill",C.red).text("Ziel "+k.t);
  sv.append("path").datum(ser).attr("fill","none").attr("stroke",C.navy).attr("stroke-width",2.4).attr("d",d3.line().x(d=>x(d.p)).y(d=>y(d.v)));
  sv.selectAll("circle").data(ser).join("circle").attr("cx",d=>x(d.p)).attr("cy",d=>y(d.v)).attr("r",d=>d.p===per?6:3.5)
    .attr("fill",d=>SC[status(k,d.v)]).attr("stroke","#fff").attr("stroke-width",1.5)
    .on("mousemove",(e,d)=>showTip(e,`${d.p}: <b>${fv(d.v)}</b> ${k.u}`)).on("mouseleave",hideTip);
  const rk=units.map(uu=>({u:uu,v:val(uu,k.k)})).filter(d=>d.v!=null).sort((a,b)=>better(k.op,a.v,b.v)?-1:1);
  const mx=d3.max(rk,d=>Math.abs(d.v))||1;
  $("krank").innerHTML=rk.map(d=>{const st=status(k,d.v);return `<div class="row click ${d.u===u?"sel":""}" data-u="${d.u}"><span class="sdot" style="background:${SC[st]}"></span><span class="n">${d.u}</span><span class="bar"><i style="width:${Math.abs(d.v)/mx*100}%;background:${SC[st]}"></i></span><span class="v" style="width:64px">${fv(d.v)}</span></div>`;}).join("");
  $("krank").querySelectorAll(".row").forEach(r=>r.onclick=()=>{S.ksel={k:k.k,u:r.dataset.u};render();});
  if(S.kview==="karte") kpiMap($("kmap"),units,k,val,status,SC,fv);
  const kp=$("kpick"); if(kp) kp.onchange=()=>{S.ksel={k:kp.value,u:S.ksel.u};render();};
}

// =====================================================================  Steuerung
function pageChips(){ if(D.page==="kapa") plantChips(); }
function render(){ hideTip(); ({kapa:pageKapa,bestand:pageBestand,matrix:pageMatrix,sim:pageSim,daten:pageDaten,kpi:pageKpi})[D.page](); }
pageChips(); ticks(D.page!=="daten"); render();
</script></body></html>"""
