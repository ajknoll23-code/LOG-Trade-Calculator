'use strict';
// Diagnostic only. The old frozen 1,800-vote study confirmed C2, not these
// new counterfactual taper rules. Never retune on these choices or republish ballots.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {app,smoothPremium}=require('./smooth_package_shadow.cjs');
const [root,resultsPath]=process.argv.slice(2);
const suite=path.join(root,'research','package-adjustment-v6');
const read=f=>JSON.parse(fs.readFileSync(f,'utf8'));
const votes=read(path.join(suite,'prospective_exact_1800_frozen_v1.json'));
const cat=read(path.join(suite,'package_vote_challenges_v6_prospective_v1.json'));
const prev=read(path.join(suite,'prospective_evaluation_v1.json'));
const stress=read(resultsPath);
const c=app(root);
const m=prev.frozen_models.C2;
assert.equal(m.q,c.cfg.size3V6Q);
const catalog=new Map(cat.challenges.map(x=>[x.id,x]));
assert.equal(catalog.size,504);
const modes=['raw_control_fixed_C2_calibration','frozen_C2','published_package_conversion',...Object.keys(stress.modes)];
const tally=Object.fromEntries(modes.map(s=>[s,new Map()]));
const changed=Object.fromEntries(Object.keys(stress.modes).map(k=>[k,{vote_weight_affected:0,observed_ballots_affected:0}]));
const epsilon=1e-9;
const choiceLoss=(latent,preferred)=>Math.max(0,latent)-Number(preferred)*latent+Math.log1p(Math.exp(-Math.abs(latent)));
const currentMapped=new Set();
let weight=0;
for(const vote of votes.ballots){
  const ch=catalog.get(vote.challenge_id);
  assert(ch && ch.research_cell===vote.research_cell && ch.package.length===3);
  const tv=ch.target_fv, pv=ch.package.map(x=>x.fv), ps=pv.reduce((gt,x)=>gt+x,0), w=vote.frozen_ballot_weight;
  assert(w>0&&w<=1&&Math.abs(ps-ch.package_fv)<epsilon);
  const pp=Math.pow(pv.reduce((s,v)=>s+Math.pow(v,m.q),0),1/m.q);
  const mk=z=>({type:'player',id:z.key,key:z.key,name:z.name,pos:z.pos,value:z.fv});
  const val=c.engine([mk(ch.target)],ch.package.map(mk));
  if(val.p.packageAdjustment?.size3Source==='V6')currentMapped.add(ch.id);
  const base=val.p.packageAdjustment?.adjustment??0;
  const scores={raw_control_fixed_C2_calibration:ps,frozen_C2:pp,published_package_conversion:ps*tv/(tv+base)};
  for(const [k,v] of Object.entries(stress.modes)){
    const a=smoothPremium(c.cfg,c.size2,tv,pv,v);
    assert(a>=0&&a<=base+epsilon);
    scores[k]=ps*tv/(tv+a);
    if(Math.abs(base-a)>.011){changed[k].vote_weight_affected+=w;changed[k].observed_ballots_affected++;}
  }
  weight+=w;
  for(const mode of modes){
    const xb=m.beta*(scores[mode]-tv)/m.v_ref+m.delta_left*Number(vote.package_displayed_left);
    const f=tally[mode].get(ch.research_cell)||{n:0,loss:0,accuracy:0};
    f.loss+=w*choiceLoss(xb,vote.package_preferred);
    f.accuracy+=w*Number((xb>=0)===Boolean(vote.package_preferred));
    f.n+=w;
    tally[mode].set(ch.research_cell,f);
  }
}
assert.equal(votes.ballots.length,1800);
const cells={}; const aggregate={};
for(const mode of modes){
  cells[mode]=Object.fromEntries([...tally[mode]].map(([k,v])=>[k,{loss:v.loss/v.n,weight:v.n}]));
  assert.equal(tally[mode].size,24);
  aggregate[mode]={macro_log_loss:[...tally[mode].values()].reduce((s,v)=>s+v.loss/v.n,0)/24,
    macro_accuracy:[...tally[mode].values()].reduce((s,v)=>s+v.accuracy/v.n,0)/24};
}
const base=aggregate.frozen_C2.macro_log_loss;
assert(Math.abs(base-.615360)<1e-6,base);
assert(Math.abs(aggregate.published_package_conversion.macro_log_loss-base)<1e-12);
for(const mode of Object.keys(stress.modes)){
 const ks=Object.keys(cells[mode]);
 aggregate[mode].delta_mean=aggregate[mode].macro_log_loss-base;
 aggregate[mode].worst_cell_delta=Math.max(...ks.map(k=>cells[mode][k].loss-cells.frozen_C2[k].loss));
}
console.log(JSON.stringify({status:'diagnostic_old_frozen_votes_not_new_validation',original_report_reproduced:true,weight,
  ballots:votes.ballots.length,calibrated_live_V6_challenges_in_vote_sample:currentMapped.size,
  distinct_frozen_challenges:catalog.size,models:aggregate,changes:changed},null,2));
