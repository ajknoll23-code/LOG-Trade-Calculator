'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {replay}=require('../../scripts/validation/trade_release_gate/check_quote_release.cjs');
const root=path.resolve(__dirname,'../..');
const frozen=require('../position-weight-v2/position_weight_v2_phase5_frozen_candidates.json');
const file=process.argv[2];
const day=process.argv[3];
assert.ok(file&&day);
const distance=Number(process.argv[4]??1);
assert.ok([.25,1].includes(distance),'Use the declared full or quarter bridge');
const bridge=frozen.variants.bridge_50.position_weights;
const old=frozen.variants.deployed_control.position_weights;
const changed=Object.fromEntries(Object.entries(old).map(([p,base])=>[p,base+distance*(bridge[p]-base)]));
assert.equal(frozen.deployment_authorized,false);
const temp=fs.mkdtempSync(path.join(os.tmpdir(),'log-position-shadow-'));
try{
  fs.mkdirSync(path.join(temp,'data'));
  for(const f of ['league_rosters.json','my_roster.json']){
    fs.copyFileSync(path.join(root,'data',f),path.join(temp,'data',f));
  }
  const index=fs.readFileSync(path.join(root,'index.html'),'utf8');
  const rule=/const POSITION_WEIGHT\s*=\s*(\{[^}]+\});/g;
  const found=[...index.matchAll(rule)];
  assert.equal(found.length,1);
  const pos=Object.fromEntries([...found[0][1].matchAll(/([A-Z]+):\s*([0-9.]+)/g)]
    .map(m=>[m[1],Number(m[2])]));
  for(const [k,v] of Object.entries(old)) assert.equal(pos[k],v,'Current price weights differ from the frozen control');
  fs.writeFileSync(path.join(temp,'index.html'),index.replace(rule,()=> 'const POSITION_WEIGHT = '+JSON.stringify({...pos,...changed})+';'));
  const base=replay(root,day);
  const candidate=replay(temp,day);
  const boards={};
  for(const key of Object.keys(base)){
    const a=base[key],z=candidate[key];
    assert.equal(a.length,z.length);
    const summary=new Map();
    for(let i=0;i<a.length;i++){
      assert.equal(a[i].key,z[i].key);
      const p=a[i].pos;
      assert.equal(p,z[i].pos);
      assert.equal(a[i].id,z[i].id);
      const v=a[i].fv,f=z[i].fv,fixed=a[i].anchor!==null;
      assert.ok(v>0&&f>0);
      const ratio=(changed[p]??pos[p])/pos[p];
      if(fixed||ratio===1)assert.equal(f,v,'Fixed/manual or untouched quote moved');
      else assert.ok(Math.abs(f-v*ratio)<=.501*(1+ratio),'Unexpected value beyond rounding envelope '+a[i].key);
      const change=(f-v)/v;
      if(!summary.has(p))summary.set(p,[]);
      summary.get(p).push({key:a[i].key,base:v,shadow:f,change});
    }
    const byPosition={};
    for(const [p,data] of summary) {
      data.sort((a,b)=>Math.abs(b.change)-Math.abs(a.change));
      byPosition[p]={rows:data.length,unmoved:data.filter(r=>r.change===0).length,
        over_10pct:data.filter(r=>Math.abs(r.change)>.10).length,
        over_20pct:data.filter(r=>Math.abs(r.change)>.20).length,largest:data[0]};
    }
    boards[key]={rows:a.length,byPosition,over_10pct:Object.values(byPosition).reduce((s,r)=>s+r.over_10pct,0)};
  }
  const out={as_of:day,research_only:true,comparison:'Exact runtime replay in scratch; no production file touched',
    bridge_distance:distance,baseline_weights:old,candidate_weights:changed,math_invariants_passed:true,boards};
  fs.writeFileSync(file,JSON.stringify(out,null,2)+'\n');
} finally {
  fs.rmSync(temp,{recursive:true,force:true});
}
