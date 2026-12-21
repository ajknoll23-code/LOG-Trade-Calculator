'use strict';
// Read-only native RB branch stress. Does not touch role fallback or Elite production floor.
const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('node:assert/strict');
const root=process.argv[2], at='2026-12-21T06:29:00Z',ms=Date.parse(at);
class Clock extends Date{constructor(...args){super(...(args.length?args:[ms]));}static now(){return ms;}}
const src=fs.readFileSync(path.join(root,'index.html'),'utf8');
const raw=[...src.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
const end=raw.indexOf("\ndocument.getElementById('resetBtn')");assert(end>0);
const read=(x)=>JSON.parse(fs.readFileSync(path.join(root,x)));
const roster=read('data/league_rosters.json'),personal=read('data/my_roster.json');
const {replay}=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
const pre=replay(root,at.slice(0,10),at);
function probe(mode){
 const nodes=new Map(),document={getElementById(k){if(!nodes.has(k))nodes.set(k,{dataset:{},style:{},setAttribute(){},focus(){}});return nodes.get(k);}};
 const h={static:'',league:'mergeLeagueRosters(roster);','personal-first':'mergeLiveRoster(personal);mergeLeagueRosters(roster);','league-first':'mergeLeagueRosters(roster);mergeLiveRoster(personal);'}[mode];
 return vm.runInNewContext(raw.slice(0,end)+'\nrender=()=>{};'+h+
   "\n(()=>{const old=ageMultiplier,oldCont=rbContinuousAgeMultiplier;const s=x=>{x=Math.max(0,Math.min(1,x));return x*x*(3-2*x);};"+
   "const mod=(a,r,strength)=>1+strength*s((25-a)/4)*s((r-.35)/.75);"+
   "return {picks:()=>Object.fromEntries([1,2,3,4,5,6].flatMap(r=>['early','mid','late'].map(sl=>[r+sl,pickValue(r,sl,'2027')]))),"+
   "age:(a,role,prod,r)=>rbContinuousAgeMultiplier(a,role,prod,r),"+
   "neutral:(a,prod,r,strength)=>old('RB',Math.floor(a),'Measured',prod,r)*(1-a%1)*mod(a,r,strength)+old('RB',Math.ceil(a),'Measured',prod,r)*(a%1)*mod(a,r,strength),"+
   "read:(amp)=>{ if(amp!=null){"+
   "ageMultiplier=(pos,age,role,rp,raw)=>pos!=='RB'||!Number.isFinite(raw)||raw<=.15?old(pos,age,role,rp,raw):old(pos,age,'Measured',rp,raw)*mod(age,raw,amp);"+
   "rbContinuousAgeMultiplier=(age,role,rp,raw)=>!Number.isFinite(raw)||raw<=.15||!Number.isFinite(age)?oldCont(age,role,rp,raw):("+
   "old('RB',Math.floor(age),'Measured',rp,raw)*(1-age%1)+old('RB',Math.ceil(age),'Measured',rp,raw)*(age%1))*mod(age,raw,amp);"+
   "} try{return Object.fromEntries(Object.keys(PLAYER_DB).map(k=>[k,playerValueByKey(k)]));}finally{ageMultiplier=old;rbContinuousAgeMultiplier=oldCont;} } };})()",
   {Date:Clock,URLSearchParams,window:{location:{search:''}},document,roster,personal,localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
}
const opts=[[0,'remove_age_bonus'],[.10,'smooth10'],[.25,'smooth25']];
const report={};
for(const mode of ['static','league','personal-first','league-first']){
 const e=probe(mode), old=e.read(null);assert.equal(Object.keys(old).length,pre[mode].length);
 for(const q of pre[mode])assert.equal(old[q.key],q.fv);
 const prevPick=e.picks(), res={};
 const ranks=(keys,quotes)=>Object.fromEntries(keys.map(k=>[k,1+keys.filter(j=>quotes[j]>quotes[k]).length]));
 const rb=pre[mode].filter(q=>q.pos==='RB').map(q=>q.key),oldRanks=ranks(rb,old);
 for(const [amp,key] of opts){
   const val=e.read(amp),ranks2=ranks(rb,val);const moves=[];
   for(const q of pre[mode]){
     if(q.pos!=='RB'||q.anchor!==null||q.raw===null||q.raw<=.15)assert.equal(val[q.key],old[q.key],q.key);
     if(val[q.key]!==old[q.key])moves.push({key:q.key,id:q.id,old:old[q.key],new:val[q.key],delta:val[q.key]-old[q.key],oldRank:oldRanks[q.key],newRank:ranks2[q.key],raw:q.raw,role:q.role});
   }
   assert.deepEqual(e.picks(),prevPick);
   const flips=rb.reduce((sum,k,i)=>sum+rb.slice(i+1).filter(j=>(old[k]-old[j])*(val[k]-val[j])<0).length,0);
   res[key]={nRB:rb.length,changed:moves.length,pairReversals:flips,moves:moves.sort((a,b)=>Math.abs(b.delta)-Math.abs(a.delta))};
 }
 report[mode]=res;
}
for(const key of opts.map(x=>x[1])){
 assert.deepEqual(report.league[key],report['personal-first'][key]);assert.deepEqual(report.league[key],report['league-first'][key]);
 const hydr=new Map(report.league[key].moves.map(r=>[r.key,r.new]));
 const exactPre=new Map(pre.league.map(r=>[r.key,r.fv]));
 assert(pre.static.every(r=>(report.static[key].moves.find(z=>z.key===r.key)?.new??r.fv)===(hydr.get(r.key)??exactPre.get(r.key))));
}
const p=probe('league-first'), table=[];
for(const a of [21,22,23,24,24.99,25,25.01,26])for(const r of [.649999,.650001,1.1]){
 const oldE=p.age(a,'Elite',r,r),oldS=p.age(a,'Starter',r,r);
 table.push({a,r,oldE,oldS,smooth10:p.neutral(a,r,r,.10),smooth25:p.neutral(a,r,r,.25)});
}
console.log(JSON.stringify({review_only:true,report,table},null,2));
