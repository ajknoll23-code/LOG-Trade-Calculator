'use strict';
// Shadow-only: prove exact raw-input/quote effects with no application write.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),vm=require('node:vm');
const assert=require('node:assert/strict'),crypto=require('node:crypto');
const [root,shadow,qty,at,capArg='0.35']=process.argv.slice(2);
const base=path.resolve(root),cap=Number(capArg);
assert([.15,.25,.35].includes(cap));
assert.match(at,/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/);
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
const sourcePaths=['index.html','free-agent-board.html','data/league_rosters.json','data/my_roster.json','data/players_cache.json'];
const pack=Object.fromEntries(sourcePaths.map(p=>[p,fs.readFileSync(path.join(base,p))]));
const source=pack['index.html'].toString();
const roster=JSON.parse(pack['data/league_rosters.json'].toString()), personal=JSON.parse(pack['data/my_roster.json'].toString());
const cacheDoc=JSON.parse(pack['data/players_cache.json'].toString()), cache=cacheDoc.players;
assert(cacheDoc._fetched_at*1000<=Date.parse(at)&&Date.parse(at)-cacheDoc._fetched_at*1000<=7*864e5);
const {replay}=require(path.join(base,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
const asOf=at.slice(0,10);
const original=replay(base,asOf,at);
const all=JSON.parse(fs.readFileSync(shadow,'utf8'));assert(all.floor_diagnostic&&all.cases.length>0);
const exact=JSON.parse(fs.readFileSync(qty,'utf8'));
const keys=new Map(original['league-first'].map(x=>[x.id,x]));
const f=original.static;
const held=[], pilot=[];
const ms=Date.parse(at);
class FrozenDate extends Date{
 constructor(...args){super(...(args.length?args:[ms]));}
 static now(){return ms;}
}
const inline=[...source.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=inline.indexOf("\ndocument.getElementById('resetBtn')");
assert.ok(end>0);
const nodes=new Map(),document={getElementById:id=>{
 if(!nodes.has(id))nodes.set(id,{dataset:{},style:{},setAttribute(){},focus(){}});
 return nodes.get(id);
}};
const probe=vm.runInNewContext(inline.slice(0,end)+`\n
 render=()=>{};
 mergeLeagueRosters(roster);
 mergeLiveRoster(personal);
 (k,guess)=>{
  const had=Object.hasOwn(PROD_MULT,k);
  const prev=PROD_MULT[k];
  try {
   PROD_MULT[k]=guess;
   return playerValueByKey(k);
  } finally {
   if(had)PROD_MULT[k]=prev;else delete PROD_MULT[k];
  }
 }`,{Date:FrozenDate,URLSearchParams,window:{location:{search:''}},document,roster,personal,
 localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
for(const r of all.cases)if(r.retained_after_adverse_checks){
 const orig=keys.get(r.id),c=cache[r.id];
 assert(orig?.key===r.player && orig.pos===r.LOG_pos && orig.fv===r.quote && orig.anchor===null &&
   orig.runtimeOnly&&orig.raw===null&&orig.productionMultiplier===.15);
 assert(!f.some(s=>s.key===r.player || s.id===r.id));
 if(!c||String(c.player_id)!==r.id||c.active!==true||c.status!=='Active'||
   !Array.isArray(c.fantasy_positions)||!c.fantasy_positions.includes(orig.pos)||
   (c.injury_status||'')!==''){
   held.push({id:r.id,key:r.player,reason:'unverified or nonempty current availability status',providerAvailability:c?.injury_status??null});continue;
 }
 const bound=orig.fv+Math.floor(orig.fv*cap);
 // Price movement uses the conservative 20% replacement stress and the
 // incumbent-retention 1/3, then is clipped using exact real quote output.
 const modeled=.15+(r.stress.adverse20.raw_target-.15)/3;
 assert(modeled>.15&&Number.isFinite(modeled));
 const goal=Math.min(bound,probe(r.player,modeled));
 if(goal<=orig.fv){held.push({id:r.id,key:r.player,reason:'no feasible improvement'});continue;}
 const hi=Math.max(.16,modeled);
 function edge(ok){
  let l=.15,h=hi;
  if(ok(probe(r.player,h)))return h;
  for(let i=0;i<44;i++){
   const m=(l+h)/2;
   if(ok(probe(r.player,m)))l=m;else h=m;
  }
  return (h+l)/2;
 }
 const raw=Number(((edge(x=>x<goal)+edge(x=>x<=goal))/2).toFixed(10));
 assert.equal(probe(r.player,raw),goal);
 pilot.push({id:r.id,key:r.player,pos:orig.pos,old:orig.fv,shadow:goal,raw,model_pos:r.NFL_model_pos,
   matched_active_games:r.n2026,verified_ppg:r.verified_ppg});
}
assert(pilot.length>0&&pilot.length<=11);
const registry="const PROD_MULT_DATA = {";
function patched(buf){
 const text=buf.toString();assert.equal(text.split(registry).length,2);
 const all=pilot.map(r=>" '"+r.key+"':"+r.raw+",").join("\n");
 for(const r of pilot)assert(!text.slice(text.indexOf(registry),text.indexOf('\n};',text.indexOf(registry))).includes("'"+r.key+"':"));
 return text.replace(registry,registry+'\n'+all);
}
const temp=fs.mkdtempSync(path.join(os.tmpdir(),'log-floor-pilot-'));
try{
 fs.mkdirSync(path.join(temp,'data'));
 for(const z of ['data/league_rosters.json','data/my_roster.json'])fs.writeFileSync(path.join(temp,z),pack[z]);
 for(const z of ['index.html','free-agent-board.html'])fs.writeFileSync(path.join(temp,z),patched(pack[z]));
 const next=replay(temp,asOf,at), allowed=new Map(pilot.map(x=>[x.id,x]));
 assert.deepEqual(next.ownerPolicy,original.ownerPolicy);
 for(const [k,before] of Object.entries(original)){
  const after=next[k];assert.equal(after.length,before.length);
  let n=0;
  for(let j=0;j<before.length;j++){
   const a=before[j],b=after[j],want=allowed.get(a.id);
   if(!want)assert.deepEqual(b,a,'unintended '+k+' '+a.key);
   else{
    assert(a.key===b.key&&a.pos===b.pos&&a.id===b.id&&a.birthDate===b.birthDate&&a.age===b.age&&a.role===b.role
          && a.anchor===b.anchor&&a.runtimeOnly===b.runtimeOnly);
    assert.equal(b.raw,want.raw);assert.equal(b.fv,want.shadow);n++;
   }
  }
  assert.equal(n,k==='static'?0:pilot.length);
 }
 for(const p of sourcePaths)assert.equal(sha(fs.readFileSync(path.join(base,p))),sha(pack[p]));
 const m=new Map(pilot.map(r=>[r.id,r.shadow]));
 const scenario=exact.verified_player_quotes.map(q=>({id:q.id,key:q.key,pos:q.pos,baseline:q.fv,
    floor_refresh:m.get(q.id)??q.fv}));
 assert.equal(scenario.filter(r=>r.baseline!==r.floor_refresh).length,pilot.length);
 console.log(JSON.stringify({status:'local_shadow_only_never_publish_the_synthetic_HTML',cap,asOf:at,chosen:pilot,held,scenario,
   warning:'Exact math and roster-order agreement are not proof of economic values.'},null,2));
}
finally{fs.rmSync(temp,{recursive:true,force:true});}
