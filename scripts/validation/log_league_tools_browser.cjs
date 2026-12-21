// Exercises the same standalone shell that Jekyll publishes as index.html.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const root=path.resolve(__dirname,'../..');
const source=fs.readFileSync(path.join(root,'log-tools.html'),'utf8').replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/,'');
const league_id='1326679131051532288';
const min=15;
const rosters=Array.from({length:12},(_,i)=>({
 league_id,roster_id:i+1,players:[String(i+1),String(i+101)],reserve:[],taxi:[]
}));
const league={league_id,season:'2026',roster_positions:['WR','BN'],scoring_settings:{rec:.5,rec_yd:.1,rec_td:6}};
const player=(id,yd)=>({player_id:String(id),week:16,season:'2026',season_type:'regular',category:'proj',
 game_id:'fixture',updated_at:1797868800000,stats:{rec:4,rec_td:0,rec_yd:yd},player:{first_name:'Receiver',last_name:String(id),fantasy_positions:['WR']}});
const fixture={
 ['/v1/league/'+league_id]:league,['/v1/league/'+league_id+'/rosters']:rosters,
 '/v1/state/nfl':{season:'2026',display_week:min,season_type:'regular'},
 '/projections/nfl/2026/16':[player(1,50),player(101,10),player(2,120),player(102,95)]
};
(async()=>{
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
try{
 for(const width of [320,390,1280]){
  const p=await browser.newPage({viewport:{width,height:800}});
  let dropIncoming=false;
  const failures=[],requested=[];p.on('pageerror',e=>failures.push(e.message));
  await p.clock.setFixedTime(new Date('2026-12-21T16:30:00Z'));
  await p.route('**/*',route=>{
   const u=new URL(route.request().url());requested.push(u.pathname);
   if(u.hostname==='calc.invalid'){
    if(u.pathname==='/index.html')return route.fulfill({contentType:'text/html',body:source});
    const f=path.join(root,u.pathname);if(fs.existsSync(f)&&fs.statSync(f).isFile())return route.fulfill({path:f});
   }
   if(u.hostname==='api.sleeper.app'&&fixture[u.pathname])
    return route.fulfill({json:dropIncoming&&u.pathname.startsWith('/projections/') ? fixture[u.pathname].filter(row=>row.player_id!=='2') : fixture[u.pathname],headers:{'Access-Control-Allow-Origin':'*'}});
   return route.abort();
  });
  await p.goto('https://calc.invalid/index.html?trade-trial=1#build-trade');
  await p.locator('[data-trade-id]').first().waitFor();
  assert.equal(new URL(p.url()).hash,'#trade-comps');
  assert.equal(new URL(p.url()).searchParams.has('trade-trial'),false);
  assert.equal(await p.getByRole('combobox',{name:'Sort'}).inputValue(),'old');
  assert.equal(await p.locator('[data-trade-id]').first().getAttribute('data-trade-id'),'1111360850427785216');
  await p.locator('[data-scored="95"]').waitFor();
  assert.equal(await p.locator('tr[data-team-id]').count(),12);
  assert(!requested.some(path=>path.startsWith('/v1/league')));
  assert(!requested.some(path=>/decision_trial|package_cutoff/.test(path)));
  assert.equal(await p.getByRole("link",{name:"Player Finder"}).count(),0);
  await p.getByRole('link',{name:'Lineup Impact'}).click();
  const teamA=p.locator('[name=teamA]'),teamB=p.locator('[name=teamB]');
  await p.waitForFunction(()=>!document.querySelector('[name=teamA]').disabled);
  await teamA.selectOption('1');await teamB.selectOption('2');
  await p.locator('[name=pickA]').selectOption('1');await p.locator('[name=pickB]').selectOption('2');
  await p.locator('[name=pickB]').selectOption('102');
  await p.getByRole('button',{name:'Compare lineups'}).click();
  const first=p.locator('#impactResults section').first();
  assert.match(await first.innerText(),/\+7.0 projected LOG pts/);
  assert.match(await first.innerText(),/Into lineup: Receiver 2/);
  assert.match(await first.innerText(),/Out of lineup: Receiver 1/);
  assert.match(await first.innerText(),/1 required cut/);
  assert.equal(await p.locator('#impactResults section').count(),2);
  await p.getByRole('button',{name:'Remove Receiver 102'}).click();
  assert.equal(await p.locator('#impactResults section').count(),0);
  await p.getByRole('button',{name:'Compare lineups'}).click();
  assert.match(await first.innerText(),/No cut required/);
  dropIncoming=true;
  await p.getByRole('button',{name:'Refresh projections'}).click();
  await p.getByRole('button',{name:'Compare lineups'}).click();
  assert.match(await p.locator('#impactStatus').innerText(),/Week 16 · No usable projection for Receiver 2/);
  const withheld=await first.innerText();
  assert.match(withheld,/Starter changes and points withheld/);
  assert.match(withheld,/No cut required/);
  assert.doesNotMatch(withheld,/projected LOG pts|Into lineup/);
  assert.equal(await p.evaluate(()=>window.PLAYER_DB),undefined);
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  await p.goto('https://calc.invalid/index.html?trade=1129450463738314752#trade-comps');
  await p.locator('[data-trade-id="1129450463738314752"]').waitFor();
  assert.equal(await p.locator('[data-trade-id]').count(),1);
  assert.deepEqual(failures,[]);
  console.log(width+'px: 95 graded receipts, team leaderboard, legacy routing, direct links, exact lineup changes and cuts, no pricing');
  await p.close();
 }
}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
