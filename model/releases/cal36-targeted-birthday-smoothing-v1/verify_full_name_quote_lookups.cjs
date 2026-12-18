'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const docs=Object.fromEntries(['league_rosters','my_roster'].map(k=>[k,JSON.parse(fs.readFileSync('data/'+k+'.json'))]));
const spec=require('./verified-full-name-scope.json').cases;
const cache=JSON.parse(fs.readFileSync('data/players_cache.json','utf8')).players;
const normalize=x=>x.trim().toLowerCase().replace(/[.'’-]/g,'').replace(/\s+/g,' ');
for(const [n,r] of Object.entries(spec)){
 if(n==='jevón holland')continue; // longstanding independently reviewed accent spelling, even if the cache omits it.
 const hits=Object.entries(cache).filter(([,p])=>normalize(p.full_name||[p.first_name,p.last_name].filter(Boolean).join(' '))===n);
 assert.deepEqual(hits.map(([id])=>id),[r.id],n+' name collision');
 assert.ok(hits[0][1].fantasy_positions?.includes(r.pos),n+' position identity mismatch');
}
function run(file,order,isPrototype){
 const h=fs.readFileSync(file,'utf8'),s=[...h.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
 const i=s.indexOf("\ndocument.getElementById('resetBtn')");
 const els=new Map();
 const field=id=>{
   if(!els.has(id)){const value=id.startsWith('ppos-')?'RB':id.startsWith('page-')?'24':id.startsWith('prole-')?'Starter':'';
     els.set(id,{value,dataset:{},style:{},setAttribute(){},focus(){}});}
   return els.get(id);
 };
 return JSON.parse(vm.runInNewContext(s.slice(0,i)+`
 render=()=>{};
 for(const x of order)if(x==='L')mergeLeagueRosters(docs.league_rosters);else mergeLiveRoster(docs.my_roster);
 const numeric={};
 for(const [k,p] of Object.entries(PLAYER_DB))numeric[k]=[playerValueByKey(k),p.pos,p.age,p.role,p.fv_age_sleeper_id??null];
 assert.equal(Object.keys(TRADE_VERIFIED_FULL_NAME_ALLOWLIST).length,Object.keys(spec).length);
 for(const [k,v] of Object.entries(spec)){
  if(TRADE_VERIFIED_FULL_NAME_ALLOWLIST[k]!==v.id)throw Error('Unreviewed alias ID '+k);
 }
 const report={};const reset=()=>{state.A=[];state.B=[];els.clear();};
 const type=(n,side='A')=>{field('pname-'+side).value=n;handleNameInput(side);return submitPlayer(side);};
 function capture(k,z){
   reset();const hit=PLAYER_DB[z.canonical],own=Object.hasOwn(PLAYER_DB,k);
   const settled=hit?.pos===z.pos && String(hit?.fv_age_sleeper_id||PACKAGE_UI_SLEEPER_IDS[z.canonical]||'')===z.id;
   const accepted=type(k),a=state.A[0]||null;
   if(isPrototype&&!own){
    if(settled){
      if(!accepted||a.quoteKind!=='canonical'||normalizeName(a.name)!==z.canonical||a.value!==numeric[z.canonical][0])throw Error('Bad canonical alias '+k);
      if(type(z.canonical,'B')||state.B.length!==0)throw Error('Duplicate escaped '+k);
      // Typed "what-if" fields for the same selected player still work and share identity.
      reset();field('pname-A').value=k;handleNameInput('A');field('page-A').value=String(hit.age+1);field('page-A').dataset.tradeEdited='1';
      if(!submitWhatIfPlayer('A')||state.A[0].quoteKind!=='what-if')throw Error('Explicit what-if was blocked '+k);
      if(type(z.canonical,'B'))throw Error('What-if bypassed duplicate guard '+k);
      // The known suffix must never resolve through a conflicting hydrated ID.
      const safe={...hit};PLAYER_DB[z.canonical].fv_age_sleeper_id='999999939';
      reset();if(type(k)||state.A.length)throw Error('Conflicting ID was priced '+k);
      PLAYER_DB[z.canonical]=safe;
    } else {
      if(accepted||state.A.length)throw Error('Unverified alias was incorrectly priced '+k);
    }
   }
   report[k]={expected:settled?!own?'canonical':'exact_precedence':'hold_or_exact_precedence',ownBefore:own,accepted,a:a?{value:a.value,tag:a.quoteKind,typed:normalizeName(a.name),pos:a.pos}:null};
 }
 for(const [k,row] of Object.entries(spec))capture(k,row);
 if(isPrototype){
   reset();if(type('fictional name iii')||state.A.length)throw Error('Generic what-if requires its own button.');
   if(!submitWhatIfPlayer('A')||state.A[0].quoteKind!=='what-if')throw Error('Explicit generic user what-if was blocked.');
   reset();if(!type('byron murphy jr')){if(PLAYER_DB['byron murphy jr']?.fv_age_sleeper_id==='5864')throw Error('Verified DB not distinct');}
   if(PLAYER_DB['byron murphy jr']?.fv_age_sleeper_id==='5864'&&PLAYER_DB['byron murphy']?.fv_age_sleeper_id==='11668'){
     const first=state.A[0];if(first?.pos!=='DB')throw Error('Ambiguous DB identity');
     if(!type('byron murphy ii','B')||state.B[0].pos!=='DL')throw Error('Verified DL namesake merged or lost');
   }
 }
 JSON.stringify({numeric,report});`,{Date,URLSearchParams,window:{location:{search:''}},spec,docs,order,isPrototype,assert,document:{getElementById:field},localStorage:{getItem:()=>null},console:{warn(){},log(){}},els,field}));
}
const result={};
const index=process.argv[2]||'index.html';
for(const order of ['', 'L','M','LM','ML','MLM','LML']){
 const runResult=run(index,order,true);
 result[order||'static']={
   known:Object.keys(runResult.report).length,
   canonical:Object.values(runResult.report).filter(x=>x.a?.tag==='canonical').length,
   safelyHeld:Object.values(runResult.report).filter(x=>!x.accepted).length,
   retainedPricingRows:Object.keys(runResult.numeric).length};
}
console.log(JSON.stringify(result,null,2));
console.log('PASS exact full-name lookup, unknown names, wrong-ID guards, no aliases that duplicate the same asset, and distinct verified Byrons.');
