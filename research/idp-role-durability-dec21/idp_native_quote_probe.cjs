'use strict';
const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('node:assert/strict');
const root=process.argv[2];
const at='2026-12-21T06:29:00Z',ms=Date.parse(at);
class Clock extends Date{constructor(...args){super(...(args.length?args:[ms]));}static now(){return ms;}}
const source=fs.readFileSync(path.join(root,'index.html'),'utf8');
const raw=[...source.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
const end=raw.indexOf("\ndocument.getElementById('resetBtn')");
const read=(x)=>JSON.parse(fs.readFileSync(path.join(root,x)));
const roster=read('data/league_rosters.json'),personal=read('data/my_roster.json');
const {replay}=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
const pre=replay(root,at.slice(0,10),at);
function ctx(mode){
 const nodes=new Map(),document={getElementById(k){if(!nodes.has(k))nodes.set(k,{dataset:{},style:{},setAttribute(){},focus(){}});return nodes.get(k);}};
 const h={static:'',league:'mergeLeagueRosters(roster);','personal-first':'mergeLiveRoster(personal);mergeLeagueRosters(roster);','league-first':'mergeLeagueRosters(roster);mergeLiveRoster(personal);'}[mode];
 return vm.runInNewContext(raw.slice(0,end)+
   '\nrender=()=>{};'+h+
   '\n({all:()=>Object.fromEntries(Object.keys(PLAYER_DB).map(k=>[k,playerValueByKey(k)])),v:(k,r)=>{const prev=PROD_MULT[k],has=Object.hasOwn(PROD_MULT,k);try{if(r!=null)PROD_MULT[k]=r;return playerValueByKey(k);}finally{if(has)PROD_MULT[k]=prev;else delete PROD_MULT[k];}},s:(k,v)=>{PROD_MULT[k]=v;},p:pickValue})',
   {Date:Clock,URLSearchParams,window:{location:{search:''}},document,roster,personal,localStorage:{getItem:()=>null},console:{warn(){},log(){}}});
}
const candidates=JSON.parse(process.argv[3]||'{"11752":1714}');
const q=pre['league-first'], report=[];
const cal=ctx('league-first'), modified={};
for(const [id,v] of Object.entries(candidates)){
 const rows=q.filter(r=>r.id===id);
 assert.equal(rows.length,1);
 const x=rows[0];
 assert(x.anchor===null&&x.raw===null&&x.runtimeOnly,'trial should only patch unpinned runtime floors');
 assert(Number.isSafeInteger(v) && v>=x.fv);
 const edge=(f)=>{let lo=.15,hi=1.55;for(let i=0;i<56;i++){const mid=(lo+hi)/2;if(f(cal.v(x.key,mid)))lo=mid;else hi=mid;}return hi;};
 const j=(edge(p=>p<v)+edge(p=>p<=v))/2;
 assert.equal(cal.v(x.key,j),v);
 modified[x.key]=j; report.push({id,key:x.key,old:x.fv,trial:v,raw:j});
}
const orders={};
for(const m of ['static','league','personal-first','league-first']){
 const core=ctx(m),a=core.all();
 for(const [key,j] of Object.entries(modified))if(key in a)core.s(key,j);
 const b=core.all(),diff=Object.keys(a).filter(k=>a[k]!==b[k]);
 const official=pre[m];assert.equal(Object.keys(a).length,official.length);
 for(const x of official)assert.equal(a[x.key],x.fv);
 assert.deepEqual(diff.sort(),report.filter(r=>r.key in a).map(r=>r.key).sort());
 for(const r of report)if(r.key in a)assert.equal(b[r.key],r.trial);
 if(a['alex anzalone']!=null)assert.equal(a['alex anzalone'],b['alex anzalone']);
 orders[m]=diff;
}
console.log(JSON.stringify({review_only:true,report,orders,picks:[4,5,6].map(r=>[r,...['early','mid','late'].map(s=>cal.p(r,s,'2027'))])}));
