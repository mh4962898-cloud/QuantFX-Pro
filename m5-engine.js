/* QuantFX Pro M5 research engine. Original implementation, MIT. */
(function(root){
"use strict";
const GRID=[18,25,30].flatMap(adx=>[1,1.5,2].map(stop=>({adx,stop,rr:2})));
function parseCSV(raw){
 const lines=raw.trim().replace(/^\uFEFF/,"").split(/\r?\n/).filter(s=>s.trim());
 const delim=lines[0].includes(";")?";":lines[0].includes("\t")?"\t":",";
 const split=s=>s.split(delim).map(x=>x.trim().replace(/^"|"$/g,""));
 const keys=split(lines.shift()).map(x=>x.toLowerCase().replace(/[<>]/g,""));
 const idx=k=>keys.indexOf(k), ti=keys.findIndex(k=>["timestamp","datetime","date","time","local time","gmt time"].includes(k));
 if(ti<0||["open","high","low","close"].some(k=>idx(k)<0))throw Error("Require timestamp and open,high,low,close columns");
 let last=-Infinity,gaps=0;
 const bars=lines.map((line,i)=>{
  const v=split(line);let ts=v[ti];if(keys[ti]==="date"&&idx("time")>=0)ts+=" "+v[idx("time")];
  let t;if(/^\d{10,13}$/.test(ts))t=Number(ts)*(ts.length===10?1000:1);
  else {ts=ts.replace(/^(\d{4})[./](\d{2})[./](\d{2})/,"$1-$2-$3").replace(/^(\d{2})\.(\d{2})\.(\d{4})/,"$3-$2-$1").replace(" ","T");if(!/(Z|[+-]\d{2}:?\d{2})$/i.test(ts))ts+="Z";t=Date.parse(ts);}
  const [o,h,l,c]=["open","high","low","close"].map(k=>v[idx(k)]===""?NaN:Number(v[idx(k)]));
  if(!Number.isFinite(t)||t<=last||t%300000!==0||![o,h,l,c].every(x=>Number.isFinite(x)&&x>0)||h<Math.max(o,l,c)||l>Math.min(o,h,c))throw Error("Invalid, duplicate, unsorted or non-M5 row "+(i+2));
  if(last!==-Infinity&&t-last>300000)gaps++;last=t;return {t,o,h,l,c};
 });
 if(bars.length<2000)throw Error("At least 2,000 M5 bars required; preferably 1–2 years");
 return {bars,gaps};
}
function features(b){
 let f=b[0].c,s=f,trend=f,atr=b[0].h-b[0].l,plus=0,minus=0,adx=0;
 return b.map((x,i)=>{
 const p=b[Math.max(0,i-1)], up=x.h-p.h,down=p.l-x.l;
 const tr=Math.max(x.h-x.l,Math.abs(x.h-p.c),Math.abs(x.l-p.c));
 f+=(x.c-f)*2/10;s+=(x.c-s)*2/22;trend+=(x.c-trend)*2/201;
 atr+=(tr-atr)/14;plus+=((up>down&&up>0?up:0)-plus)/14;minus+=((down>up&&down>0?down:0)-minus)/14;
 adx+=((plus+minus?100*Math.abs(plus-minus)/(plus+minus):0)-adx)/14;
 return {f,s,trend,atr,adx};
 });
}
function stats(trades,start=10000){
 let equity=start,peak=start,dd=0,g=0,l=0,wins=0,curve=[start];
 for(const t of trades){const pnl=equity*t.r;equity+=pnl;if(pnl>0){wins++;g+=pnl;}else l-=pnl;peak=Math.max(peak,equity);dd=Math.max(dd,(peak-equity)/peak);curve.push(equity);}
 return {trades:trades.length,win:trades.length?100*wins/trades.length:null,pf:l?g/l:g?Infinity:null,ret:100*(equity/start-1),dd:100*dd,curve};
}
function simulate(b,feat,from,to,p,cost){
 let pos=null,pending=null,out=[];
 const friction=cost.spread+2*cost.slippage+cost.commission;
 function close(x,i,reason){const gross=pos.d*(x-pos.entry);const r=(gross-friction)/pos.risk*cost.risk;out.push({entryTime:new Date(b[pos.i].t).toISOString(),exitTime:new Date(b[i].t).toISOString(),side:pos.d===1?"LONG":"SHORT",entry:pos.entry,exit:x,reason,r});pos=null;}
 for(let i=Math.max(201,from);i<to;i++){
 const x=b[i],a=feat[i],z=feat[i-1];
 if(pending&&!pos){const d=pending.d,risk=pending.atr*p.stop;if(risk>friction&&risk>0)pos={d,entry:x.o,risk,sl:x.o-d*risk,tp:x.o+d*risk*p.rr,i};}
 pending=null;
 if(pos){
 const d=pos.d,stop=d===1?x.l<=pos.sl:x.h>=pos.sl,target=d===1?x.h>=pos.tp:x.l<=pos.tp;
 const gap=d===1?x.o<=pos.sl:x.o>=pos.sl;
 if(gap)close(x.o,i,"STOP GAP");else if(stop)close(pos.sl,i,"STOP");else if(target)close(pos.tp,i,"TARGET");else if(i-pos.i>=23||i===to-1)close(x.c,i,i===to-1?"WINDOW END":"TIME EXIT");
 }
 if(!pos&&i<to-1&&a.adx>=p.adx&&a.atr>0){
 const long=a.f>a.s&&z.f<=z.s&&x.c>a.trend,short=a.f<a.s&&z.f>=z.s&&x.c<a.trend;
 if(long||short)pending={d:long?1:-1,atr:a.atr};
 }
 }
 return out;
}
function validate(b,cost){
 if(![cost.spread,cost.slippage,cost.commission,cost.risk].every(Number.isFinite)||cost.spread<0||cost.slippage<0||cost.commission<0||cost.risk<=0||cost.risk>0.02)throw Error("Invalid costs or risk; risk must be 0–2%");
 const f=features(b),n=b.length,hold=Math.floor(n*.8),step=Math.floor(n*.1),train0=Math.floor(n*.4);
 function choose(end){let best=null;for(const p of GRID){const s=stats(simulate(b,f,Math.max(201,end-train0),end,p,cost));if(s.trades<15)continue;const score=s.ret-2*s.dd;if(!best||score>best.score)best={p,score};}return best?.p||null;}
 const folds=[],oos=[];
 for(let i=train0;i+step<=hold;i+=step){const p=choose(i);const tr=p?simulate(b,f,i,i+step,p,cost):[];folds.push({start:new Date(b[i].t).toISOString(),end:new Date(b[i+step-1].t).toISOString(),p,...stats(tr)});oos.push(...tr);}
 const p=choose(hold),final=p?simulate(b,f,hold,n,p,cost):[];
 const result=stats(final);
 return {folds,walk:stats(oos),final:result,finalParams:p,finalTrades:final,holdoutStart:new Date(b[hold].t).toISOString(),thresholds:{minTrades:300,win:65,pf:1.5,rr:2},meets:!!p&&result.trades>=300&&result.win>=65&&result.pf>=1.5&&p.rr>=2};
}
root.QuantFX={parseCSV,features,simulate,stats,validate};
})(typeof globalThis!=="undefined"?globalThis:this);
