'use strict';
// Build temporary exact-identity reprices and compare every quote. No live files
// or derived artifacts are written. Inverting a mathematical quote does not
// establish the price from data; the scenario targets are separate research.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),vm=require('node:vm'),a=require('node:assert/strict');
const [root,out]=process.argv.slice(2).map(x=>path.resolve(x));
const config=require('./NAMED_SCENARIOS.json'),t=config.as_of,ms=Date.parse(t);
const app=['index.html','free-agent-board.html'];
const data=['data/league_rosters.json','data/my_roster.json'];
const inputs=Object.fromEntries([...app,...data].map(p=>[p,fs.readFileSync(path.join(root,p))]));
const {replay}=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
const before=replay(root,t.slice(0,10),t);
a.equal(before.static.length,565);a.equal(before['league-first'].length,661);
const rows=before['league-first'],idx=new Map(rows.map(x=>[x.key,x]));
for(const [name,[id,pos,original]] of Object.entries({...config.players,...config.holds})){
 const x=idx.get(name);
 a.deepEqual([x.id,x.pos,x.fv,x.anchor],[id,pos,original,null],name);
 a.equal(rows.filter(x=>x.id===id).length,1,'exact current distinction for '+name);
}
const html=inputs['index.html'].toString();
const src=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=src.indexOf("\ndocument.getElementById('resetBtn')");a(end>0);
class Clock extends Date{constructor(...z){super(...(z.length?z:[ms]));}static now(){return ms;}}
const nodes=new Map(),ctx={Date:Clock,URLSearchParams,window:{location:{search:''}},
 document:{getElementById:k=>{if(!nodes.has(k))nodes.set(k,{dataset:{},style:{},setAttribute(){},focus(){}});return nodes.get(k);}},
 roster:JSON.parse(inputs[data[0]]),personal:JSON.parse(inputs[data[1]]),
 localStorage:{getItem:()=>null},console:{warn(){},log(){}}};
const quote=vm.runInNewContext(src.slice(0,end)+`
 render=()=>{};mergeLeagueRosters(roster);mergeLiveRoster(personal);
 (k,r)=>{const original=PROD_MULT[k],had=Object.hasOwn(PROD_MULT,k);
 try{if(r!==null)PROD_MULT[k]=r;return playerValueByKey(k);}
 finally{if(had)PROD_MULT[k]=original;else delete PROD_MULT[k];}}`,ctx);
const numeric={};
for(const [key,[id,pos,old,target]] of Object.entries(config.players)){
 a.equal(quote(key,null),old);
 const firstAt=v=>{
   let lo=.15,hi=1.55;
   for(let i=0;i<55;i++){const x=(lo+hi)/2;if(quote(key,x)<v)lo=x;else hi=x;}
   return hi;
 };
 const value=Number(((firstAt(target)+firstAt(target+1))/2).toFixed(12));
 a.equal(quote(key,value),target,key);
 numeric[key]={id,pos,old,target,raw_test_coordinate:value};
}
function patch(input,caseKeys){
 const marker='const PROD_MULT_DATA = {',s=input.toString();a.equal(s.split(marker).length,2);
 const [a0,a1]=s.split(marker),i=a1.indexOf('\n};');a(i>0);
 let table=a1.slice(0,i);
 for(const k of caseKeys){
  const token="'"+k+"':",at=table.indexOf(token),raw=numeric[k].raw_test_coordinate;
  if(at<0){table='\n '+token+raw+','+table;continue;}
  a.equal(table.indexOf(token,at+token.length),-1);
  const b=table.slice(at+token.length);
  a(/^\s*-?\d+(?:\.\d+)?\s*,/.test(b));
  table=table.slice(0,at)+token+raw+b.replace(/^\s*-?\d+(?:\.\d+)?(?=\s*,)/,'');
 }
 return a0+marker+table+a1.slice(i);
}
const modes=['static','league-first','league','personal-first'],proof={};
const scratch=fs.mkdtempSync(path.join(os.tmpdir(),'log-named-review-'));
try{
 fs.mkdirSync(path.join(scratch,'data'));
 for(const p of data)fs.writeFileSync(path.join(scratch,p),inputs[p]);
 for(const [name,caseKeys] of Object.entries(config.scenarios)){
  for(const p of app)fs.writeFileSync(path.join(scratch,p),patch(inputs[p],caseKeys));
  const post=replay(scratch,t.slice(0,10),t);
  a.deepEqual(post.ownerPolicy,before.ownerPolicy);
  const changes={};
  for(const mode of modes){
   a.equal(post[mode].length,before[mode].length);
   changes[mode]=[];
   for(let i=0;i<before[mode].length;i++){
    const original=before[mode][i],item=post[mode][i],k=item.key;
    if(!caseKeys.includes(k)){a.deepEqual(item,original);continue;}
    const target=numeric[k].target;
    a.equal(item.fv,target,'quote parity '+mode+' '+k);
    for(const f of ['key','pos','age','role','positionWeight','birthDate','anchor','runtimeOnly'])a.equal(item[f],original[f],f);
    if(mode!=='static')a.equal(item.id,numeric[k].id);
    changes[mode].push(k);
   }
   a.equal(changes[mode].length,caseKeys.length-(mode==='static'&&caseKeys.includes('jeremiah trotter jr')?1:0),mode);
  }
  proof[name]=changes;
 }
 for(const p of [...app,...data])a(fs.readFileSync(path.join(root,p)).equals(inputs[p]));
 const counts=new Map();for(const r of rows)counts.set(r.id,(counts.get(r.id)||0)+1);
 const stress=rows.filter(r=>r.id&&counts.get(r.id)===1).map(r=>({
   id:r.id,key:r.key,pos:r.pos,baseline:r.fv,
   ...Object.fromEntries(Object.entries(config.scenarios).map(([s,ks])=>[s,ks.includes(r.key)?numeric[r.key].target:r.fv]))
 }));
 a.equal(stress.length,653);
 fs.mkdirSync(out);
 fs.writeFileSync(path.join(out,'native.json'),JSON.stringify({purpose:config.purpose,as_of:t,numeric,proof},null,2)+'\n');
 fs.writeFileSync(path.join(out,'stress.json'),JSON.stringify(stress)+'\n');
 console.log('Native room-wide exact-ID review passed with unchanged holds; no files went live.');
}finally{fs.rmSync(scratch,{recursive:true,force:true});}
