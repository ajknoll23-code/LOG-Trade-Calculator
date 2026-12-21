'use strict';
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const {chromium}=require('playwright');
const [baseline,candidate]=process.argv.slice(2).map(x=>path.resolve(x));
const manifest=require(path.join(candidate,'research/reprice-first-three-dec21/CANDIDATE_REVIEW.json'));
const cases=[
 {key:'jahmyr gibbs',names:['Jahmyr Gibbs','Bryce Young','Justin Jefferson','Pat Freiermuth'],raw:[9497,9770],after:[9497,10083],bonuses:[0,9983.599543011715]},
 {key:'jahmyr gibbs vs Fields/Sanders',names:['Jahmyr Gibbs','Malachi Fields','Shedeur Sanders'],raw:[9497,2695],after:[9497,3046],bonuses:[0,7365.1147692585255]}
];
const types={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css'};
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/tmp/chromium',args:['--no-sandbox']});
 const checks=[];
 try{
 for(const [i,root] of [baseline,candidate].entries()){
  for(const width of [320,390,1280]){
   for(const c of cases){
    const p=await browser.newPage({viewport:{width,height:900}});const errs=[];
    p.on('pageerror',e=>errs.push(e.message));await p.clock.setFixedTime(new Date(manifest.clock));
    await p.route('**/*',r=>{
     const u=new URL(r.request().url());
     if(u.hostname!=='calc.test')return r.abort();
     const f=path.resolve(root,'.'+u.pathname);
     return f.startsWith(root+'/')&&fs.existsSync(f)&&fs.statSync(f).isFile()?r.fulfill({contentType:types[path.extname(f)]||'application/octet-stream',body:fs.readFileSync(f)}):r.abort();
    });
    await p.goto('https://calc.test/index.html#build-trade');
    await p.getByRole('button',{name:'Build Trade'}).click();
    const json=f=>JSON.parse(fs.readFileSync(path.join(root,f)));
    await p.evaluate(({league,mine})=>{window.mergeLeagueRosters(league);window.mergeLiveRoster(mine);render();},{league:json('data/league_rosters.json'),mine:json('data/my_roster.json')});
    for(const [idx,name] of c.names.entries()){
     const side=idx===0?'A':'B';
     await p.locator('.side-'+side.toLowerCase()+' .ui21-add-launcher-btn').filter({hasText:'Player'}).click();
     await p.locator('#pname-'+side).fill(name.slice(0,-2));
     await p.locator('#suggest-'+side+' .suggest-item').filter({hasText:name}).first().click();
    }
    const observed=await p.evaluate(()=>({
     raw:[sideTotal('A'),sideTotal('B')],
     bonus:tradeVerdictTotals().packageAdjustment?.adjustment||0,
     verdict:document.getElementById('verdictText').textContent,
     assets:[...state.A,...state.B].map(x=>[x.quoteSleeperId,x.value]),
    }));
    a.deepEqual(observed.raw,i?c.after:c.raw);
    a(Math.abs(observed.bonus-c.bonuses[i])<1e-7);
    a.equal(observed.verdict,i||c.names.length===3?'Strongly Favors Side A':'Fair Trade');
    a.deepEqual(errs,[]);
    checks.push({case:c.key,phase:i?'candidate':'baseline',width,...observed});
    await p.close();
   }
  }
 }
 }finally{await browser.close()}
 console.log(JSON.stringify({checks},null,2));
})().catch(e=>{console.error(e);process.exitCode=1});
