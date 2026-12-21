'use strict';
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('fs'),path=require('path');
const root=path.resolve(__dirname,'../..'),host='https://trade-interior-witness.test';
const rel='scripts/artifacts/generated/value_uncertainty.json';
const input={league:JSON.parse(fs.readFileSync(path.join(root,'data/league_rosters.json'))),
  mine:JSON.parse(fs.readFileSync(path.join(root,'data/my_roster.json')))};
const mime={'.html':'text/html','.json':'application/json','.css':'text/css','.js':'text/javascript'};
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 try{
  for(const width of [320,390,1280]){
   const page=await browser.newPage({viewport:{width,height:900}});
   const errors=[];page.on('pageerror',e=>errors.push(e.message));
   await page.clock.setFixedTime(new Date('2026-12-21T06:29:00Z'));
   await page.route('**/*',r=>{
    const u=new URL(r.request().url());
    if(u.hostname==='raw.githubusercontent.com'&&u.pathname==='/ajknoll23-code/LOG-Trade-Calculator/refs/heads/main/'+rel)
      return r.fulfill({contentType:'application/json',body:fs.readFileSync(path.join(root,rel))});
    if(u.origin!==host)return r.abort();
    const file=path.resolve(root,'.'+u.pathname);
    if(!file.startsWith(root+'/')||!fs.existsSync(file)||!fs.statSync(file).isFile())return r.abort();
    return r.fulfill({contentType:mime[path.extname(file)]||'application/octet-stream',body:fs.readFileSync(file)});
   });
   await page.goto(host+'/index.html#build-trade');
   await page.waitForFunction(()=>typeof VALUE_UNCERTAINTY==='object' && VALUE_UNCERTAINTY?.players?.['justin herbert']);
   await page.evaluate(({league,mine})=>{window.mergeLeagueRosters(league);window.mergeLiveRoster(mine);render();},input);
   await page.getByRole('button',{name:'Build Trade'}).click();
   const result=await page.evaluate(()=>{
      const x=[['A','justin herbert'],['B','julian love'],['B','tykee smith'],['B','treydan stukes']];
      for(const [side,k] of x){
        const p=PLAYER_DB[k];
        addPlayerAsset(side,titleCase(k),p.pos,p.age,p.role);
      }
      const stateBefore=JSON.stringify(state);
      const result=tradeRobustnessAssessment();
      if(stateBefore!==JSON.stringify(state))throw Error('sensitivity mutated the basket');
      return {r:result,values:[...state.A,...state.B].map(x=>x.value)};
   });
   assert.deepEqual(result.values,[5296,2902,4003,2234]);
   assert.equal(result.r.centerVerdict.label,'strong_b');
   assert.equal(result.r.outcome,'flipped_direction');
   assert.equal(result.r.witness.verdict.side,'A');
   assert.match(await page.locator('#tradeRobustnessLine').innerText(),/Sensitivity Fragile/);
   assert.match(await page.locator('#tradeRobustnessLine').innerText(),/package adjustment applies in this scenario/);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.deepEqual(errors,[]);
   console.log('PASS exact published sensitivity ranges and interior package witness at '+width+'px');
   await page.close();
  }
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
