'use strict';
const {chromium}=require('playwright'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=process.argv[2]||'.';
const fixture=process.argv[3]||root;
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
async function open(browser,width){
 const p=await browser.newPage({viewport:{width,height:820},timezoneId:'America/Phoenix'});
 const errors=[];p.on('pageerror',e=>errors.push(e.message));
 await p.clock.setFixedTime(new Date('2026-12-18T00:15:00Z'));
 await p.route('**/*',async r=>{
  const name=new URL(r.request().url()).pathname;
  if(name==='/index.html')return r.fulfill({contentType:'text/html',body:html});
  const set={'/data/league_rosters.json':'data/league_rosters.json','/data/my_roster.json':'data/my_roster.json','/scripts/team_utility_projection_runtime.js':'scripts/team_utility_projection_runtime.js'};
  const suffix=Object.keys(set).find(k=>name.endsWith(k));
  if(suffix)return r.fulfill({path:path.join(fixture,set[suffix]),headers:{'access-control-allow-origin':'*'}});
  return r.abort();
 });
 await p.goto('https://quote-entry.invalid/index.html',{waitUntil:'domcontentloaded'});
 await p.waitForFunction(()=>Object.keys(LEAGUE_ROSTERS).length===12);
 return {p,errors};
}
async function type(p, side, name){
 const button=p.locator(`.ui21-add-launcher-btn[data-ui21-side=${side}][data-ui21-mode=player]`);
 if(await button.getAttribute('aria-pressed')!=='true')await button.click();
 await p.locator('#pname-'+side).fill(name);
}
const last=(p,s='A')=>p.evaluate(s=>state[s].at(-1)||null,s);
async function run(){
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH,args:['--no-sandbox']});
 try{
   for(const width of [360,393,1280]){
    const {p,errors}=await open(browser,width);
    try{
      const form=p.locator('#pf-A');
      const add=p.locator('#pf-A + .player-submit');
      const scenario=p.locator('#pf-A ~ .player-what-if-submit');
      await type(p,'A','Chris Godwn Jr.');
      await add.click();
      assert.equal(await last(p),null);
      assert.equal(await form.isVisible(),true);
      assert.match(await p.locator('#matchTag-A').innerText(),/No exact match/);
      await p.locator('#suggest-A button[data-key="chris godwin"]').click();
      assert.equal((await last(p)).value,1910);
      assert.equal((await last(p)).quoteKind,'canonical');
      await p.locator('#resetBtn').click();
      await type(p,'A','Chris Godwn Jr.');await scenario.click();
      assert.equal((await last(p)).value,4895);
      assert.equal((await last(p)).quoteKind,'what-if');
      assert.equal(await p.getByText('What-if quote',{exact:true}).count(),1);
      await p.locator('#resetBtn').click();
      await type(p,'A','Chris Godwin Jr.');await form.locator('#page-A').fill('31');
      await add.click();assert.equal(await last(p),null);
      await scenario.click();assert.equal((await last(p)).quoteKind,'what-if');
      assert.equal((await last(p)).age,31);
      await p.locator('#resetBtn').click();
      await type(p,'A','Chris Godwin Jr.');await add.click();
      assert.equal((await last(p)).value,1910);
      assert.equal((await last(p)).quoteKind,'canonical');
      await type(p,'B','Chris Godwin');await p.locator('#pf-B + .player-submit').click();
      assert.equal(await last(p,'B'),null);
      assert.deepEqual(errors,[]);
      console.log(width+'px: blocked typo, selected real quote, opted into custom quote, preserved exact quote and duplicate guard');
    }finally{await p.close();}
   }
 }finally{await browser.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1});
