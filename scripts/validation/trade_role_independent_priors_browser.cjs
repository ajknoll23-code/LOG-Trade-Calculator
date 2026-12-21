'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),{chromium}=require('playwright');
const root=path.resolve(__dirname,'../..'),host='https://role-prior.test';
const inputs={league:JSON.parse(fs.readFileSync(path.join(root,'data/league_rosters.json'))),
             mine:JSON.parse(fs.readFileSync(path.join(root,'data/my_roster.json')))};
const mime={'.html':'text/html','.css':'text/css','.js':'text/javascript','.json':'application/json'};
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 try{
  for(const width of [320,390,1280]){
   const page=await browser.newPage({viewport:{width,height:850}});
   const err=[];page.on('pageerror',e=>err.push(e.message));
   await page.clock.setFixedTime(new Date('2026-12-21T06:29:00Z'));
   await page.route('**/*',async route=>{
    const u=new URL(route.request().url());
    if(u.origin!==host)return route.abort();
    const file=path.resolve(root,'.'+u.pathname);
    if(!file.startsWith(root+'/')||!fs.existsSync(file)||!fs.statSync(file).isFile())return route.abort();
    return route.fulfill({contentType:mime[path.extname(file)]||'application/octet-stream',body:fs.readFileSync(file)});
   });
   await page.goto(host+'/index.html#build-trade');
   await page.waitForFunction(()=>window.TD_RUNTIME_PLAYER_VALUE_GUARD?.marker);
   await page.evaluate(({league,mine})=>{window.mergeLeagueRosters(league);window.mergeLiveRoster(mine);render();},inputs);
   await page.getByRole('button',{name:'Build Trade'}).click();
   const open=()=>page.locator('.side-a .ui21-add-launcher-btn',{hasText:'Player'}).click();
   async function add(player,query){
    await open();
    await page.locator('#pname-A').fill(query);
    await page.locator('#suggest-A .suggest-item').filter({hasText:player}).first().click();
    return page.locator('#sidesWrap .side-a .asset-row').filter({hasText:player}).first();
   }
   const row=await add('Emmett Johnson','Emmett John');
   assert.match(await row.locator('.asset-value').innerText(),/1,077/);
   if(fs.readFileSync(path.join(root,'index.html'),'utf8').includes('class="trade-price-basis"')){
      assert.equal(await row.locator('.trade-price-basis').innerText(),'Provisional FV');
   }
   let proof=await page.evaluate(()=>state.A.find(x=>x.quoteSleeperId==='13337'));
   assert.equal(proof.quoteKind,'canonical');
   assert.equal(proof.value,1077);
   // Simulate a feed/metadata label edit. The saved row is not repriced and
   // adding the exact same real player again still uses the existing quote.
   await page.evaluate(()=>{PLAYER_DB['emmett johnson'].role='Elite';state.A=[];render();});
   const newRow=await add('Emmett Johnson','Emmett John');
   assert.match(await newRow.locator('.asset-value').innerText(),/1,077/);
   proof=await page.evaluate(()=>state.A.find(x=>x.quoteSleeperId==='13337'));
   assert.equal(proof.quoteKind,'canonical');
   assert.equal(proof.value,1077);
   // The proposed future numeric input reaches the same actual Add Player
   // entry point without a role-retag pricing dependency. Synthetic only.
   await page.evaluate(()=>{PROD_MULT['emmett johnson']=.3;state.A=[];render();});
   const shifted=await add('Emmett Johnson','Emmett John');
   assert.match(await shifted.locator('.asset-value').innerText(),/1,469/);
   assert.equal(await shifted.locator('.trade-price-basis').count(),0);

   assert.equal(await page.evaluate(()=>state.A[0].quoteSleeperId),'13337');
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.deepEqual(err,[]);
   console.log('PASS canonical label mutation parity and numeric successor in real Add Player UI at '+width+'px');
   await page.close();
  }
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
