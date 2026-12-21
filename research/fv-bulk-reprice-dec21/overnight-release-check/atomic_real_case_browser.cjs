'use strict';
// The real UI and the real price engine, with synthetic alternate numeric
// inputs only in an isolated test page. No persisted basket or public writes.
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const [root,witnessPath,out]=process.argv.slice(2);
const proof=JSON.parse(fs.readFileSync(witnessPath));
const host='https://atomic-reprice-review.test';
const files={'.html':'text/html','.json':'application/json','.css':'text/css','.js':'text/javascript'};
const league=JSON.parse(fs.readFileSync(path.join(root,'data/league_rosters.json')));
const mine=JSON.parse(fs.readFileSync(path.join(root,'data/my_roster.json')));
const playerName={'bryce young':'Bryce Young','emmett johnson':'Emmett Johnson','jeremiah trotter jr':'Jeremiah Trotter','kyler murray':'Kyler Murray'};
function clean(x){return [x.raw,x.label,x.side,x.package];}
(async()=>{
 const br=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH,args:['--no-sandbox']});
 const delivered=[];
 try{
  for(const width of [320,390,1280]){
   const page=await br.newPage({viewport:{width,height:900}});
   const errors=[];page.on('pageerror',e=>errors.push(e.message));
   await page.clock.setFixedTime(new Date('2026-12-21T06:29:00Z'));
   await page.route('**/*',r=>{
    const u=new URL(r.request().url());
    if(u.origin!==host)return r.abort();
    const f=path.resolve(root,'.'+u.pathname);
    if(!f.startsWith(root+'/')||!fs.existsSync(f)||!fs.statSync(f).isFile())return r.abort();
    return r.fulfill({contentType:files[path.extname(f)]||'application/octet-stream',body:fs.readFileSync(f)});
   });
   await page.goto(host+'/index.html#build-trade');
   await page.waitForFunction(()=>window.TD_RUNTIME_PLAYER_VALUE_GUARD?.marker);
   await page.evaluate(({league,mine})=>{window.mergeLeagueRosters(league);window.mergeLiveRoster(mine);render();},{league,mine});
   await page.getByRole('button',{name:'Build Trade'}).click();
   for(const side of ['A','B'])for(const entry of proof[side]){
    await page.locator('.side-'+side.toLowerCase()+' .ui21-add-launcher-btn',{hasText:'Player'}).click();
    const name=playerName[entry.key];
    assert(name,entry.key);
    await page.locator('#pname-'+side).fill(name.slice(0,-2));
    await page.locator('#suggest-'+side+' .suggest-item').filter({hasText:name}).first().click();
   }
   const e=await page.evaluate(caseData=>{
    const all=Object.values(caseData).slice(0,2).flat();
    if(all.length!==4)throw Error('unexpected case scope');
    window.__caseSaved=JSON.parse(JSON.stringify({A:state.A,B:state.B}));
    window.__caseRead=()=>{
     const t=tradeVerdictTotals(), label=tradeRobustnessVerdictClass(t);
     return {raw:[sideTotal('A'),sideTotal('B')],label:label.label,side:label.side||null,
      package:t.packageAdjustment?.adjustment??0,
      assets:[...state.A,...state.B].map(a=>[String(a.quoteSleeperId),a.value])};
    };
    const old=window.__caseRead();
    const k=[...state.A,...state.B];if(k.length!==all.length)throw Error('incorrect asset Count');
    const raw={};
    for(const z of all){
     const q=k.find(x=>String(x.quoteSleeperId)===z.id&&x.quoteKind==='canonical');
     if(!q||q.value!==z.baseline)throw Error('old verified quote mismatch '+z.key);
     const goal=z.case_conditional;
     if(goal===z.baseline)continue;
     const find=d=>{
      let lo=.15,hi=1.55;
      for(let i=0;i<48;i++){const m=(lo+hi)/2;PROD_MULT[z.key]=m;
       if(playerValueByKey(z.key)<goal+d)lo=m;else hi=m;
      }
      return hi;
     };
     const c=(find(0)+find(1))/2;
     PROD_MULT[z.key]=c;
     if(playerValueByKey(z.key)!==goal)throw Error('native proposed quote mismatch '+z.key);
     raw[z.id]=c;
    }
    render();
    return {old,raw,afterLiveInputButBeforeRefresh:window.__caseRead(),reference:all.map(v=>[v.id,v.case_conditional])};
   },{A:proof.A,B:proof.B});
   assert.deepEqual(clean(e.old),clean(proof.prior));
   assert.deepEqual(e.afterLiveInputButBeforeRefresh,e.old);
   assert.equal(Object.keys(e.raw).length,3);
   const rBad=await page.evaluate(w=>{
     // Fault injection shows what the independent mixed quote state would do,
     // then intentionally corrupt one ID before trying a protected refresh.
     for(const asset of [...state.A,...state.B]){
      if(w.newValuesUsed.includes(String(asset.quoteSleeperId))){
       asset.value=[...w.A,...w.B].find(x=>x.id===String(asset.quoteSleeperId)).case_conditional;
      }
     }
     const mixed=window.__caseRead();
     state.A=JSON.parse(JSON.stringify(window.__caseSaved.A));
     state.B=JSON.parse(JSON.stringify(window.__caseSaved.B));
     const wrong=state.B.find(x=>String(x.quoteSleeperId)==='11752');wrong.quoteSleeperId='999999999';
     render();
     const before=JSON.stringify([state.A,state.B]);
     const accepted=refreshSavedTradePlayerQuotes();
     return {mixed,unchanged:before===JSON.stringify([state.A,state.B]),accepted};
   },proof);
   const split=clean(rBad.mixed);assert.deepEqual(split.slice(0,3),clean(proof.mixed).slice(0,3));
   assert(Math.abs(split[3]-proof.mixed.package)<.0001);
   assert.equal(rBad.accepted,0);assert.equal(rBad.unchanged,true);
   assert.match(await page.locator('#savedQuoteActionStatus').textContent(),/No values were updated/);
   await page.evaluate(()=>{state.B=JSON.parse(JSON.stringify(window.__caseSaved.B));render();});
   await page.getByRole('button',{name:'Refresh saved player values'}).click();
   const approved=await page.evaluate(()=>window.__caseRead());
   assert.deepEqual(clean(approved),clean(proof.next));
   assert.deepEqual(approved.assets.slice().sort(),e.reference.slice().sort());
   assert.match(await page.locator('#savedQuoteActionStatus').textContent(),/Updated 3 saved player values together/);
   assert.deepEqual(errors,[]);
   delivered.push({width,original:e.old,mixed:rBad.mixed,rejected_wrong_id:rBad.unchanged,atomic_refresh:approved});
   await page.close();
  }
 }finally{await br.close();}
 fs.writeFileSync(out,JSON.stringify({status:'review_only_synthetic_price_inputs_real_dom',tested:delivered},null,2)+'\n');
 console.log('PASS exact-ID atomic reprice in native trade UI at 320, 390, 1280 px');
})().catch(e=>{console.error(e);process.exitCode=1;});
