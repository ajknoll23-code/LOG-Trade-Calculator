'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'../..'), ms=Date.parse('2026-12-21T06:29:00Z');
const src=[...fs.readFileSync(path.join(root,'index.html'),'utf8').matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=src.indexOf("\ndocument.getElementById('resetBtn')");assert(end>0);
class Frozen extends Date{
 constructor(...x){super(...(x.length?x:[ms]));}
 static now(){return Frozen._testNow??ms;}
}
const nodes=new Map(),document={getElementById:id=>{if(!nodes.has(id))nodes.set(id,{dataset:{},style:{},setAttribute(){},focus(){}});return nodes.get(id);}};
const run=(js,order='LM')=>JSON.parse(vm.runInNewContext(src.slice(0,end)+`
 render=()=>{};
 for(const c of order)if(c==='L')mergeLeagueRosters(league);else mergeLiveRoster(mine);
 JSON.stringify((()=>{${js}})());
`,{order,Date:Frozen,URLSearchParams,window:{location:{search:''}},document,
  league:JSON.parse(fs.readFileSync(path.join(root,'data/league_rosters.json'))),
  mine:JSON.parse(fs.readFileSync(path.join(root,'data/my_roster.json'))),
  localStorage:{getItem:()=>null},console:{warn(){},log(){}}}));
test('all canonical loaded prices ignore editorial label-only edits',()=>{
 const n=run(`
  let n=0;
  for(const [k,p] of Object.entries(PLAYER_DB)){
    const v=playerValueByKey(k), orig=p.role;
    for(const tag of Object.keys(ROLE_MULT)){
      p.role=tag;
      if(playerValueByKey(k)!==v)throw Error(k+': label-only edit changed FV');
      n++;
    }
    p.role=orig;
  }
  return {n, roster:Object.keys(PLAYER_DB).length};
 `);
 assert.equal(n.n,n.roster*7);
 assert.ok(n.roster>=565);
});
test('stale or mismatched evidence does not retire a prior; raw steps stay monotone and what-if assumptions remain available',()=>{
 const z=run(`
 const k='emmett johnson', row=PLAYER_DB[k], id='13337';
 const q=(i=id)=>playerValue(row.pos,row.age,row.role,titleCase(k),i);
 const base=q(), wrong=q('9228');
 const forward=[];
 for(const s of [.15,.150001,.151,.18,.22,.24,.3]){PROD_MULT[k]=s;forward.push(q());}
 PROD_MULT[k]=.16;
 const receipt={id,pos:'RB',observedRaw:.16,reviewedAt:'2026-12-21T06:29:01Z',receipt:'a'.repeat(64)};
 const prior=LOG_NUMERIC_CARRYFORWARDS_V1[k];
 const rejected=[
   !quotePricePriorRetired(prior,{...receipt,reviewedAt:'2026-12-21T06:29:00Z'},'RB',.16,Date.now()+1000),
   !quotePricePriorRetired(prior,receipt,'RB',.16),
   !quotePricePriorRetired(prior,{...receipt,id:'9228'},'RB',.16,Date.now()+1000),
   !quotePricePriorRetired(prior,{...receipt,observedRaw:.17},'RB',.16,Date.now()+1000),
   !quotePricePriorRetired(prior,{...receipt,receipt:'unknown'},'RB',.16,Date.now()+1000),
   !quotePricePriorRetired(prior,{...receipt,reviewedAt:'2026-11-31T06:29:01Z'},'RB',.16,Date.now()+1000)
 ];
 const accepted=quotePricePriorRetired(prior,receipt,'RB',.16,Date.now()+1000);
 const lo=tradeWhatIfPlayerValue('QB',25,'Depth','Test Scouting Case');
 const hi=tradeWhatIfPlayerValue('QB',25,'Elite','Test Scouting Case');
 return {base,wrong,forward,rejected,accepted,lo,hi};
 `);
 assert.equal(z.base,1077);
 assert.ok(z.wrong<z.base);
 assert.ok(z.forward.every((x,i)=>!i||x>=z.forward[i-1]));
 assert.ok(z.forward.at(-1)>z.base);
 assert.ok(z.rejected.every(Boolean));
 assert.equal(z.accepted,true);
 assert.ok(z.hi>z.lo);
});
