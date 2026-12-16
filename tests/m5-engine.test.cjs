// Synthetic regression fixtures, not market-performance evidence.
// Run: node --test tests/m5-engine.test.cjs
const { test } = require('node:test');
const assert = require('node:assert/strict');
require('../m5-engine.js');
const {parseCSV, features, simulate, stats, validate} = globalThis.QuantFX;
const start = Date.UTC(2025,0,1);
const bar = i => ({t:start+i*300000,o:100,h:101,l:99,c:100});
const bars = Array.from({length:2000},(_,i)=>bar(i));
const csv = rows => 'timestamp,open,high,low,close\n'+rows.map(x=>[x.t,x.o,x.h,x.l,x.c].join(',')).join('\n');
const cost = {spread:0.25,slippage:0.05,commission:0.02,risk:0.005};
test('parses chronological M5 data and counts gaps',()=>{
 const rows=bars.map((x,i)=>i>=100?{...x,t:x.t+300000}:x);
 const parsed=parseCSV(csv(rows));
 assert.equal(parsed.bars.length,2000);assert.equal(parsed.gaps,1);
});
test('rejects duplicate timestamps, invalid OHLC and off-grid data',()=>{
 for(const patch of [{t:bars[0].t},{h:98},{t:bars[1].t+1},{o:0}]){
  const rows=bars.slice();rows[1]={...rows[1],...patch};
  assert.throws(()=>parseCSV(csv(rows)),/Invalid/);
 }
});
test('rejects insufficient history',()=>assert.throws(()=>parseCSV(csv(bars.slice(0,1999))),/2,000/));
test('features are causal: future changes do not affect past features',()=>{
 const changed=bars.map((x,i)=>i>=1000?{...x,o:200,h:201,l:199,c:200}:x);
 assert.deepEqual(features(changed).slice(0,1000),features(bars).slice(0,1000));
});
test('entry follows the signal bar; stop wins when both barriers hit',()=>{
 const b=Array.from({length:205},(_,i)=>bar(i));
 b[202]={...b[202],h:105,l:95};
 const f=b.map(()=>({f:1,s:2,trend:90,atr:1,adx:40}));
 f[201]={...f[201],f:3};
 const trades=simulate(b,f,201,205,{adx:25,stop:1,rr:2},cost);
 assert.equal(trades.length,1);assert.equal(trades[0].entryTime,new Date(b[202].t).toISOString());
 assert.equal(trades[0].reason,'STOP');assert.equal(trades[0].exit,99);
 assert.ok(Math.abs(trades[0].r-(-1.37*0.005))<1e-12);
});
test('statistics handle no trades and compound returns',()=>{
 assert.equal(stats([]).win,null);assert.equal(stats([]).pf,null);
 const s=stats([{r:0.1},{r:-0.1}]);
 assert.ok(Math.abs(s.ret+1)<1e-10);assert.ok(Math.abs(s.dd-10)<1e-10);
});
test('invalid costs and excessive risk are rejected',()=>{
 assert.throws(()=>validate(bars,{...cost,spread:-1}),/Invalid/);
 assert.throws(()=>validate(bars,{...cost,risk:0.03}),/Invalid/);
});
test('flat prices cannot meet performance thresholds',()=>{
 const r=validate(bars,cost);
 assert.equal(r.final.trades,0);assert.equal(r.meets,false);
 assert.equal(r.holdoutStart,new Date(bars[1600].t).toISOString());
});
