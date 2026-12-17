"""Write the self-contained HTML dashboard (docs/index.html)."""
import json

from . import config

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Basketball predictions</title>
<style>
:root{--bg:#f6f5f1;--card:#fff;--ink:#1d1d1b;--mute:#6b6a64;--line:#e4e2da;--acc:#c2410c;--good:#15803d;--bad:#b91c1c;--chip:#ecebe4}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--card:#1f1f1d;--ink:#eceae3;--mute:#9b998f;--line:#33322e;--acc:#fb923c;--good:#4ade80;--bad:#f87171;--chip:#2a2a27}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.4 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
header{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 14px 0}
h1{font-size:18px;margin:0 0 2px}.sub{color:var(--mute);font-size:12px}
nav.tabs{display:flex;gap:18px;margin-top:8px}nav.tabs button{background:none;border:0;padding:8px 0;color:var(--mute);font:inherit;font-weight:600;border-bottom:2px solid transparent;cursor:pointer}
nav.tabs button.on{color:var(--ink);border-color:var(--acc)}
.chips{display:flex;gap:6px;overflow-x:auto;padding:10px 14px;scrollbar-width:none}
.chip{flex:none;border:1px solid var(--line);background:var(--chip);color:var(--ink);border-radius:99px;padding:5px 11px;font:inherit;font-size:13px;cursor:pointer}
.chip.on{background:var(--ink);color:var(--bg);border-color:var(--ink)}
main{padding:0 12px 40px;max-width:760px;margin:0 auto}
.day{margin:16px 2px 6px;font-size:13px;font-weight:700;color:var(--mute);text-transform:uppercase;letter-spacing:.04em}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;margin-bottom:10px}
.meta{display:flex;justify-content:space-between;font-size:12px;color:var(--mute)}
.teams{margin:8px 0 6px}.tr{display:flex;align-items:baseline;gap:8px;padding:2px 0}
.tn{flex:1;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ts{font-variant-numeric:tabular-nums;font-weight:700;width:52px;text-align:right}
.tp{font-variant-numeric:tabular-nums;color:var(--mute);width:44px;text-align:right;font-size:13px}
.fav .tp{color:var(--acc);font-weight:700}
.spread{font-size:13px;color:var(--mute);margin-bottom:6px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th{font-size:11px;color:var(--mute);font-weight:600;text-align:right;padding:4px 3px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
td{padding:5px 3px;border-bottom:1px solid var(--line);text-align:right;font-size:14px}
tr:last-child td{border-bottom:0}
input.ln{width:64px;padding:4px 5px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);font:inherit;font-size:14px;text-align:right}
input.ln.book{border-color:var(--acc)}
.odds{display:block;font-size:10px;color:var(--mute)}
.hi{color:var(--good);font-weight:700}.edge{font-size:10px;display:block}
.pos{color:var(--good)}.neg{color:var(--bad)}
.alert{background:#fff4dc;border:1px solid #e0a63a;color:#7a4b00;border-radius:8px;padding:6px 8px;font-size:12px;margin:6px 0}
.badge{display:inline-block;font-size:10px;padding:1px 5px;border-radius:6px;background:#e3f5ea;color:#1d7a46;margin-left:4px;font-weight:600}
.mv{font-size:10px;display:block}.mv.big{color:#b7791f;font-weight:700}
details{margin-top:8px}summary{cursor:pointer;font-size:13px;color:var(--acc);font-weight:600}
.sm{font-size:12px}.sm td,.sm th{font-size:12px;padding:3px}
.mute{color:var(--mute)}.note{font-size:12px;color:var(--mute);margin:6px 2px}
.w{color:var(--good);font-weight:700}.l{color:var(--bad);font-weight:700}
.empty{padding:40px 10px;text-align:center;color:var(--mute)}
h2{font-size:15px;margin:18px 2px 8px}
.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:10px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px}
.kpi b{display:block;font-size:20px;font-variant-numeric:tabular-nums}.kpi span{font-size:11px;color:var(--mute)}
.hide{display:none}
.dates{display:flex;overflow-x:auto;scrollbar-width:none;margin:0 -14px;padding:0 6px;border-top:1px solid var(--line)}
.dates::-webkit-scrollbar{display:none}
.dt{flex:none;min-width:64px;background:none;border:0;border-bottom:3px solid transparent;color:var(--mute);font:inherit;padding:8px 6px 6px;cursor:pointer;text-align:center;line-height:1.25}
.dt b{display:block;font-size:12px;letter-spacing:.04em}.dt span{display:block;font-size:13px;font-weight:600}.dt i{display:block;font-style:normal;font-size:10px}
.dt.past b{opacity:.75}
.dt.on{color:var(--acc);border-bottom-color:var(--acc)}
.pick{flex:none;display:flex;align-items:center;padding:0 8px}
.pick input{font:inherit;font-size:12px;padding:4px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink);width:118px}
.sect{font-size:12px;font-weight:700;letter-spacing:.06em;color:var(--acc);margin:16px 2px 4px;text-transform:uppercase}
.comps{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.comp{display:flex;align-items:center;gap:12px;padding:11px 12px;border-bottom:1px solid var(--line);cursor:pointer}
.comp:last-child{border-bottom:0}.comp:hover{background:var(--chip)}
.flag{flex:none;width:30px;height:20px;border-radius:3px;overflow:hidden;display:flex;align-items:center;justify-content:center;font-size:10px;font-weight:700;background:var(--chip);color:var(--mute)}
.flag img{width:100%;height:100%;object-fit:cover}
.cn{flex:1;min-width:0}.cn b{display:block;font-size:15px}.cn small{display:block;font-size:11px;color:var(--mute);text-transform:uppercase;letter-spacing:.05em}
.cc{font-weight:700;font-variant-numeric:tabular-nums}
.star{background:none;border:0;font-size:18px;color:var(--mute);cursor:pointer;padding:0 2px}.star.on{color:#eab308}
.back{display:flex;align-items:center;gap:10px;margin:12px 0 8px}
.back button{background:var(--chip);border:1px solid var(--line);color:var(--ink);border-radius:99px;padding:5px 12px;font:inherit;font-size:13px;cursor:pointer}
.chev{width:14px;color:var(--mute);font-size:12px}.comp.open{background:var(--chip)}
.inl{padding:10px 8px 2px;background:var(--bg);border-bottom:1px solid var(--line)}
.inl .card{margin-bottom:8px}
h4{font-size:13px;margin:14px 0 4px}.morebody input.ln{width:58px}
.lghead{display:flex;align-items:center;gap:10px;margin:6px 2px 10px}.lghead b{font-size:17px}
</style></head><body>
<header><h1>Basketball predictions</h1><div class="sub" id="gen"></div>
<nav class="tabs"><button data-t="games" class="on">Games</button><button data-t="acc">Accuracy</button><button data-t="lg">Leagues</button><button data-t="best">Best picks</button></nav>
<div class="dates" id="dates"></div></header>
<main>
<section id="games"></section>
<section id="acc" class="hide"></section>
<section id="lg" class="hide"></section>
<section id="best" class="hide"></section>
</main>
<script>
const D = __DATA__;
const MK = ["FT","H1","H2","Q1","Q2","Q3","Q4"];
const ML = {FT:"Full game",H1:"1st half",H2:"2nd half",Q1:"Q1",Q2:"Q2",Q3:"Q3",Q4:"Q4"};
let league = "ALL";
const store = {get(k){try{return localStorage.getItem(k)}catch(e){return null}},set(k,v){try{v===""?localStorage.removeItem(k):localStorage.setItem(k,v)}catch(e){}}};
function erf(x){const s=Math.sign(x);x=Math.abs(x);const t=1/(1+0.3275911*x);const y=1-(((((1.061405429*t-1.453152027)*t)+1.421413741)*t-0.284496736)*t+0.254829592)*t*Math.exp(-x*x);return s*y}
const cdf = z => 0.5*(1+erf(z/Math.SQRT2));
const pOver = (m,sd,l) => 1-cdf((l-m)/sd);
const f1 = x => x==null?"–":(+x).toFixed(1);
const esc = s => String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
document.getElementById("gen").textContent = (D.demo?"DEMO with made-up teams · ":"") + "Updated " + new Date(D.generated).toLocaleString() + " · " + D.games.length + " upcoming games";

const pad=n=>String(n).padStart(2,"0");
const dkey=d=>`${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`;
D.games.forEach(g=>g.day=dkey(new Date(g.date)));
const PAST=(D.past||[]);PAST.forEach(g=>g.day=dkey(new Date(g.date)));
const META=D.meta||{};
const meta=c=>META[c]||{name:(D.games.find(g=>g.league===c)||{}).league_label||c,region:"",flag:""};
const todayKey=dkey(new Date());
let day=todayKey;
let favs=new Set(JSON.parse(store.get("favs")||"[]"));

function flagHtml(f){
  if(!f) return `<span class="flag"></span>`;
  return `<span class="flag"><img alt="" src="https://flagcdn.com/w40/${f}.png" onerror="this.parentNode.textContent='${f.toUpperCase()}'"></span>`;
}

function dates(){
  const el=document.getElementById("dates");
  const start=new Date(); start.setHours(12,0,0,0);
  const last=D.games.length?D.games[D.games.length-1].day:todayKey;
  const PD=D.past_days||0, days=[];
  for(let i=-PD;i<14;i++){const d=new Date(start);d.setDate(start.getDate()+i);const k=dkey(d);days.push([k,d,i]);if(i>=6&&k>=last)break}
  const wd=["SU","MO","TU","WE","TH","FR","SA"];
  el.innerHTML=days.map(([k,d,i])=>{
    const n=i<0?PAST.filter(g=>g.day===k).length:D.games.filter(g=>g.day===k).length;
    const lab=i===0?"TODAY":i===1?"TMRW":i===-1?"YDAY":wd[d.getDay()];
    return `<button class="dt${k===day?" on":""}${i<0?" past":""}" data-d="${k}"><b>${lab}</b><span>${pad(d.getDate())}.${pad(d.getMonth()+1)}.</span><i>${n} ${i<0?"results":"games"}</i></button>`;
  }).join("")+`<label class="pick"><input type="date" id="pick" value="${day}" min="${days[0][0]}" max="${days[days.length-1][0]}" title="Pick a date"></label>`;
  el.querySelectorAll(".dt").forEach(b=>b.onclick=()=>{day=b.dataset.d;dates();games();best();window.scrollTo(0,0)});
  document.getElementById("pick").onchange=e=>{if(e.target.value){day=e.target.value;dates();games();best()}};
  const on=el.querySelector(".dt.on"); if(on) on.scrollIntoView({inline:"center",block:"nearest"});
}

function dayLabel(k){
  const [y,m,d]=k.split("-").map(Number); const dt=new Date(y,m-1,d);
  const s=dt.toLocaleDateString([], {weekday:"long",day:"numeric",month:"long"});
  return k===todayKey?"Today · "+s:s;
}

const MINEV=(D.settings||{}).min_ev||0.03;
function fairOver(book){
  if(book.fair!=null) return book.fair;
  const io=1/book.over, iu=1/book.under; return io/(io+iu);
}
function proven(league,mk){
  const P=(D.accuracy||{}).profit; if(!P) return false;
  return !!(((P.by_market||{})[mk]||{}).proven || ((P.by_league||{})[league]||{}).proven);
}
function moveTxt(book){
  if(!book||book.move==null||book.move===0) return "";
  return `<span class="mv${book.alert?" big":""}">${book.alert?"⚠️ ":""}${book.move>0?"↑":"↓"}${Math.abs(book.move)} since ${book.open}</span>`;
}
function mkRow(g,mk){
  const book=g.lines[mk];
  const key=`ln_${g.id}_${mk}`, manual=store.get(key);
  // your own line uses the pure model; a bookmaker line uses the model blended with the market
  const mean=(manual!==null&&g.raw&&g.raw[mk]!=null)?g.raw[mk]:g.means[mk], sd=g.sds[mk];
  const line = manual!==null ? parseFloat(manual) : (book?book.line:null);
  let o="–",u="–",edge="";
  if(line!=null && !isNaN(line)){
    const po=pOver(mean,sd,line), pu=1-po;
    o=`<span class="${po>=.55?"hi":""}">${Math.round(po*100)}%</span>`;
    u=`<span class="${pu>=.55?"hi":""}">${Math.round(pu*100)}%</span>`;
    if(book && manual===null && book.over && book.under){
      const evo=po*book.over-1, evu=pu*book.under-1;
      const tag=ev=>`<span class="edge ${ev>=MINEV?"pos":ev<0?"neg":""}">EV ${ev>0?"+":""}${Math.round(ev*100)}%${ev>=MINEV?" ✓":""}</span>`;
      o+=tag(evo); u+=tag(evu);
    }
  }
  const val = manual!==null?manual:(book?book.line:"");
  const odds = book && manual===null ? `<span class="odds" title="Best over: ${esc(book.book_over||book.book||"")} · best under: ${esc(book.book_under||book.book||"")}">${book.over}/${book.under}${book.nbooks>1?` · ${book.nbooks} books`:""}</span>${moveTxt(book)}`:(manual!==null?`<span class="odds">your line</span>`:"");
  return `<tr><td>${ML[mk]}</td><td>${f1(mean)}</td><td><input class="ln${book&&manual===null?" book":""}" inputmode="decimal" data-k="${key}" data-g="${g.id}" value="${val}" placeholder="${(Math.round(mean*2)/2).toFixed(1)}">${odds}</td><td>${o}</td><td>${u}</td></tr>`;
}


// ------------------------------------------------------------ extra markets (simulation)
const SIMN=6000, simCache={}, openMore=new Set();
function rng(seed){let a=seed>>>0;return()=>{a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
function simulate(g){
  if(simCache[g.id]) return simCache[g.id];
  const S=g.sim, R=rng((Number(g.id)%2147483647)||7), idx=g.halves?[1,3]:[0,1,2,3];
  const s=S.s, r=S.r, a1=Math.sqrt(Math.max(0,1+r)/2), a2=Math.sqrt(Math.max(0,1-r)/2);
  const gauss=()=>{let u=0;while(u===0)u=R();return Math.sqrt(-2*Math.log(u))*Math.cos(2*Math.PI*R())};
  const H=new Int16Array(SIMN*5), A=new Int16Array(SIMN*5), OT=new Uint8Array(SIMN);
  for(let n=0;n<SIMN;n++){
    let th=0,ta=0;
    for(const k of idx){
      const u=gauss(),v=gauss();
      const hp=Math.max(0,Math.round(S.h[k]+s*(a1*u+a2*v))), ap=Math.max(0,Math.round(S.a[k]+s*(a1*u-a2*v)));
      H[n*5+k]=hp;A[n*5+k]=ap;th+=hp;ta+=ap;
    }
    let oh=0,oa=0,c=0;
    while(th+oh===ta+oa&&c<6){
      const u=gauss(),v=gauss(),so=s*0.7;
      oh+=Math.max(0,Math.round(S.ot+so*(a1*u+a2*v)));oa+=Math.max(0,Math.round(S.ot+so*(a1*u-a2*v)));c++;
      if(th+oh===ta+oa&&c>=6){oh+=1}
    }
    H[n*5+4]=oh;A[n*5+4]=oa;OT[n]=c>0?1:0;
  }
  const P=g.halves?{FT:[0,1,2,3,4],H1:[0,1],H2:[2,3,4]}:{FT:[0,1,2,3,4],H1:[0,1],H2:[2,3,4],Q1:[0],Q2:[1],Q3:[2],Q4:[3]};
  const per={};
  for(const [key,ks] of Object.entries(P)){
    const h=new Int16Array(SIMN),a=new Int16Array(SIMN);
    for(let n=0;n<SIMN;n++){let x=0,y=0;for(const k of ks){x+=H[n*5+k];y+=A[n*5+k]}h[n]=x;a[n]=y}
    per[key]={h,a};
  }
  return simCache[g.id]={H,A,OT,per};
}
const pct=x=>Math.round(x*100)+"%";
const mean=arr=>{let t=0;for(const v of arr)t+=v;return t/arr.length};
function frac(n,f){let c=0;for(let i=0;i<n;i++)if(f(i))c++;return c/n}
function lineInput(key,gid,ph){const v=store.get(key);return `<input class="ln" inputmode="decimal" data-k="${key}" data-g="${gid}" value="${v===null?"":v}" placeholder="${ph}">`}
function ouCells(arr,line){
  if(line===null||line===""||isNaN(parseFloat(line))) return `<td class="mute">–</td><td class="mute">–</td>`;
  const L=parseFloat(line),o=frac(arr.length,i=>arr[i]>L),u=frac(arr.length,i=>arr[i]<L);
  return `<td class="${o>=.55?"hi":""}">${pct(o)}</td><td class="${u>=.55?"hi":""}">${pct(u)}</td>`;
}
function moreHtml(g){
  if(!g.sim) return `<p class="note">Not available for this game.</p>`;
  const sim=simulate(g), keys=Object.keys(sim.per), id=g.id;
  const team=(side,name)=>`<h4>${esc(name)} points</h4><table class="sm"><tr><th>Period</th><th>Pred</th><th>Line</th><th>Over</th><th>Under</th></tr>`+
    keys.map(k=>{const arr=sim.per[k][side],m=mean(arr),key=`tt_${id}_${side}_${k}`;
      return `<tr><td>${ML[k]}</td><td>${f1(m)}</td><td>${lineInput(key,id,(Math.floor(m)+0.5).toFixed(1))}</td>${ouCells(arr,store.get(key))}</tr>`}).join("")+`</table>`;
  let html=`<p class="note">These come from simulating the game ${SIMN.toLocaleString()} times using each team's expected points per quarter. Type a line in any box to get the over/under or handicap chance.</p>`;
  html+=team("h",g.home)+team("a",g.away);
  // period winners
  html+=`<h4>Who wins each period</h4><table class="sm"><tr><th>Period</th><th>${esc(short(g.home))}</th><th>Draw</th><th>${esc(short(g.away))}</th><th>Margin</th></tr>`+
    keys.map(k=>{const {h,a}=sim.per[k],n=h.length,ph=frac(n,i=>h[i]>a[i]),pa=frac(n,i=>a[i]>h[i]),pd=1-ph-pa;let md=0;for(let i=0;i<n;i++)md+=h[i]-a[i];md/=n;
      return `<tr><td>${ML[k]}</td><td class="${ph>=.55?"hi":""}">${pct(ph)}</td><td>${k==="FT"?"–":pct(pd)}</td><td class="${pa>=.55?"hi":""}">${pct(pa)}</td><td>${md>=0?"+":""}${f1(md)}</td></tr>`}).join("")+`</table>`;
  // handicaps
  html+=`<h4>Handicap (enter ${esc(short(g.home))}'s line, e.g. -4.5)</h4><table class="sm"><tr><th>Period</th><th>Line</th><th>${esc(short(g.home))} covers</th><th>${esc(short(g.away))} covers</th></tr>`+
    keys.map(k=>{const {h,a}=sim.per[k],n=h.length,key=`hc_${id}_${k}`,v=store.get(key);let md=0;for(let i=0;i<n;i++)md+=h[i]-a[i];md/=n;
      let c1="–",c2="–";if(v!==null&&v!==""&&!isNaN(parseFloat(v))){const L=parseFloat(v),x=frac(n,i=>h[i]-a[i]+L>0),y=frac(n,i=>h[i]-a[i]+L<0);c1=`<span class="${x>=.55?"hi":""}">${pct(x)}</span>`;c2=`<span class="${y>=.55?"hi":""}">${pct(y)}</span>`}
      return `<tr><td>${ML[k]}</td><td>${lineInput(key,id,(-(Math.round(md*2)/2)).toFixed(1))}</td><td>${c1}</td><td>${c2}</td></tr>`}).join("")+`</table>`;
  // HT/FT
  const H1=sim.per.H1, F=sim.per.FT, n=SIMN, res=(x,y)=>x>y?"H":x<y?"A":"D";
  const cnt={};for(let i=0;i<n;i++){const k=res(H1.h[i],H1.a[i])+"/"+res(F.h[i],F.a[i]);cnt[k]=(cnt[k]||0)+1}
  const lab={H:short(g.home),D:"Draw",A:short(g.away)};
  html+=`<h4>Half-time / full-time</h4><table class="sm"><tr><th>Half-time</th><th>Full-time</th><th>Chance</th></tr>`+
    ["H","D","A"].flatMap(x=>["H","A"].map(y=>`<tr><td style="text-align:left">${esc(lab[x])}</td><td style="text-align:left">${esc(lab[y])}</td><td>${pct((cnt[x+"/"+y]||0)/n)}</td></tr>`)).join("")+`</table>`;
  // margin bands
  const bands=[[1,5],[6,10],[11,15],[16,20],[21,999]];
  html+=`<h4>Winning margin</h4><table class="sm"><tr><th>Margin</th><th>${esc(short(g.home))}</th><th>${esc(short(g.away))}</th></tr>`+
    bands.map(([lo,hi])=>`<tr><td>${hi>100?lo+"+":lo+"–"+hi}</td><td>${pct(frac(n,i=>{const d=F.h[i]-F.a[i];return d>=lo&&d<=hi}))}</td><td>${pct(frac(n,i=>{const d=F.a[i]-F.h[i];return d>=lo&&d<=hi}))}</td></tr>`).join("")+`</table>`;
  // extras
  let ex=`<tr><td style="text-align:left">Goes to overtime</td><td>${pct(mean(sim.OT))}</td></tr>`;
  const tot=i=>F.h[i]+F.a[i];
  ex+=`<tr><td style="text-align:left">Total points odd</td><td>${pct(frac(n,i=>tot(i)%2===1))}</td></tr><tr><td style="text-align:left">Total points even</td><td>${pct(frac(n,i=>tot(i)%2===0))}</td></tr>`;
  if(!g.halves){
    const hs=[0,0,0,0];
    for(let i=0;i<n;i++){const q=[0,1,2,3].map(k=>sim.H[i*5+k]+sim.A[i*5+k]),mx=Math.max(...q),w=q.filter(v=>v===mx).length;q.forEach((v,k)=>{if(v===mx)hs[k]+=1/w})}
    ex+=hs.map((v,k)=>`<tr><td style="text-align:left">Highest-scoring quarter: Q${k+1}</td><td>${pct(v/n)}</td></tr>`).join("");
  }
  html+=`<h4>Other markets</h4><table class="sm">${ex}</table>`;
  // race to X
  const rk=`race_${id}`, X=parseFloat(store.get(rk))||20;
  const order=g.halves?[1,3,4]:[0,1,2,3,4];
  const tReach=(arrIdx,i)=>{let cum=0;for(let j=0;j<order.length;j++){const k=order[j],q=arrIdx[i*5+k];if(cum+q>=X)return j+(q?(X-cum)/q:0);cum+=q}return 99};
  let rh=0,ra=0,rn=0;for(let i=0;i<n;i++){const th=tReach(sim.H,i),ta=tReach(sim.A,i);if(th===99&&ta===99)rn++;else if(th<ta)rh++;else if(ta<th)ra++;else{rh+=.5;ra+=.5}}
  html+=`<h4>Race to ${X} points ${lineInput(rk,id,"20")}</h4><table class="sm"><tr><td style="text-align:left">${esc(g.home)} first</td><td>${pct(rh/n)}</td></tr><tr><td style="text-align:left">${esc(g.away)} first</td><td>${pct(ra/n)}</td></tr>${rn?`<tr><td style="text-align:left">Neither reaches ${X}</td><td>${pct(rn/n)}</td></tr>`:""}</table>
  <p class="note">Race to X assumes points come at an even pace within each quarter, so treat it as a rough guide.</p>`;
  return html;
}
const short=n=>{const w=String(n).split(" ");return w.length>1&&n.length>14?w[w.length-1]:n};
document.addEventListener("toggle",e=>{
  const d=e.target; if(!d.classList||!d.classList.contains("more")) return;
  const id=d.dataset.g;
  if(d.open){openMore.add(id);const b=d.querySelector(".morebody");if(b&&!b.innerHTML){const g=D.games.find(x=>String(x.id)===id);b.innerHTML=moreHtml(g)}}
  else openMore.delete(id);
},true);

function b2bTxt(g){
  const b=g.b2b||{}; const t=[]; if(b.home) t.push(g.home); if(b.away) t.push(g.away);
  return t.length?` · <b>${t.map(esc).join(" & ")} played yesterday</b>`:"";
}
function alertHtml(g){
  if(!g.alerts||!g.alerts.length) return "";
  const order=["FT","H1","H2","Q1","Q2","Q3","Q4"], al=[...g.alerts].sort((a,b)=>order.indexOf(a.mk)-order.indexOf(b.mk));
  const shown=al.slice(0,2).map(a=>`${ML[a.mk]} ${a.from} → ${a.to}`).join(", ")+(al.length>2?` +${al.length-2} more`:"");
  return `<div class="alert">⚠️ Line moved: ${shown}. Likely team news. Check before betting.</div>`;
}
function card(g){
  const t=new Date(g.date);
  if(g.nodata) return `<div class="card"><div class="meta"><span>${esc(g.league_label)}</span><span>${t.toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}</span></div>
   <div class="teams"><div class="tr"><span class="tn">${esc(g.home)}</span></div><div class="tr"><span class="tn">${esc(g.away)}</span></div></div>
   <p class="note">Not enough past results for these teams yet, so there's no prediction for this game.</p></div>`;
  const wh=g.win_home, wa=100-wh, m=g.means;
  const fav = m.margin>=0 ? g.home : g.away;
  const h2hRows = g.h2h.length ? g.h2h.map(x=>`<tr><td>${x.date}<br><span class="mute">${esc(x.comp)}</span></td><td style="text-align:left">${esc(x.home)} ${x.hs}–${x.as} ${esc(x.away)}</td><td>${x.total}</td><td>${x.h1}</td><td>${x.h2}</td></tr>`).join("") : `<tr><td colspan="5" class="mute">No meetings in the data</td></tr>`;
  const h2hAvg = g.h2h.length ? `Avg total ${f1(g.h2h.reduce((a,x)=>a+x.total,0)/g.h2h.length)} · avg 1st half ${f1(g.h2h.reduce((a,x)=>a+x.h1,0)/g.h2h.length)}` : "";
  const form = (arr,name)=>`<b>${esc(name)}</b> `+(arr.length?arr.map(x=>`<span class="${x.res==="W"?"w":"l"}">${x.res}</span>`).join(" "):"<span class='mute'>no games yet</span>")+
     `<table class="sm"><tr><th>Date</th><th style="text-align:left">Opponent</th><th>Score</th><th>Total</th></tr>`+arr.map(x=>`<tr><td>${x.date}</td><td style="text-align:left">${x.venue==="H"?"vs":"@"} ${esc(x.opp)}</td><td>${x.pf}–${x.pa}</td><td>${x.total}</td></tr>`).join("")+`</table>`;
  return `<div class="card">
   <div class="meta"><span>${esc(g.league_label)}</span><span>${t.toLocaleDateString([], {weekday:"short"})} ${t.toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}</span></div>
   <div class="teams">
    <div class="tr ${wh>=50?"fav":""}"><span class="tn">${esc(g.home)}</span><span class="ts">${f1(m.home)}</span><span class="tp">${Math.round(wh)}%</span></div>
    <div class="tr ${wa>50?"fav":""}"><span class="tn">${esc(g.away)}</span><span class="ts">${f1(m.away)}</span><span class="tp">${Math.round(wa)}%</span></div>
   </div>
   <div class="spread">Spread: ${esc(fav)} −${f1(Math.abs(m.margin))} · Total ${f1(m.FT)}${g.h2h_adj_n?` · adjusted for ${g.h2h_adj_n} H2H`:""}${g.known?"":" · <b>new team, low confidence</b>"}${b2bTxt(g)}</div>
   ${alertHtml(g)}
   <table><tr><th>Market</th><th>Model</th><th>Line</th><th>Over</th><th>Under</th></tr>${(g.halves?["FT","H1","H2"]:MK).map(k=>mkRow(g,k)).join("")}</table>${g.halves?`<p class="note">This league plays two halves, so there are no quarter markets.</p>`:""}
   ${g.sim?`<details class="more" data-g="${g.id}" ${openMore.has(String(g.id))?"open":""}><summary>More markets: team points, period winners, handicaps, HT/FT, margins, overtime…</summary><div class="morebody">${openMore.has(String(g.id))?moreHtml(g):""}</div></details>`:""}
   <details><summary>Head-to-head (${g.h2h.length})</summary><p class="note">${h2hAvg}</p><table class="sm"><tr><th>Date</th><th style="text-align:left">Result</th><th>Tot</th><th>1H</th><th>2H</th></tr>${h2hRows}</table></details>
   <details><summary>Recent form this season</summary><div class="note">${form(g.form_home,g.home)}</div><div class="note">${form(g.form_away,g.away)}</div></details>
  </div>`;
}

let openL=new Set();
function compRow(c,n,list){
  const m=meta(c), op=openL.has(c);
  let html=`<div class="comp${op?" open":""}" data-l="${c}">${flagHtml(m.flag)}<div class="cn"><b>${esc(m.name)}</b><small>${esc(m.region)}</small></div><span class="cc">${n}</span><button class="star${favs.has(c)?" on":""}" data-s="${c}" title="Favourite">${favs.has(c)?"★":"☆"}</button><span class="chev">${op?"▾":"▸"}</span></div>`;
  if(op) html+=`<div class="inl">${list.filter(g=>g.league===c).map(g=>`<div data-card="${g.id}">${card(g)}</div>`).join("")}</div>`;
  return html;
}


// ------------------------------------------------------------ past days: predictions vs results
function pastPick(p,mk){
  const ln=(p.lines||{})[mk]; if(!ln) return null;
  const sd=(p.sd||{})[mk]||10, po=pOver(p.pm[mk],sd,ln.line), a=p.act[mk];
  const side=po>=0.5?"Over":"Under";
  const res=a===ln.line?"push":((side==="Over")===(a>ln.line)?"win":"loss");
  return {line:ln.line,side,res,conf:Math.max(po,1-po)};
}
function pastCard(p){
  const t=new Date(p.date), pm=p.pm, a=p.act;
  const predH=pm.margin>=0, actH=a.hs>a.as, ok=predH===actH;
  const mks=p.halves?["FT","H1","H2"]:MK;
  const rows=mks.map(mk=>{
    const pk=pastPick(p,mk), miss=a[mk]-pm[mk];
    const res=pk?(pk.res==="win"?'<span class="w">✓</span>':pk.res==="loss"?'<span class="l">✗</span>':"push"):`<span class="${Math.abs(miss)<=(mk==="FT"?10:mk[0]==="H"?6:4)?"w":"mute"}">${miss>0?"+":""}${f1(miss)}</span>`;
    return `<tr><td>${ML[mk]}</td><td>${f1(pm[mk])}</td><td><b>${a[mk]}</b></td><td>${pk?pk.line+" "+pk.side:"–"}</td><td>${res}</td></tr>`}).join("");
  return `<div class="card">
   <div class="meta"><span>${esc(p.league_label)}</span><span>${t.toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})} · ${p.src==="live"?"live prediction":"replayed"}</span></div>
   <table class="sm" style="margin:6px 0"><tr><th style="text-align:left">Team</th><th>Predicted</th><th>Final</th></tr>
    <tr><td style="text-align:left;font-weight:600">${esc(p.home)}</td><td>${f1(pm.home)}</td><td><b>${a.hs}</b></td></tr>
    <tr><td style="text-align:left;font-weight:600">${esc(p.away)}</td><td>${f1(pm.away)}</td><td><b>${a.as}</b></td></tr></table>
   <div class="spread">Winner: ${ok?'<span class="w">✓ called correctly</span>':'<span class="l">✗ missed</span>'} · predicted ${esc(predH?p.home:p.away)}</div>
   <table class="sm"><tr><th>Market</th><th>Pred</th><th>Actual</th><th>Book line / pick</th><th>Result</th></tr>${rows}</table>
   ${p.bets&&p.bets.length?`<div class="note"><b>Value picks:</b> ${p.bets.map(b=>`${ML[b.mk]} ${b.side==="over"?"Over":"Under"} ${b.line} @ ${b.odd} → <span class="${b.pl>0?"w":b.pl<0?"l":"mute"}">${b.pl>0?"+":""}${b.pl.toFixed(2)}u</span>${b.clv!=null?` <span class="mute">(CLV ${b.clv>0?"+":""}${b.clv}%)</span>`:""}`).join(" · ")}</div>`:""}
  </div>`;
}
function daySummary(list){
  if(!list.length) return "";
  const n=list.length, w=list.filter(p=>(p.pm.margin>=0)===(p.act.hs>p.act.as)).length;
  const miss=list.reduce((t,p)=>t+Math.abs(p.act.FT-p.pm.FT),0)/n;
  const within=list.filter(p=>Math.abs(p.act.FT-p.pm.FT)<=10).length;
  let ouW=0,ouN=0;
  for(const p of list) for(const mk of MK){const pk=pastPick(p,mk);if(pk&&pk.res!=="push"){ouN++;if(pk.res==="win")ouW++}}
  return `<div class="kpis"><div class="kpi"><b>${Math.round(100*w/n)}%</b><span>winners right (${w}/${n})</span></div>
   <div class="kpi"><b>${f1(miss)}</b><span>avg total miss (pts)</span></div>
   <div class="kpi"><b>${ouN?Math.round(100*ouW/ouN)+"%":"–"}</b><span>${ouN?`O/U vs book (${ouW}/${ouN})`:"O/U vs book: no lines yet"}</span></div>
   ${(()=>{const bs=list.flatMap(p=>p.bets||[]);if(!bs.length)return"";const pl=bs.reduce((t,b)=>t+b.pl,0);return `<div class="kpi"><b class="${pl>0?"pos":pl<0?"neg":""}">${pl>0?"+":""}${pl.toFixed(2)}u</b><span>value picks P/L (${bs.length} bets, £1 each)</span></div>`})()}</div>
   <p class="note">${Math.round(100*within/n)}% of full-game totals landed within 10 points of the prediction. "Live" games were predicted before tip-off by your daily run. "Replayed" games are from before you started; the model was rerun using only results available before each game (no bookmaker lines saved for those).</p>`;
}
function pastView(el){
  const list=PAST.filter(g=>g.day===day);
  const counts={};list.forEach(g=>counts[g.league]=(counts[g.league]||0)+1);
  const codes=Object.keys(counts).sort((a,b)=>(meta(a).region+meta(a).name).localeCompare(meta(b).region+meta(b).name));
  const allOpen=codes.length&&codes.every(c=>openL.has(c));
  let html=`<div class="sect" style="color:var(--mute)">${dayLabel(day)} · results</div>`;
  if(!list.length){el.innerHTML=html+`<div class="empty">No checked predictions for this day.</div>`;return}
  html+=daySummary(list);
  html+=`<div class="comps"><div class="comp" data-all="1"><span class="flag">☰</span><div class="cn"><b>All results</b><small>${allOpen?"Tap to close all":"Tap to open all"}</small></div><span class="cc">${list.length}</span><span class="chev">${allOpen?"▾":"▸"}</span></div></div>`;
  html+=`<div class="sect">Competitions</div><div class="comps">`+codes.map(c=>{
    const m=meta(c),op=openL.has(c),sub=list.filter(g=>g.league===c),w=sub.filter(p=>(p.pm.margin>=0)===(p.act.hs>p.act.as)).length;
    return `<div class="comp${op?" open":""}" data-l="${c}">${flagHtml(m.flag)}<div class="cn"><b>${esc(m.name)}</b><small>${esc(m.region)} · winners ${w}/${sub.length}</small></div><span class="cc">${sub.length}</span><span class="chev">${op?"▾":"▸"}</span></div>`+
      (op?`<div class="inl">${sub.map(pastCard).join("")}</div>`:"")}).join("")+`</div>`;
  el.innerHTML=html;
  el.querySelectorAll(".comp[data-l]").forEach(r=>r.onclick=()=>{const c=r.dataset.l;openL.has(c)?openL.delete(c):openL.add(c);games()});
  const all=el.querySelector(".comp[data-all]");
  if(all) all.onclick=()=>{if(allOpen)codes.forEach(c=>openL.delete(c));else codes.forEach(c=>openL.add(c));games()};
}

function games(){
  const el=document.getElementById("games");
  const y=window.scrollY;
  if(day<todayKey){pastView(el);window.scrollTo(0,y);return}
  const list=D.games.filter(g=>g.day===day);
  const counts={};
  list.forEach(g=>counts[g.league]=(counts[g.league]||0)+1);
  const codes=Object.keys(counts).sort((a,b)=>(meta(a).region+meta(a).name).localeCompare(meta(b).region+meta(b).name));
  const fav=codes.filter(c=>favs.has(c)), rest=codes.filter(c=>!favs.has(c));
  const allOpen=codes.length&&codes.every(c=>openL.has(c));
  let html=`<div class="sect" style="color:var(--mute)">${dayLabel(day)}</div>`;
  if(!list.length){
    html+=`<div class="empty">No games predicted for this day.<br>The model looks ${D.days_ahead||7} days ahead.</div>`;
  } else {
    html+=`<div class="comps"><div class="comp" data-all="1"><span class="flag">☰</span><div class="cn"><b>All games</b><small>${allOpen?"Tap to close all":"Tap to open all"}</small></div><span class="cc">${list.length}</span><span class="chev">${allOpen?"▾":"▸"}</span></div></div>`;
    if(fav.length) html+=`<div class="sect">Favourite competitions</div><div class="comps">${fav.map(c=>compRow(c,counts[c],list)).join("")}</div>`;
    html+=`<div class="sect">Competitions [A–Z]</div><div class="comps">${rest.map(c=>compRow(c,counts[c],list)).join("")||'<div class="comp"><span class="mute">All competitions today are in your favourites.</span></div>'}</div>`;
    html+=`<p class="note">Tap a competition to show or hide its games. Tap ☆ to add it to your favourites (saved on this device). Orange boxes hold the bookmaker's line; type your own line to override it. "vs book" compares with the bookmaker's odds after removing their margin.</p>`;
  }
  el.innerHTML=html;
  window.scrollTo(0,y);
  el.querySelectorAll(".comp[data-l]").forEach(r=>r.onclick=e=>{
    if(e.target.closest(".star")) return;
    const c=r.dataset.l; openL.has(c)?openL.delete(c):openL.add(c); games();
  });
  const all=el.querySelector(".comp[data-all]");
  if(all) all.onclick=()=>{ if(allOpen) codes.forEach(c=>openL.delete(c)); else codes.forEach(c=>openL.add(c)); games(); };
  el.querySelectorAll(".star").forEach(b=>b.onclick=()=>{
    const c=b.dataset.s; favs.has(c)?favs.delete(c):favs.add(c);
    store.set("favs",JSON.stringify([...favs])); games(); best();
  });
  el.onchange = e => {
    const inp = e.target;
    if (!inp.classList || !inp.classList.contains("ln")) return;
    store.set(inp.dataset.k, inp.value.trim());
    const g = D.games.find(x => String(x.id) === inp.dataset.g);
    setTimeout(() => {
      const wrap = el.querySelector(`[data-card="${g.id}"]`);
      if (!wrap) return;
      const open = [...wrap.querySelectorAll("details")].map(d => d.open);
      wrap.innerHTML = card(g);
      wrap.querySelectorAll("details").forEach((d, i) => d.open = open[i]);
    }, 0);
  };
}

// ------------------------------------------------------------ best picks
function gamePicks(g){
  const out=[], mks=g.halves?["FT","H1","H2"]:MK;
  for(const mk of mks){
    const manual=store.get(`ln_${g.id}_${mk}`), book=g.lines[mk];
    const line=manual!==null?parseFloat(manual):(book?book.line:null);
    if(line===null||isNaN(line)) continue;
    const mean=(manual!==null&&g.raw&&g.raw[mk]!=null)?g.raw[mk]:g.means[mk];
    const po=pOver(mean,g.sds[mk],line);
    let over=po>=0.5, ev=null, odd=null, bk="", edge=null;
    if(book&&manual===null&&book.over&&book.under){
      const evo=po*book.over-1, evu=(1-po)*book.under-1;
      over=evo>=evu; ev=over?evo:evu; odd=over?book.over:book.under;
      bk=(over?book.book_over:book.book_under)||book.book||"";
      const fo=fairOver(book); edge=over?po-fo:(1-po)-(1-fo);
    }
    const p=over?po:1-po;
    out.push({mk,label:`${ML[mk]} ${over?"Over":"Under"} ${line}`,p,ev,odd,bk,edge,
              value:ev!==null&&ev>=MINEV,alert:!!(book&&book.alert),proven:proven(g.league,mk),
              src:manual!==null?"your line":"book line"});
  }
  // value picks first (highest expected profit), then the strongest of the rest
  out.sort((a,b)=>(b.value-a.value)||((b.ev??-9)-(a.ev??-9))||(b.p-a.p));
  const picks=out.slice(0,2);
  if(picks.length<2){
    const wh=g.win_home/100, home=wh>=0.5;
    picks.push({label:`Winner: ${home?g.home:g.away}`,p:home?wh:1-wh,ev:null,edge:null,odd:null,value:false,src:"no odds for winner"});
  }
  return picks.slice(0,2);
}
function pickScore(picks){const p=picks[0];return (p.value?10:0)+(p.ev??0)+p.p/100}
let openB=new Set();
function pickCard(g,picks){
  const t=new Date(g.date);
  return `<div class="card">
     <div class="meta"><span>${esc(g.league_label)}</span><span>${t.toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}</span></div>
     <div style="font-weight:600;margin:4px 0 6px">${esc(g.home)} <span class="mute">v</span> ${esc(g.away)}</div>
     ${alertHtml(g)}
     <table class="sm">${picks.map((p,i)=>`<tr><td style="text-align:left">${i+1}. ${esc(p.label)}${p.odd?` <span class="mute">@ ${p.odd}${p.bk?" "+esc(p.bk):""}</span>`:""}${p.value?'<span class="badge">VALUE</span>':""}${p.proven?'<span class="badge">PROVEN</span>':""}${p.alert?" ⚠️":""}</td>
       <td class="${p.p>=.55?"hi":""}">${Math.round(p.p*100)}%</td>
       <td>${p.ev!==null?`<span class="${p.ev>=MINEV?"pos":p.ev<0?"neg":""}">EV ${p.ev>0?"+":""}${Math.round(p.ev*100)}%</span>`:`<span class="mute">${p.src}</span>`}</td></tr>`).join("")}</table>
    </div>`;
}
function best(){
  const el=document.getElementById("best");
  const y=window.scrollY;
  if(day<todayKey){el.innerHTML=`<div class="sect" style="color:var(--mute)">${dayLabel(day)}</div><div class="empty">Best picks are for today and upcoming days. For past days, open the Games tab to see how each pick did.</div>`;return}
  const list=D.games.filter(g=>g.day===day&&!g.nodata&&g.means);
  if(!list.length){el.innerHTML=`<div class="sect" style="color:var(--mute)">${dayLabel(day)}</div><div class="empty">No games predicted for this day.</div>`;return}
  const rows=list.map(g=>({g,picks:gamePicks(g)})).sort((a,b)=>pickScore(b.picks)-pickScore(a.picks));
  const nValue=rows.reduce((t,r)=>t+r.picks.filter(p=>p.value).length,0);
  const counts={};rows.forEach(r=>counts[r.g.league]=(counts[r.g.league]||0)+1);
  const codes=Object.keys(counts).sort((a,b)=>(meta(a).region+meta(a).name).localeCompare(meta(b).region+meta(b).name));
  const fav=codes.filter(c=>favs.has(c)), rest=codes.filter(c=>!favs.has(c));
  const allOpen=openB.has("ALL");
  const row=c=>{
    const m=meta(c),op=openB.has(c),sub=rows.filter(r=>r.g.league===c),top=sub[0].picks[0];
    const nv=sub.reduce((t,r)=>t+r.picks.filter(p=>p.value).length,0);
    return `<div class="comp${op?" open":""}" data-b="${c}">${flagHtml(m.flag)}<div class="cn"><b>${esc(m.name)}</b><small>${esc(m.region)} · ${nv?nv+" value pick"+(nv>1?"s":""):"top pick "+Math.round(top.p*100)+"%"}</small></div><span class="cc">${sub.length}</span><button class="star${favs.has(c)?" on":""}" data-s="${c}" title="Favourite">${favs.has(c)?"★":"☆"}</button><span class="chev">${op?"▾":"▸"}</span></div>`+
      (op?`<div class="inl">${sub.map(r=>pickCard(r.g,r.picks)).join("")}</div>`:"");
  };
  let html=`<div class="sect" style="color:var(--mute)">${dayLabel(day)} · best picks</div>`;
  html+=`<div class="comps"><div class="comp${allOpen?" open":""}" data-b="ALL"><span class="flag">☰</span><div class="cn"><b>All games</b><small>${nValue} value picks · best first · tap to ${allOpen?"close":"open"}</small></div><span class="cc">${rows.length}</span><span class="chev">${allOpen?"▾":"▸"}</span></div>${allOpen?`<div class="inl">${rows.map(r=>pickCard(r.g,r.picks)).join("")}</div>`:""}</div>`;
  if(fav.length) html+=`<div class="sect">Favourite competitions</div><div class="comps">${fav.map(row).join("")}</div>`;
  html+=`<div class="sect">Competitions [A–Z]</div><div class="comps">${rest.map(row).join("")||'<div class="comp"><span class="mute">All competitions today are in your favourites.</span></div>'}</div>`;
  html+=`<p class="note">Each game shows its two best picks. Picks are ranked by <b>EV</b> (expected profit per £1 staked at the best price across bookmakers; the bookmaker name is shown). <span class="badge">VALUE</span> means EV is at least ${Math.round(MINEV*100)}%. <span class="badge">PROVEN</span> appears only once that market or league has made a profit over ${(D.settings||{}).proven_n||100}+ tracked picks. ⚠️ means the line has moved a lot, usually team news the model can't see. Games with no lines yet show the predicted winner. These are the model's estimates, not guarantees.</p>`;
  el.innerHTML=html;
  window.scrollTo(0,y);
  el.querySelectorAll(".comp[data-b]").forEach(r=>r.onclick=e=>{
    if(e.target.closest(".star")) return;
    const c=r.dataset.b; openB.has(c)?openB.delete(c):openB.add(c); best();
  });
  el.querySelectorAll(".star").forEach(b=>b.onclick=()=>{
    const c=b.dataset.s; favs.has(c)?favs.delete(c):favs.add(c);
    store.set("favs",JSON.stringify([...favs])); best(); games();
  });
}

function statBlock(s,title,withOU){
  if(!s) return `<h2>${title}</h2><p class="note">Not enough finished games yet.</p>`;
  let rows=MK.filter(k=>s.markets[k]).map(k=>{const m=s.markets[k];return `<tr><td>${ML[k]}</td><td>${f1(m.mae)}</td><td>${m.bias>0?"+":""}${f1(m.bias)}</td>${withOU?`<td>${m.ou_n?m.ou_hit+"%":"–"}</td><td>${m.ou_n||0}</td>`:""}</tr>`}).join("");
  return `<h2>${title}</h2><div class="kpis"><div class="kpi"><b>${s.games}</b><span>games</span></div><div class="kpi"><b>${s.winner_pct}%</b><span>winners right</span></div><div class="kpi"><b>${f1(s.spread_mae)}</b><span>spread error (pts)</span></div></div>
  <div class="card"><table><tr><th>Market</th><th>Avg miss</th><th>Bias</th>${withOU?"<th>O/U right</th><th>n</th>":""}</tr>${rows}</table></div>`;
}

function profitRow(name,r){
  return `<tr><td style="text-align:left">${name}${r.proven?'<span class="badge">PROVEN</span>':""}</td><td>${r.n}</td><td>${r.hit}%</td><td class="${r.pl>0?"pos":r.pl<0?"neg":""}">${r.pl>0?"+":""}${r.pl}u</td><td class="${r.roi>0?"pos":r.roi<0?"neg":""}">${r.roi>0?"+":""}${r.roi}%</td><td>${r.clv==null?"–":(r.clv>0?"+":"")+r.clv+"%"}</td></tr>`;
}
function calibTable(rows,title,what){
  if(!rows||!rows.length) return `<h2>${title}</h2><p class="note">Not enough results yet.</p>`;
  return `<h2>${title}</h2><div class="card"><table class="sm"><tr><th>Model chance</th><th>Games</th><th>Average said</th><th>Actually ${what}</th></tr>${rows.map(r=>{const d=r.hit-r.pred;return `<tr><td>${r.bin}</td><td>${r.n}</td><td>${r.pred}%</td><td class="${Math.abs(d)<=3||r.n<30?"":(d>0?"pos":"neg")}">${r.hit}%</td></tr>`}).join("")}</table></div>`;
}
function profitBlock(A){
  const P=A.profit||{}, all=P.all;
  let h=`<h2>Value picks: profit record</h2>`;
  if(!all){
    h+=`<p class="note">No value picks have finished yet. Each time a game shows a VALUE pick, the run "takes" it at that line and best price (£1 stake, at most 2 per game) and settles it after the game. Results build up from your runs.</p>`;
  } else {
    h+=`<div class="kpis"><div class="kpi"><b class="${all.pl>0?"pos":"neg"}">${all.pl>0?"+":""}${all.pl}u</b><span>profit (${all.n} bets)</span></div>
      <div class="kpi"><b class="${all.roi>0?"pos":"neg"}">${all.roi>0?"+":""}${all.roi}%</b><span>return per bet (ROI)</span></div>
      <div class="kpi"><b>${all.clv==null?"–":(all.clv>0?"+":"")+all.clv+"%"}</b><span>beat closing line${all.clv_beat!=null?` (${all.clv_beat}% of bets)`:""}</span></div></div>
     <div class="card"><table class="sm"><tr><th style="text-align:left">Market</th><th>Bets</th><th>Won</th><th>P/L</th><th>ROI</th><th>CLV</th></tr>${MK.filter(k=>(P.by_market||{})[k]).map(k=>profitRow(ML[k],P.by_market[k])).join("")}</table></div>`;
    const lg=Object.entries(P.by_league||{}).sort((a,b)=>b[1].n-a[1].n).slice(0,25);
    if(lg.length) h+=`<details><summary>By competition (${Object.keys(P.by_league).length})</summary><div class="card"><table class="sm"><tr><th style="text-align:left">Competition</th><th>Bets</th><th>Won</th><th>P/L</th><th>ROI</th><th>CLV</th></tr>${lg.map(([c,r])=>profitRow(esc(meta(c).name),r)).join("")}</table></div></details>`;
  }
  h+=`<p class="note"><b>How to read this.</b> Profit swings a lot by luck, so judge it only after a few hundred bets. <b>CLV</b> (closing line value) is the better early sign: it shows whether the price you got was better than the final price just before tip-off. Beating the closing line regularly is the strongest evidence of a real edge; losing to it means the market knew more than the model.</p>`;
  h+=calibTable(A.calib_ou,"Calibration: over/under picks","won");
  h+=calibTable(A.calib_win,"Calibration: predicted winners (backtest)","won");
  h+=`<p class="note">If the model says 60%, those picks should win about 60% of the time. Green means they won more often than the model said, red means less (overconfident). Bands with under 30 games are mostly luck.</p>`;
  const B=A.blend||{};
  if(Object.keys(B).length) h+=`<details><summary>Model vs market mix</summary><div class="card"><table class="sm"><tr><th style="text-align:left">Market</th><th>Model weight</th><th>Results used</th></tr>${MK.filter(k=>B[k]).map(k=>`<tr><td style="text-align:left">${ML[k]}</td><td>${Math.round(B[k].w*100)}%</td><td>${B[k].n} ${B[k].source==="fitted"?"(learned)":"(default until 100)"}</td></tr>`).join("")}</table></div><p class="note">The prediction shown next to a bookmaker line mixes the model with that line. The market already knows about injuries and rest; the mix is tuned to whichever balance would have predicted past results best.</p></details>`;
  return h;
}
function acc(){
  const A=D.accuracy, el=document.getElementById("acc");
  let html=`<p class="note">"Avg miss" is how many points the predicted total was off by, on average. "Bias" above 0 means games scored more than predicted. "O/U right" is how often the side the model favoured against the bookmaker's line won. Around 52.4% is needed just to break even at typical odds.</p>`;
  html+=profitBlock(A);
  html+=statBlock(A.live,"Live record (real predictions made before each game)",true);
  html+=statBlock(A.backtest,"Backtest (this season, replayed week by week)",false);
  if(A.recent && A.recent.length){
    html+=`<h2>Recent predictions</h2><div class="card"><table class="sm"><tr><th>Game</th><th>Pred</th><th>Actual</th><th>Pred tot</th><th>Act tot</th></tr>`+
    A.recent.map(h=>`<tr><td style="text-align:left">${esc(h.home)} v ${esc(h.away)}</td><td>${Math.round(h.means.home)}–${Math.round(h.means.away)}</td><td>${h.result.hs}–${h.result.as}</td><td>${f1(h.means.FT)}</td><td>${h.result.hs+h.result.as}</td></tr>`).join("")+`</table></div>`;
  }
  el.innerHTML=html;
}

function lg(){
  const el=document.getElementById("lg");
  el.innerHTML=`<div class="card"><table class="sm"><tr><th>League</th><th>Season</th><th>Games</th><th>Avg total</th><th>Home edge</th><th>Total SD</th></tr>`+
   D.leagues.map(l=>`<tr><td>${esc(l.label)}</td><td>${esc(l.season)}</td><td>${l.games_used}</td><td>${f1(l.avg_total)}</td><td>${f1(l.home_edge)}</td><td>${f1(l.sds.FT)}</td></tr>`).join("")+
   `</table></div><p class="note">"Total SD" is the typical spread of real totals around the prediction. About 2 in 3 games land within this many points of the model's total. It is measured from the backtest once a league has 30+ test games; before that a standard value is used.</p>`;
}

document.querySelectorAll("nav.tabs button").forEach(b=>b.onclick=()=>{
  document.querySelectorAll("nav.tabs button").forEach(x=>x.classList.toggle("on",x===b));
  ["games","acc","lg","best"].forEach(id=>document.getElementById(id).classList.toggle("hide",id!==b.dataset.t));
  document.getElementById("dates").classList.toggle("hide",b.dataset.t!=="games"&&b.dataset.t!=="best");
  if(b.dataset.t==="best") best();
});
if(!D.games.some(g=>g.day===todayKey)&&D.games.length) day=D.games[0].day;
dates();games();acc();lg();best();
</script></body></html>"""


def write(payload, path=None):
    path = path or (config.OUTPUT_DIR / "index.html")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    path.write_text(TEMPLATE.replace("__DATA__", data), encoding="utf-8")
    return path
