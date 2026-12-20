// Replays the public entry point, including its separate roster overlay script.
// On GitHub use a fully checked out base revision or supply the exact baseline files.
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const {chromium}=require('playwright');
const root=path.resolve(__dirname,'../..');
const baseline=process.env.TRADE_PRICE_BASELINE||'6e6f348ca20a171c0765c97097495b7f63b44eb1';
const files=['index.html','scripts/team_utility_projection_runtime.js'];
const read=(file,base)=>!base&&file==='index.html'&&process.env.TRADE_PRICE_CANDIDATE?fs.readFileSync(process.env.TRADE_PRICE_CANDIDATE,'utf8'):base?execFileSync('git',['show',baseline+':'+file],{cwd:root,maxBuffer:8*1024*1024,encoding:'utf8'}):fs.readFileSync(path.join(root,file),'utf8');
const league=JSON.parse(fs.readFileSync(path.join(root,'data/league_rosters.json')));
const mine=JSON.parse(fs.readFileSync(path.join(root,'data/my_roster.json')));
const day='2026-12-20T00:00:00Z';
const runtimeAllowed=new Map(Object.entries({'mason rudolph':[7150,1073],'jawhar jordan':[885,604],'will shipley':[1077,734],'jaylen wright':[1077,734],'raheim sanders':[1077,734],'james conner':[668,455]}));
const ageRelease=require('../../model/releases/dec20-verified-whole-year-age-inputs/receipt.json');
const ageAllowed=new Map(Object.entries(ageRelease.players).filter(([,r])=>r.league_first_fv[0]!==r.league_first_fv[1])
 .map(([key,r])=>[key,r.league_first_fv]));
const testCase=process.env.TRADE_PRICE_CASE||'full-audit';
if(!['full-audit','runtime-only','age-only'].includes(testCase))throw Error('Unsupported quote audit fixture');
function expected(order){
 const map=new Map();
 if(order&&testCase!=='age-only')for(const pair of runtimeAllowed)map.set(...pair);
 if(testCase!=='runtime-only')for(const pair of ageAllowed)map.set(...pair);
 return map;
}
async function board(browser,base,order){
 const page=await browser.newPage();
 const errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.addInitScript(day=>{
  const Original=Date,epoch=Original.parse(day);
  globalThis.Date=class extends Original{constructor(...args){super(...(args.length?args:[epoch]));}static now(){return epoch;}};
 },day);
 await page.route('**/*',route=>{
  const p=new URL(route.request().url());
  const f=p.pathname.slice(1);
  if(p.hostname==='quote-audit.invalid'&&files.includes(f))return route.fulfill({contentType:f.endsWith('.html')?'text/html':'text/javascript',body:read(f,base)});
  return route.abort();
 });
 await page.goto('https://quote-audit.invalid/index.html',{waitUntil:'load'});
 await page.waitForFunction(()=>window.TD_RUNTIME_PLAYER_VALUE_GUARD?.marker);
 const outcome=await page.evaluate(({order,league,mine})=>{
  render=()=>{};
  for(const mode of order) if(mode==='L')window.mergeLeagueRosters(league);else window.mergeLiveRoster(mine);
  return Object.fromEntries(Object.keys(PLAYER_DB).map(key=>[key,playerValueByKey(key)]));
 },{order,league,mine});
 assert.deepEqual(errors,[]);
 await page.close();
 return outcome;
}
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',args:['--no-sandbox']});
 try{
  const details=[];
  for(const order of ['', 'L','ML','LM']){
   const a=await board(browser,true,order),b=await board(browser,false,order);
   assert.deepEqual(Object.keys(a),Object.keys(b));
   const changed=Object.keys(a).filter(k=>a[k]!==b[k]).sort();
   details.push({order:order||'static',players:Object.keys(a).length,changed:changed.map(k=>[k,a[k],b[k]])});
   const allowed=expected(order);
   assert.deepEqual(changed,[...allowed.keys()].sort());
   for(const k of changed)assert.deepEqual([a[k],b[k]],allowed.get(k));
  }
  console.log(JSON.stringify(details));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
