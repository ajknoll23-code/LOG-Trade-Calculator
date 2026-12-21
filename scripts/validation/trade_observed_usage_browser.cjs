'use strict';
// Actual Add Player UI, role-text separation and end-to-end full-board FV parity.
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const {chromium}=require('playwright');
const root=path.resolve(__dirname,'../..');
const baseline=process.env.TRADE_USAGE_BASELINE||'621384bc79e47c7fae27e2c8269ca8b3b54c2541';
const types={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css'};
const league=JSON.parse(fs.readFileSync(path.join(root,'data/league_rosters.json')));
const mine=JSON.parse(fs.readFileSync(path.join(root,'data/my_roster.json')));
const baseHTML=execFileSync('git',['show',baseline+':index.html'],{cwd:root,encoding:'utf8',maxBuffer:2<<20});
const workload='/data/trade_observed_usage_2026_w14.json';

async function setup(browser,width,base=false,missing=false){
 const page=await browser.newPage({viewport:{width,height:850}});
 const errs=[];page.on('pageerror',e=>errs.push(e.message));page.setDefaultTimeout(10000);
 await page.clock.setFixedTime(new Date('2026-12-21T06:29:00Z'));
 await page.route('**/*',async route=>{
   const u=new URL(route.request().url());
   if(u.hostname!=='calculator.test'||(missing&&(u.pathname===workload||u.pathname.startsWith('/data/trade_observed_usage_'))))return route.abort();
   if(base&&u.pathname==='/index.html')return route.fulfill({contentType:'text/html',body:baseHTML});
   const file=path.resolve(root,'.'+u.pathname);
   if(!file.startsWith(root+'/')||!fs.existsSync(file)||!fs.statSync(file).isFile())return route.abort();
   return route.fulfill({contentType:types[path.extname(file)]||'application/octet-stream',body:fs.readFileSync(file)});
 });
 await page.goto('https://calculator.test/index.html');
 await page.waitForFunction(()=>window.TD_RUNTIME_PLAYER_VALUE_GUARD?.marker);
 if(!base&&!missing)await page.waitForFunction(()=>tradeObservedUsageRows?.size===617);
 return {page,errs};
}

async function board(browser,base,order){
 const {page,errs}=await setup(browser,1280,base);
 const quotes=await page.evaluate(({order,league,mine})=>{
   render=()=>{};
   for(const token of order)if(token==='L')window.mergeLeagueRosters(league);else window.mergeLiveRoster(mine);
   return Object.fromEntries(Object.keys(PLAYER_DB).map(k=>[k,playerValueByKey(k)]));
 },{order,league,mine});
 assert.deepEqual(errs,[]);
 await page.close();
 return quotes;
}
const open=(page,side)=>page.locator('.side-'+side.toLowerCase()+' .ui21-add-launcher-btn')
 .filter({hasText:'Player'}).click();
async function add(page,side,name,query){
 await open(page,side);
 await page.locator('#pname-'+side).fill(query);
 await page.locator('#suggest-'+side+' .suggest-item').filter({hasText:name}).first().click();
 return page.locator('#sidesWrap .asset-row').filter({hasText:name}).first();
}
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 try{
  for(const [width,missing] of [[320,false],[390,false],[1280,false],[390,true]]){
   const {page,errs}=await setup(browser,width,false,missing);
   await page.evaluate(({league,mine})=>{window.mergeLeagueRosters(league);window.mergeLiveRoster(mine);render();},{league,mine});
   await page.getByRole('button',{name:'Team Research'}).click();
   const wrLeaders=page.locator('#leadersWrap details[data-leaders-pos="WR"]');
   await wrLeaders.locator('summary').click();
   const coleman=wrLeaders.locator('.asset-row').filter({hasText:'Kevin Coleman'});
   assert.equal(await coleman.count(),1);
   assert.match(await coleman.innerText(),/Kevin Coleman Jr/);
   assert.match(await coleman.locator('.asset-value').innerText(),/701/);
   const rbLeaders=page.locator('#leadersWrap details[data-leaders-pos="RB"]');
   await rbLeaders.locator('summary').click();
   assert.equal(await rbLeaders.locator('.asset-row').filter({hasText:'Bam Knight'}).count(),0);
   assert.equal(await rbLeaders.locator('.asset-row').filter({hasText:'Zonovan Knight'}).count(),1);
   const wrongIdentity=await page.evaluate(()=>{
     const k=PLAYER_DB['kevin coleman jr'];
     const known=k.fv_age_sleeper_id;
     try{
       k.fv_age_sleeper_id='999999999';
       return getPositionLeaders('WR').filter(x=>x.key.startsWith('kevin coleman')).map(x=>x.key);
     }finally{k.fv_age_sleeper_id=known;}
   });
   assert.deepEqual(wrongIdentity,[]);
   await page.getByRole('button',{name:'Build Trade'}).click();
   const anz=await add(page,'A','Alex Anzalone','Anzal');
   const score=anz.locator('[data-trade-observed-scoring]');
   assert.match(await anz.locator('[data-trade-observed-usage]').innerText(),missing?/Verified usage unavailable/:/Full-time usage · 99% defensive snaps · 13 games · 2026 W14/);
   if(missing)assert.equal(await score.count(),0);
   else assert.equal(await score.innerText(),'9.9 LOG PPG');
   assert.match(await anz.locator('.asset-value').innerText(),/2,407/);
   assert.doesNotMatch(await anz.innerText(),/Rotational|Elite|W5 projection band|FV role input/);
   const byr=await add(page,'B','Bryce Young','Bryce You');
   assert.match(await byr.locator('[data-trade-observed-usage]').innerText(),missing?/Verified usage unavailable/:/97% offensive snaps/);
   assert.match(await byr.locator('.asset-value').innerText(),/3,946/);
   if(!missing){
      const wrong=await page.evaluate(()=>tradeObservedUsageHTML('alex anzalone','LB','11752'));
      assert.match(wrong,/Verified usage unavailable/);
      const jt=await add(page,'A','Jeremiah Trotter','Jeremiah Trotter');
      assert.match(await jt.locator('[data-trade-observed-usage]').innerText(),/66% defensive snaps · 9 games · 78% last 3 active games/);
      assert.match(await jt.locator('.asset-value').innerText(),/852/);
      const k=await add(page,'B','Brandon Aubrey','Aubrey');
      assert.match(await k.locator('[data-trade-observed-usage]').innerText(),/special-teams snaps/);
      const u=await add(page,'B','Tyreek Hill','Tyreek');
      assert.match(await u.locator('[data-trade-observed-usage]').innerText(),/Verified usage unavailable/);
   }
   await open(page,'A');
   const disclosure=page.locator('#whatIfRole-A');
   assert.equal(await disclosure.getAttribute('open'),null);
   await disclosure.locator('summary').click();
   await page.locator('#pname-A').fill('Custom Test Prospect');
   await page.locator('#prole-A').selectOption('Depth');
   await page.evaluate(()=>render());
   assert.equal(await disclosure.getAttribute('open'),'');
   assert.equal(await page.locator('#prole-A').inputValue(),'Depth');
   await page.locator('.side-a').getByRole('button',{name:'Add What-if'}).click();
   const hypothetical=page.locator('#sidesWrap .asset-row').filter({hasText:'Custom Test Prospect'});
   assert.match(await hypothetical.innerText(),/What-if assumption: Depth/);
   assert.equal(await hypothetical.locator('[data-trade-observed-usage]').count(),0);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.deepEqual(errs,[]);
   await page.close();
  }
  for(const order of ['','L','ML','LM']){
   const a=await board(browser,true,order),b=await board(browser,false,order);
   assert.deepEqual(b,a);
   console.log((order||'static')+': zero quote changes across '+Object.keys(a).length+' players');
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
