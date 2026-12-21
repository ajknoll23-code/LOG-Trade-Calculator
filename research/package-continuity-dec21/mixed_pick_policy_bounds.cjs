'use strict';
// Exact uncertainty envelope for an experimental blend; does not reprice assets.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../..');
const read=p=>JSON.parse(fs.readFileSync(path.join(root,p),'utf8'));
const prospective='research/package-adjustment-v1/prospective/';
const evidence=read(prospective+'trade_evidence.json');
const log=read('research/package-adjustment-production-candidate-v1/prospective/exact_live_oos_validation.json');
const cases=log.all_trade_classifications.filter(r=>r.created_epoch_ms >= log.release.oos_cutoff_epoch_ms);
const q=2.9897594788655337;
const total=a=>a.reduce((s,x)=>s+x,0);
const g=a=>a.length<2?(a[0]??0):Math.pow(total(a.map(x=>x**q)),1/q);
const present=(p,d,blend)=>{
 const liquid=g(p)+total(d), aggregate=g([...p,...d]);
 return (1-blend)*liquid+blend*aggregate;
};
const make=(v,kind,dChoice)=>({kind,value:v,dChoice});
const sides=(r,a)=>{
 const s=r.map(x=>x.filter(y=>y.kind==='player').map(y=>y.value));
 const p=r.map(x=>x.filter(y=>y.kind==='pick').map(y=>y.dChoice[a]??y.value));
 return {s,p};
};
function ratio(a,b){
 assert.ok(a>0&&b>0);
 return a/b;
}
function classFromRatio(r){
 const z=1-Math.min(r,1/r);
 return z<0.07?'fair':(z<.20?'slight':'strong')+(r>1?'_first':'_second');
}
const iround=x=>Number(x.toFixed(8));
let rows=[],skipped=0;
for(const r of cases){
 const t=evidence.trades[r.transaction_id]; assert.equal(r.created_epoch_ms,t.created_epoch_ms);
 if(t.sides.flatMap(s=>s.received_assets).some(x=>x.fv===null)){skipped++;continue;}
 const snap=read(t.pretrade_snapshot.file);assert.ok(snap.captured_epoch_ms<t.created_epoch_ms);
 const policy=snap.pick_policy;
 const a=t.sides.map(s=>s.received_assets.map(x=>{
   if(x.type==='player'){
    assert.equal(x.fv,snap.fundamental_values[x.key].fv);
    assert.equal(x.pos,snap.fundamental_values[x.key].pos);
    return make(x.fv,'player');
   }
   assert.equal(x.type,'pick');
   const b=policy.pick_base[x.round],y=policy.year_discount[x.season]??policy.unknown_year_discount;
   const tierMap=Object.fromEntries(Object.entries(b).filter(([t])=>['early','mid','late'].includes(t)).map(([t,v])=>[t,Math.round(v*y)]));
   assert.equal(x.fv,tierMap[x.tier]);
   assert.ok(tierMap.early>=tierMap.mid&&tierMap.mid>=tierMap.late);
   return make(x.fv,'pick',x.tier_source==='future_pick_default_mid'?tierMap:{early:x.fv,mid:x.fv,late:x.fv});
 }));
 assert.equal(a.length,2);
 const base=sides(a,'mid'), low=sides(a,'late'), high=sides(a,'early');
 const edge=blend=>[
    ratio(present(low.s[0],low.p[0],blend),present(high.s[1],high.p[1],blend)),
    ratio(present(high.s[0],high.p[0],blend),present(low.s[1],low.p[1],blend))
 ];
 const bounds=[Math.min(edge(0)[0],edge(1)[0]),Math.max(edge(0)[1],edge(1)[1])];
 const option=l=>l.filter(z=>z.kind==='pick').map(z=>[...new Set(Object.values(z.dChoice))]);
 const cart=xs=>xs.reduce((a,l)=>a.flatMap(t=>l.map(v=>[...t,v])),[[]]);
 const all=cart(option(a[0])).flatMap(x=>cart(option(a[1])).flatMap(y=>[0,1].map(z=>ratio(present(base.s[0],x,z),present(base.s[1],y,z)))));
 assert.ok(Math.abs(Math.min(...all)-bounds[0])<1e-9);
 assert.ok(Math.abs(Math.max(...all)-bounds[1])<1e-9);
 // Also verify random blends cannot exit the analytic envelope on any tier extremes
 // or the recorded midpoint. This does not introduce new independent observations.
 for(let i=0;i<=60;i++){
  const z=i/60,l= edge(z);
  assert.ok(l[0]>=bounds[0]-1e-10&&l[1]<=bounds[1]+1e-10);
  assert.ok(present(low.s[0],low.p[0],z)<=present(high.s[0],high.p[0],z)+1e-10);
  for(let side=0;side<2;side++){
   const p=base.s[side],d=base.p[side];
   const g0=present(p,d,z);
   for(let j=0;j<p.length;j++){
    const moved=p.map((v,k)=>k===j?v+1:v);
    const dv=present(moved,d,z)-g0;
    assert.ok(dv>=-1e-7&&dv<=1+1e-7);
   }
   for(let j=0;j<d.length;j++){
    const moved=d.map((v,k)=>k===j?v+1:v);
    const dv=present(p,moved,z)-g0;
    assert.ok(dv>=-1e-7&&dv<=1+1e-7);
   }
  }
 }
 const raw=ratio(total(base.s[0])+total(base.p[0]),total(base.s[1])+total(base.p[1]));
 rows.push({id:r.transaction_id,shapes:a.map(s=>s.map(x=>x.kind==='player'?'P':'D').join('')),
   rawMidRatio:iround(raw),rawMidGrade:classFromRatio(raw),endpointEvaluations:all.length,
   range:bounds.map(iround), endpointGrades:bounds.map(classFromRatio), stableGrade:classFromRatio(bounds[0])===classFromRatio(bounds[1]),
   stableDirection:bounds[0]>1?'first':bounds[1]<1?'second':bounds[0]===bounds[1]&&bounds[0]===1?'tie':null});
}
console.log(JSON.stringify({scope:'Mixed-pick policy sensitivity only; no fair-value labels or previously unpriced assets inferred',
 skipped,resolved:rows.length, stableGradeCount:rows.filter(x=>x.stableGrade).length,
 stableDirectionCount:rows.filter(x=>x.stableDirection!==null).length,rows},null,2));
