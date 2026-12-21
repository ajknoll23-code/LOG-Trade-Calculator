'use strict';
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict');
const {chromium}=require('playwright');
const root=path.resolve(process.argv[2]||path.join(__dirname,'../..'));
const m=require('./CANDIDATE_REVIEW.json'), types={'.html':'text/html','.json':'application/json','.js':'text/javascript','.css':'text/css'};
const json=f=>JSON.parse(fs.readFileSync(path.join(root,f)));
(async()=>{
const b=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/tmp/chromium',args:['--no-sandbox']});
try{
 for(const w of [320,390,1280]){
  const p=await b.newPage({viewport:{width:w,height:900}});const errs=[];p.on('pageerror',e=>errs.push(e.message));
  await p.clock.setFixedTime(new Date(m.clock));
  await p.route('**/*',r=>{
   const u=new URL(r.request().url());
   if(u.hostname!=='calc.test')return r.abort();
   const f=path.resolve(root,'.'+u.pathname);
   return f.startsWith(root+'/')&&fs.existsSync(f)&&fs.statSync(f).isFile()?r.fulfill({contentType:types[path.extname(f)]||'application/octet-stream',body:fs.readFileSync(f)}):r.abort();
  });
  await p.goto('https://calc.test/index.html#build-trade');
  await p.getByRole('button',{name:'Build Trade'}).click();
  const expected=Object.entries(m.selected);
  const price=()=>p.evaluate(items=>items.map(([k])=>playerValueByKey(k)),expected);
  a.deepEqual(await price(),expected.map(([,x])=>x.target));
  await p.evaluate(({league,mine})=>{window.mergeLeagueRosters(league);window.mergeLiveRoster(mine);render();},{league:json('data/league_rosters.json'),mine:json('data/my_roster.json')});
  a.deepEqual(await price(),expected.map(([,x])=>x.target));
  for(const [side,key,label] of [['A','bryce young','Bryce Young'],['B','malachi fields','Malachi Fields'],['B','deion burks','Deion Burks']]){
   await p.locator('.side-'+side.toLowerCase()+' .ui21-add-launcher-btn').filter({hasText:'Player'}).click();
   await p.locator('#pname-'+side).fill(label.slice(0,-2));
   await p.locator('#suggest-'+side+' .suggest-item').filter({hasText:label}).first().click();
   const item=m.selected[key], row=p.locator('#sidesWrap .asset-row').filter({hasText:label}).first();
   a((await row.locator('.asset-value').innerText()).includes(item.target.toLocaleString('en-US')));
  }
  const actual=await p.evaluate(()=>[...state.A,...state.B].map(x=>[x.quoteSleeperId,x.value]));
  a.deepEqual(actual,[['9228',4259],['13285',1355],['13333',1325]]);
  await p.evaluate(e=>{
   const old=new Map(e.map(([,v])=>[v.id,v.before]));
   for(const s of ['A','B'])state[s]=state[s].map(x=>({...x,value:old.get(x.quoteSleeperId)}));
   render();
  },expected);
  const btn=p.locator('#refreshSavedPlayerQuotes');
  a(await btn.isVisible());await btn.click();
  a.deepEqual(await p.evaluate(()=>[...state.A,...state.B].map(x=>[x.quoteSleeperId,x.value])),actual);
  a.match(await p.locator('#savedQuoteActionStatus').textContent(),/Updated 3 saved player values together/);
  a.deepEqual(errs,[]);
  console.log('PASS exact named quote form and atomic saved-trade refresh',w);
  await p.close();
 }
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
