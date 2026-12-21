'use strict';
// Review diagnostic only. Never edits the checked-out calculator or creates deployable files.
const fs=require('fs'),path=require('path'),os=require('os'),assert=require('node:assert/strict'),vm=require('node:vm');
const [root,out]=process.argv.slice(2),date='2026-12-21',at='2026-12-21T06:29:00Z';
const {replay}=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
const srcs=['index.html','free-agent-board.html'], data=['data/league_rosters.json','data/my_roster.json'];
const original=Object.fromEntries(srcs.concat(data).map(p=>[p,fs.readFileSync(path.join(root,p))]));
const before=replay(root,date,at);
const mod=(s,a,b)=>{assert.equal(s.split(a).length,2,'pricing boundary drift: '+a);return s.replace(a,b);};
function shadow(s,all){
  const lo=s.indexOf('function playerValue(pos, age, role, name, sourceSleeperId=null){');
  const hi=s.indexOf('\n}',lo)+2;
  assert(lo>=0&&hi>lo);
  let m=s.slice(lo,hi);
  m=mod(m,`const rm = productionMultiplier(name || '', role);
  const normKey = normalizeName(name || '');
  const rawRm = PROD_MULT.hasOwnProperty(normKey) ? PROD_MULT[normKey] : null;
  const am = effectiveAgeMultiplier(pos, age, role, name, rm, rawRm, null, sourceSleeperId);`,`const normKey = normalizeName(name || '');
  const rawRm = PROD_MULT.hasOwnProperty(normKey) ? PROD_MULT[normKey] : null;
  const withoutRole = ${all?'Boolean(PLAYER_DB[normKey])':'Boolean(PLAYER_DB[normKey]) && Number.isFinite(rawRm) && rawRm > 0.15'};
  const rm = withoutRole ? (Number.isFinite(rawRm) ? Math.max(0.15,rawRm) : 0.15) : productionMultiplier(name || '', role);
  const am = effectiveAgeMultiplier(pos, age, withoutRole ? "RoleNeutralShadow" : role, name, rm, rawRm, null, sourceSleeperId);`);
  s=s.slice(0,lo)+m+s.slice(hi);
  return mod(s,'row.role !== role || !Number.isInteger(age) ||','(row.role !== role && role !== "RoleNeutralShadow") || !Number.isInteger(age) ||');
}
function integrity(z, frozenOnly){
 const byMode={}, pairs={};
 assert.deepEqual(z.ownerPolicy,before.ownerPolicy);
 for(const key of ['static','league','personal-first','league-first']){
   assert.equal(z[key].length,before[key].length);
   const moves=[];
   for(let i=0;i<z[key].length;i++){
    const a=before[key][i],b=z[key][i];
    for(const k of ['key','id','pos','age','role','positionWeight','birthDate','anchor','runtimeOnly','raw'])assert.equal(a[k],b[k],k);
    if(a.anchor!==null)assert.equal(a.fv,b.fv);
    if(frozenOnly&&!(a.raw>.15))assert.equal(a.fv,b.fv);
    if(a.fv!==b.fv)moves.push({key:a.key,id:a.id,pos:a.pos,role:a.role,raw:a.raw,before:a.fv,after:b.fv,delta:b.fv-a.fv});
   }
   byMode[key]=moves;
 }
 assert.deepEqual(byMode['league-first'],byMode.league);
 assert.deepEqual(byMode['league-first'],byMode['personal-first']);
 for(const r of before['league-first'])pairs[r.key]=r.fv;
 assert.equal(pairs['bryce young'],3946);
 const roster=new Map(z['league-first'].map(r=>[r.key,r.fv]));
 assert.equal(roster.get('bryce young'),3946);
 const overlaps=z.static.filter(r=>roster.get(r.key)!==r.fv).map(r=>r.key);
 return {sizes:Object.fromEntries(Object.entries(byMode).map(([k,v])=>[k,v.length])),moves:byMode['league-first'],overlaps};
}
function mutateOnlyLabels(html){
 const s=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
 const end=s.indexOf("\ndocument.getElementById('resetBtn')");assert(end>0);
 const nodes=new Map();
 class Clock extends Date{constructor(...v){super(...(v.length?v:[Date.parse(at)]));}static now(){return Date.parse(at);}}
 const c={Date:Clock,URLSearchParams,window:{location:{search:''}},roster:JSON.parse(original[data[0]]),personal:JSON.parse(original[data[1]]),
   document:{getElementById:k=>{if(!nodes.has(k))nodes.set(k,{dataset:{},style:{},setAttribute(){},focus(){}});return nodes.get(k);}},
   localStorage:{getItem:()=>null},console:{warn(){},log(){}}};
 const result=vm.runInNewContext(s.slice(0,end)+`
    render=()=>{};mergeLeagueRosters(roster);mergeLiveRoster(personal);
    Object.entries(PLAYER_DB).map(([k,row])=>{
      const keep=row.role, baseline=playerValueByKey(k);
      try{
        const results=Object.keys(ROLE_MULT).map(role=>{row.role=role;return [role,playerValueByKey(k)];});
        return {key:k,pos:row.pos,baseline,results,spread:Math.max(...results.map(x=>x[1]))-Math.min(...results.map(x=>x[1]))};
      }finally{row.role=keep;}
    })`,c);
 return JSON.parse(JSON.stringify(result));
}
const temp=fs.mkdtempSync(path.join(os.tmpdir(),'role-neutral-replay-'));
try{
 fs.mkdirSync(path.join(temp,'data'));
 for(const p of data)fs.writeFileSync(path.join(temp,p),original[p]);
 const result={status:'research_only',at,scope:before['league-first'].length,proposals:{}};
 for(const mode of ['measured_only_keep_legacy_holds','full_ablation_floor_not_recommended']){
   const all=mode.startsWith('full');
   for(const p of srcs)fs.writeFileSync(path.join(temp,p),shadow(original[p].toString(),all));
   const z=replay(temp,date,at);
   result.proposals[mode]=integrity(z,!all);
 }
 for(const [key,html] of Object.entries({current:original['index.html'].toString(),no_labels:shadow(original['index.html'].toString(),true)})){
   const r=mutateOnlyLabels(html).sort((a,b)=>b.spread-a.spread);
   assert.equal(r.length,before['league-first'].length);
   result[key]={sensitive:r.filter(x=>x.spread).length,bryce:r.find(x=>x.key==='bryce young'),top:r.filter(x=>x.spread).slice(0,16)};
   if(key==='current' && process.argv.includes('--full-board')){
      const m=new Map(r.map(x=>[x.key,x]));
      result.fullBoard=before['league-first'].map(x=>{
        const y=m.get(x.key);assert.equal(y.baseline,x.fv);
        return {...x,ifOnlyRoleChanges:Object.fromEntries(y.results),roleOnlySpread:y.spread};
      });
   }
 }
 assert.equal(result.no_labels.sensitive,0);
 for(const [p,b] of Object.entries(original))assert(fs.readFileSync(path.join(root,p)).equals(b));
 fs.writeFileSync(out,JSON.stringify(result,null,2)+'\n');
 console.log(Object.fromEntries(Object.entries(result.proposals).map(([k,v])=>[k,v.sizes])));
 console.log({sensitive:result.current.sensitive,removedSensitivity:result.no_labels.sensitive,bryce:result.current.bryce});
}finally{fs.rmSync(temp,{recursive:true,force:true});}
