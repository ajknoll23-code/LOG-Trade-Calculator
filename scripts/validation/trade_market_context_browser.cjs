'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path');
const {chromium}=require('playwright');
const root=path.resolve(__dirname,'../..');
const snaps={schema:1,season:2026,full_week:14,latest_week:15,latest_games:3,expected_latest_games:16,
 verified_games:211,through_game:'2026-12-20T01:20:00Z',snaps_sha256:'a'.repeat(64),rows:{'4984':[15,'BUF',61,0,0]}};
const suff={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css'};
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 try {
  for(const [width,expired] of [[390,false],[1280,false],[390,true]]){
   const page=await browser.newPage({viewport:{width,height:850}});
   page.setDefaultTimeout(8000);
   const errs=[],requests=[];
   page.on('pageerror',e=>errs.push(e.message));
   await page.clock.setFixedTime(new Date(expired?'2026-12-25T07:00:00Z':'2026-12-21T01:00:00Z'));
   await page.route('**/*',async route=>{
    const u=new URL(route.request().url());requests.push(u.hostname);
    if(u.hostname!=='calculator.test')return route.abort();
    if(u.pathname==='/data/trade_last_snaps_2026.json'){
     const receipt=width===1280?{...snaps,rows:{'4984':[14,'BUF',58,0,0]},box_actions:{'4984':[15,'BUF']}}:snaps;
     return route.fulfill({json:receipt});
    }
    const file=path.resolve(root,'.'+u.pathname);
    if(!file.startsWith(root+'/')||!fs.existsSync(file)||!fs.statSync(file).isFile())return route.abort();
    return route.fulfill({contentType:suff[path.extname(file)]||'application/octet-stream',body:fs.readFileSync(file)});
   });
   await page.goto('https://calculator.test/index.html');
   await page.getByRole("button",{name:"Build Trade"}).click();
   for(const [side,name] of [['A','Tyreek Hill'],['B','Josh Allen']]){
    await page.locator('.side-'+side.toLowerCase()+' .ui21-add-launcher-btn').filter({hasText:'Player'}).click();
    await page.locator('#pname-'+side).fill(name.slice(0,5));
    await page.locator('#suggest-'+side+' .suggest-item').filter({hasText:name}).first().click();
   }
   const hill=page.locator('#sidesWrap .asset-row').filter({hasText:'Tyreek Hill'});
   await hill.waitFor();
   assert.match(await hill.textContent(),/FV 2,329/);
   assert.equal(await page.locator('[data-trade-market-check]').count(),expired?0:1);
   if(!expired){
    assert.match(await hill.textContent(),/Outside market ranks lower/);
    assert.equal(await hill.locator('[data-trade-market-check] a').count(),2);
   }
   const last=page.locator('#sidesWrap .asset-row').filter({hasText:'Josh Allen'}).locator('[data-trade-last-snaps]');
   await last.waitFor();
   await last.locator('summary').click();
   if(width===1280){
    assert.match(await last.innerText(),/Box-score action: W15 · BUF/i);
    assert.match(await last.innerText(),/Last verified snaps: W14 · BUF · 58 offense/i);
    assert.match(await last.innerText(),/complete snap detail is not yet verified/);
   }else{
    assert.match(await last.innerText(),/Last verified snaps: W15 · BUF/i);
    assert.match(await last.innerText(),/61 offense/);
   }
   assert.match(await last.innerText(),/3 of 16 Week 15 games verified/);
   assert.equal(await hill.locator('[data-trade-last-snaps]').count(),0);
   assert(!requests.includes('fantasycalc.com')&&!requests.includes('statchasers.com'));
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.deepEqual(errs,[]);
   await page.close();
  }
 }finally{await browser.close();}
 console.log('Trade card evidence: real Add Player controls, exact FV, both market sources, expiry, exact game participation, mobile and desktop verified.');
})().catch(e=>{console.error(e);process.exitCode=1;});
