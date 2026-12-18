const {test}=require('node:test')
const assert=require('node:assert/strict')
const fs=require('node:fs')
const vm=require('node:vm')
const html=fs.readFileSync(__dirname+'/../scanner.html','utf8')
const code=html.split('<script>')[1].split('</script>')[0]
const sandbox={}
vm.runInNewContext(code.slice(code.indexOf('const valid='),code.indexOf('const defaultSectors=')),sandbox)
const cut='2026-12-18T09:35'
function csv(){
 const lines=['symbol,industry,expiry,timestamp,open,high,low,close,volume,oi']
 for(const symbol of ['NIFTY','L1','L2','L3','L4','S1','S2','S3','S4']){
  const d=symbol[0]==='S'?-1:1
  for(let i=0;i<154;i++){
   const t=new Date(Date.UTC(2026,11,16+Math.floor(i/75),9,15+5*(i%75))).toISOString().slice(0,16)
   const o=i<150?100+(i-149)*.05*d:100
   const c=i<150?o:100+d*[-.2,.2,.5,symbol==='NIFTY'?1:3][i-150]
   const v=i===153?250+(Number(symbol[1])||0):100
   lines.push([symbol,symbol[0],'2026-12-29',t,o,Math.max(o,c)+.5,Math.min(o,c)-.5,c,v,100+i].join(','))
  }
 }
 return lines.join('\n')
}
test('independent rankings agree with Python fixture and ignore post-cutoff bars',()=>{
 const raw=csv()
 const x=sandbox.selectCSV(raw,cut)
 assert.equal(x.rows.map(r=>r.name).join(','),'L4,L3,L2,S4,S3,S2')
 assert.equal(x.rows[0].bars.length,4)
 assert.deepEqual(sandbox.selectCSV(raw+'\nL4,L,2026-12-29,2026-12-18 09:35,1,2,1,1,1000,10',cut),x)
})
test('rejects missing candles and excludes weak volume or falling OI',()=>{
 assert.throws(()=>sandbox.selectCSV(csv().split('\n').slice(0,-1).join('\n'),cut))
 for(const replacement of [',200,253',',254,220']){
  const x=sandbox.selectCSV(csv().replaceAll(',254,253',replacement),cut)
  assert.equal(x.rows.map(r=>r.name).join(','),'L3,L2,L1,S3,S2,S1')
 }
})
test('public startup, symbol switch, demo, workspace and empty local startup',()=>{
 for(const origin of ['https://example.org','http://127.0.0.1:8765']){
  const nodes={}
  const ctx=new Proxy({},{get:(_,key)=>()=>{}})
  function element(){return {clientWidth:500,clientHeight:340,getContext:()=>ctx,
   children:[],value:'',parentElement:{},textContent:'',classList:{toggle(){}},style:{},
   append(x){this.children.push(x)},querySelector:()=>element(),close(){}}}
  const getElementById=id=>nodes[id]??=element()
  const c={URLSearchParams,document:{createElement:element,getElementById,querySelector:()=>element(),querySelectorAll:()=>[]},
   location:{origin},window:{},setInterval(){},setTimeout(){},Option:function(){},
   cancelAnimationFrame(){},matchMedia:()=>({matches:true}),devicePixelRatio:1,performance,
   localStorage:{getItem(){return null},setItem(){}}}
  vm.runInNewContext(code,c)
  if(origin.includes('127.0.0.1')){
   nodes.dhanLocal.onclick()
   assert.match(nodes.localForm.innerHTML,/DhanHQ access token/)
   nodes.angelLocal.onclick()
   assert.match(nodes.localForm.innerHTML,/Current TOTP/)
   assert.doesNotMatch(nodes.localForm.innerHTML,/DhanHQ access token/)
   continue
  }
  nodes.dhanLocal.onclick()
  assert.equal(nodes.localForm,undefined)
  assert.equal(nodes.localPanel.hidden,true)
  assert.match(nodes.view.innerHTML,/Futures watchlist/)
  nodes.pineGo.onclick()
  assert.match(nodes.view.innerHTML,/Copy Pine Script/)
  vm.runInNewContext('page=7;render()',c)
  assert.match(nodes.gf.href,/NIFTY/)
  c.publicChart('SBIN')
  assert.match(nodes.direct.href,/SBIN/)
  assert.match(nodes.gf.href,/SBIN%3ANSE/)
  nodes.example.onclick()
  for(const i of [0,1,2,3,4,5])vm.runInNewContext('page='+i+';render()',c)
 }
})
const pineHeader='Symbol,Side,RVOL,MovePct,OIPct,ADX,DateIST,CloseIST,Ready,Industry'
function watchlist(){
 const rows=[pineHeader]
 for(const d of [1,-1])for(let i=1;i<=5;i++){
  const group=d>0?'Banks':'Metals'
  rows.push(['NSE:'+group+i+'1!',i===5?0:d,2+i,d*1.2,1,33,20261217,1000,1,group].join(','))
 }
 return rows.join('\n')
}
test('Pine import ranks both sides after peer check and keeps neutral names out',()=>{
 const r=sandbox.rankSnapshot(watchlist(),new Map())
 assert.equal(r.rows.map(x=>x.symbol).join(','),'BANKS4,BANKS3,BANKS2,METALS4,METALS3,METALS2')
 assert.equal(r.count,10)
 const changed=watchlist().replaceAll(',1.2,1,33,',',1.2,-1,33,')
 assert.equal(sandbox.rankSnapshot(changed,new Map()).rows.length,3)
})
test('Pine import rejects inconsistent dates, duplicate symbols and isolated moves',()=>{
 const rank=x=>sandbox.rankSnapshot(x,new Map())
 assert.throws(()=>rank(watchlist().replace('1000','1005')),/Mixed/)
 assert.throws(()=>rank(watchlist().replace('Banks2','Banks1')),/duplicate/)
 assert.equal(rank(watchlist().split('\n').slice(0,3).join('\n')).rows.length,0)
 assert.equal(rank(watchlist().replaceAll(',33,',',25,')).rows.length,0)
 const x=rank(watchlist().replaceAll(',1000,1,',',1000,0,'))
 assert.equal(x.rows.length,0)
 assert.equal(x.missing,10)
})
test('published copy source is byte-identical to the standalone selection script',()=>{
 const pine=fs.readFileSync(__dirname+'/../QuantFX-Pro.pine','utf8')
 assert.equal(html.split('id="pineSource">')[1].split('</script>')[0],pine)
 assert.doesNotMatch(pine,/strategy\.|lookahead_on/)
 assert.equal(pine.match(/^plot\(/gm).length,8)
})

test('historical session renders real-bar view, flow and historical symbol routing without picks',()=>{
 const nodes={}
 const ctx=new Proxy({},{get:()=>()=>{}})
 function element(){return {clientWidth:500,clientHeight:340,getContext:()=>ctx,
  children:[],value:'',parentElement:{},textContent:'',classList:{toggle(){}},style:{},
  append(x){this.children.push(x)},querySelector:()=>element()}}
 const getElementById=id=>nodes[id]??=element()
 const barCanvas=element()
 barCanvas.dataset={id:0}
 const c={URLSearchParams,document:{createElement:element,getElementById,querySelector:()=>element(),
  querySelectorAll:q=>q==='.plot'&&nodes.view.innerHTML.includes('pickHistory')?[barCanvas]:[]},
  location:{origin:'https://example.org'},window:{},setInterval(){},Option:function(){},
  cancelAnimationFrame(){},matchMedia:()=>({matches:true}),devicePixelRatio:1,performance,
  localStorage:{getItem(){return null},setItem(){}}}
 vm.runInNewContext(code,c)
 const bars=Array.from({length:75},(_,i)=>[13500+i*300,100,102,99,101,5])
 c.install({historical:true,day:'2026-12-17',label:'Historical',rows:[],market:[['SBIN',1]],
  sectors:[['SBIN','Banks']],charts:[{symbol:'NIFTY',bars,change:1},{symbol:'SBIN',bars,change:1,expiry:'2026-12-29'}]})
 assert.match(nodes.view.innerHTML,/75 bars/)
 assert.doesNotMatch(nodes.view.innerHTML,/Long buildup/)
 nodes.toFlow.onclick()
 assert.match(nodes.view.innerHTML,/Historical moves/)
 barCanvas.dataset.id=1
 c.openStock('SBIN')
 assert.equal(nodes.pickHistory.value,'SBIN')
 c.install({status:'Scanning',label:'Scanning',rows:[],market:[]})
 assert.doesNotMatch(nodes.view.innerHTML,/pickHistory/)
})
