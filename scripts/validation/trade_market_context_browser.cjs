'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path');
const {chromium}=require('playwright');
const root=path.resolve(__dirname,'../..');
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
   assert(!requests.includes('fantasycalc.com')&&!requests.includes('statchasers.com'));
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.deepEqual(errs,[]);
   await page.close();
  }
 }finally{await browser.close();}
 console.log('Market context: real Add Player controls, exact FV, both sources, expiry, mobile and desktop verified.');
})().catch(e=>{console.error(e);process.exitCode=1;});
