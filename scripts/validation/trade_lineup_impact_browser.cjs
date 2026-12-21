// Playwright against the actual Trade Calculator, with exact-scope synthetic API receipts.
const assert=require('node:assert/strict');
const {chromium}=require('playwright');
const fs=require('node:fs');
const path=require('node:path');
const root=path.resolve(__dirname,'../..'), league_id='1326679131051532288';
const league={league_id,season:'2026',roster_positions:['WR','BN'],scoring_settings:{rec:.5,rec_yd:.1,rec_td:6}};
const rosters=Array.from({length:12},(_,i)=>({league_id,roster_id:i+1,players:[String(i+1),String(i+101)],taxi:[],reserve:[]}));
const row=(id,rec,rec_yd,injury_status,status)=>({player_id:String(id),week:16,season:'2026',season_type:'regular',category:'proj',game_id:'fixture',updated_at:Date.now(),stats:{rec,rec_yd,rec_td:0},player:{first_name:'Receiver',last_name:String(id),fantasy_positions:['WR'],injury_status,status}});
const projections=[row(1,4,40),row(101,1,15),row(2,8,70),row(102,5,80,'Questionable','Inactive')];
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 try{
  for(const width of [390,1280]){
   const page=await browser.newPage({viewport:{width,height:800}}),errors=[],requested=[];
   page.on('pageerror',e=>errors.push(e.message));
   await page.route('**/*',route=>{
    const u=new URL(route.request().url());
    if(u.hostname==='trade-lineup-test.invalid'&&['/index.html','/assets/log_lineup_impact.js','/assets/log_lineup_impact.css'].includes(u.pathname))
     return route.fulfill({contentType:u.pathname.endsWith('.html')?'text/html':u.pathname.endsWith('.css')?'text/css':'text/javascript',body:fs.readFileSync(path.join(root,u.pathname.slice(1)))});
    if(u.hostname!=='api.sleeper.app')return route.abort();
    const headers={'Access-Control-Allow-Origin':'*'};
    const json={
     ['/v1/league/'+league_id]:league,['/v1/league/'+league_id+'/rosters']:rosters,'/v1/state/nfl':{season:'2026',display_week:15,season_type:'regular'},
     '/projections/nfl/2026/16':projections
    }[u.pathname];
    requested.push(u.pathname);
    if(!json)return route.fulfill({status:404,headers});
    if(u.pathname.startsWith('/projections/'))assert.equal(u.searchParams.getAll('position[]').length,8);
    return route.fulfill({json,headers});
   });
   await page.goto('https://trade-lineup-test.invalid/index.html');
   const setTrade=(tradeComplete=true)=>page.evaluate(tradeComplete=>window.logLineupImpactUpdate({
    A:[{id:'1',name:'Receiver 1'}], B:[{id:'2',name:'Receiver 2'},{id:'102',name:'Receiver 102'}],
    names:{'1':'Team One','2':'Team Two'},tradeComplete},()=>[]),tradeComplete);
   assert(!(await page.locator('.log-impact-preview').isVisible()));
   await setTrade();
   const preview=page.locator('.log-impact-preview');
   assert(await preview.isVisible());
   assert.equal(await preview.locator('li').count(),0);
   assert(!requested.some(url=>url.startsWith('/projections/')));
   await preview.getByRole('button',{name:'Check lineup impact'}).click();
   const cards=page.locator('.log-impact-team');
   await cards.nth(1).waitFor();
   const a=await cards.first().innerText(),b=await cards.nth(1).innerText();
   assert.match(a,/\+5\.0 partial projected LOG pts/);
   assert.match(b,/-5\.0 partial projected LOG pts/);
   assert.match(a,/1 required cut/);
   assert.doesNotMatch(a,/Into lineup: Receiver 102/);
   assert(requested.includes('/projections/nfl/2026/16'));
   assert.equal(await page.locator('[data-impact-week]').inputValue(),'16');
   const quick=await preview.innerText();
   assert.match(quick,/Week 16 lineup impact · partial LOG scoring/);
   assert.match(quick,/Side A: \+5\.0 projected pts · 1 cut required/);
   assert.match(quick,/Side B: -5\.0 projected pts · No cut/);
   await page.locator('#logLineupImpact summary').first().click();
   assert(await preview.isVisible());
   assert.equal(await preview.locator('li').count(),2);
   await setTrade(false);
   assert(!(await preview.isVisible()));
   await setTrade();
   const staleAt=Date.now()+16*60*1000;
   await page.clock.setFixedTime(new Date(staleAt));
   await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
   assert.match(await preview.innerText(),/more than 15 minutes old/);
   assert.equal(await preview.locator('li').count(),0);

   assert.deepEqual(errors,[]);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await page.close();
  }
  console.log('Lineup Impact: actual page, Week 16 scope, mobile and desktop, roster IDs, injury guard, numeric points and required cut verified.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
