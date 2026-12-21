'use strict';
// Browser-only evidence that a completed, coherent display data refresh cannot
// change pricing. The W15 fixture is synthetic and never added to the repo.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {createHash}=require('node:crypto'),{chromium}=require('playwright');
const root=path.resolve(__dirname,'../..');
const data=filename=>JSON.parse(fs.readFileSync(path.join(root,'data',filename)));
const source=data('trade_observed_usage_v2_2026_w14.json');
const manifest=data('trade_observed_usage_manifest.json');
const league=data('league_rosters.json'),mine=data('my_roster.json');
const content={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css'};
const clientNow='2026-12-23T16:00:00Z';
const cases=['reviewed-w14','compatible-w15-with-late-fallback','bad-w15','clock-rejects-w15','both-unavailable'];
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
async function load(br,width,scenario){
 const page=await br.newPage({viewport:{width,height:850}});const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.clock.setFixedTime(new Date(scenario==='clock-rejects-w15'?'2026-12-21T08:00:00Z':clientNow));
 const output=structuredClone(source),next={...manifest};
 const newer=!['reviewed-w14','both-unavailable'].includes(scenario);
 if(newer){
  output.through_week=15;next.through_week=15;
  for(const row of output.rows)if(row[7]<13)row[6]=0;
  next.closed_week_as_of_utc='2026-12-22T16:00:00Z';
  next.file='trade_observed_usage_v2_2026_w15.json';
  const a=output.rows.find(x=>x[0]==='4118');
  // Obvious sentinel, deliberately not a claim about the real player's game.
  a[4]=8777;a[5]=8777;a[8]=1055;
  next.sha256=sha(Buffer.from(JSON.stringify(output)));
 }
 let resolveLate;
 const lateFallback=new Promise(resolve=>resolveLate=resolve);
 const pending=[];
 let fallbackResult=null;
 await page.route('**/*',async route=>{
  const u=new URL(route.request().url());if(u.hostname!=='review-usage.test')return route.abort();
  if(u.pathname.startsWith('/data/trade_observed_usage_')){
   if(scenario==='both-unavailable')return route.fulfill({status:404,body:'No data'});
   if(u.pathname.endsWith('_manifest.json'))return route.fulfill({json:next});
   if(u.pathname.endsWith('usage_2026_w14.json')&&scenario==='compatible-w15-with-late-fallback'){
    await lateFallback;
    fallbackResult=Date.now();
   }
   if(newer&&u.pathname.endsWith(next.file)){
    pending.push(u.pathname);
    const doc=scenario==='bad-w15'?{...output,rows:output.rows.slice(1)}:output;
    return route.fulfill({contentType:'application/json',body:JSON.stringify(doc)});
   }
  }
  const f=path.resolve(root,'.'+u.pathname);
  if(!f.startsWith(root+'/')||!fs.existsSync(f)||!fs.statSync(f).isFile())return route.abort();
  return route.fulfill({contentType:content[path.extname(f)]||'application/octet-stream',body:fs.readFileSync(f)});
 });
 try{
  await page.goto('https://review-usage.test/index.html',{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>window.TD_RUNTIME_PLAYER_VALUE_GUARD?.marker);
  const exp=scenario==='compatible-w15-with-late-fallback'?15:scenario==='both-unavailable'?null:14;
  if(exp!==null)try{await page.waitForFunction(w=>tradeObservedUsageSnapshot?.week===w,exp,{timeout:7000});}
  catch(e){console.log({pending,errors,state:await page.evaluate(async ()=>({snap:tradeObservedUsageSnapshot?.week,verified:await window.logTradeUsageRelease.fetchActive(window.fetch.bind(window),window.crypto).then(s=>s.week,err=>err.message)}))});throw e;}
  if(scenario==='reviewed-w14')await page.waitForFunction(()=>tradeObservedUsageSnapshot?.format===2);
  if(scenario==='compatible-w15-with-late-fallback'){
   const seen=page.waitForResponse(r=>r.url().endsWith('usage_2026_w14.json'));
   resolveLate(); await seen;
   assert.ok(fallbackResult,'older fallback never arrived');
  }
  // Quote comparisons share one date; calendar aging is independent of usage.
  await page.clock.setFixedTime(new Date('2026-12-21T08:00:00Z'));
  await page.evaluate(({league,mine})=>{window.mergeLeagueRosters(league);window.mergeLiveRoster(mine);render();},
      {league,mine});
  await page.getByRole('button',{name:'Build Trade'}).click();
  await page.locator('.side-a .ui21-add-launcher-btn').filter({hasText:'Player'}).click();
  await page.locator('#pname-A').fill('Alex Anzal');
  await page.locator('#suggest-A .suggest-item').filter({hasText:'Alex Anzalone'}).first().click();
  const row=page.locator('#sidesWrap .asset-row').filter({hasText:'Alex Anzalone'}).first();
  const usage=await row.locator('[data-trade-observed-usage]').textContent();
  if(exp===15){assert.match(usage,/88% defensive snaps/);assert.match(usage,/2026 W15/);assert.match(usage,/10.6 LOG PPG/);}
  else if(exp===14){assert.match(usage,/99% defensive snaps/);assert.match(usage,/2026 W14/);assert.match(usage,/9.9 LOG PPG/);}
  else assert.match(usage,/Verified usage unavailable/);
  if(scenario==='reviewed-w14'){
   await page.locator('.side-b .ui21-add-launcher-btn').filter({hasText:'Player'}).click();
   await page.locator('#pname-B').fill('Jordan Howd');
   await page.locator('#suggest-B .suggest-item').filter({hasText:'Jordan Howden'}).first().click();
   const howden=await page.locator('#sidesWrap .asset-row').filter({hasText:'Jordan Howden'})
      .locator('[data-trade-observed-usage]').textContent();
   assert.match(howden,/48% defensive snaps · 11 games · 100% last 3 active games/);
   assert.doesNotMatch(howden,/Full-time/);
  }
  if(scenario==='clock-rejects-w15')assert.deepEqual(pending,[]);
  if(scenario==='bad-w15')assert.equal(pending.length,1);
  const out=await page.evaluate(()=>({asset:state.A.map(a=>[a.quoteSleeperId,a.value]),
    fv:Object.fromEntries(Object.keys(PLAYER_DB).map(k=>[k,playerValueByKey(k)]))}));
  assert.deepEqual(out.asset,[['4118',2407]]);
  assert.deepEqual(errors,[]);
  return out.fv;
 }finally{resolveLate();await page.close();}
}
(async()=>{
 const br=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 try{
  let reference;
  for(const [width,scenario] of [[320,cases[0]],[390,cases[1]],[1280,cases[1]],[390,cases[2]],[390,cases[3]],[390,cases[4]]]){
   console.log('browser case',width,scenario);
   const quotes=await load(br,width,scenario);
   if(reference)assert.deepEqual(quotes,reference);else reference=quotes;
  }
  assert.equal(Object.keys(reference).length,661);
  console.log('PASS verified usage refresh, late fallback and exact FV parity in 6 browser cases');
 }finally{await br.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
