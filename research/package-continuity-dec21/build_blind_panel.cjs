'use strict';
// Research design only. No survey is published or collection activated.
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const {calc}=require('./boundary_preview.cjs'),{assetTotals}=require('./challengers.cjs');
const [root,receipt,out]=process.argv.slice(2);
const raw=fs.readFileSync(receipt),book=JSON.parse(raw);
const e=calc(root);const score=['raw','rank90','norm3','blendResidual25'];
const rows=book.verified_player_quotes.filter(x=>x.pos!=='K').map(q=>({...q,type:'player',name:q.key,value:q.fv}));
const pools={player:rows,pick:[3,4,5].flatMap(r=>['early','mid','late'].map(t=>({type:'pick',pos:'PICK',id:'2027-'+r+'-'+t,name:'2027 '+t+' R'+r,value:e.pick(r,t,2027)})))};
let s=681272;const rng=()=>{s=(Math.imul(1664525,s)+1013904223)>>>0;return s/4294967296;};
const draw=p=>p[Math.floor(rng()*p.length)];
const seed=681272;
const targetSpecs=[
 ['1v2',1,2,false,[[.93,1.12],[1.20,1.45],[1.49,1.82]]],
 ['1v3',1,3,false,[[.93,1.12],[1.24,1.45],[1.55,1.95]]],
 ['2v2',2,2,false,[[.85,.95],[.95,1.04],[1.04,1.16]]],
 ['2v3',2,3,false,[[.86,.96],[.96,1.05],[1.05,1.18]]],
 ['3v3',3,3,false,[[.86,.96],[.96,1.05],[1.05,1.18]]],
 ['1v3_pick',1,3,true,[[.98,1.12],[1.12,1.28],[1.28,1.42]]],
];
const order=['disagreement','agreement'];
const panel=[], outcomes=[],counts={};
const topSig=new Set(),use=new Map();
const valid=(left,right,top)=>left.every(x=>x.value>=500)&&right.every(x=>x.value>=350)&&
  (left.length!==1||right.every(x=>x.value<left[0].value))&&top.every(x=>(use.get(x.id)||0)<3);
let attemptCount=0;
for(const [shape,x,y,pick,bands] of targetSpecs)for(const [band,[lo,hi]] of bands.entries())for(const status of order){
 const cell=shape+':'+band+':'+status;
 let n=0;
 for(let j=0;n<4&&j<200000;j++){
  attemptCount++;
  const A=Array.from({length:x},()=>draw(rows)),B=Array.from({length:y},(_,i)=>i===0&&pick?draw(pools.pick):draw(rows));
  const ids=[...A,...B].map(x=>x.id);
  const signKey=[A.map(x=>x.id).sort().join(','),B.map(x=>x.id).sort().join(',')].sort().join('/');
  if(new Set(ids).size!==ids.length||topSig.has(signKey))continue;
  const top=[A,B].map(z=>z.filter(q=>q.type==='player').sort((x,y)=>y.value-x.value)[0]);
  if(!valid(A,B,top))continue;
  const ra=assetTotals(A,B,'raw'),ratio=ra[1]/ra[0];
  if(ratio<lo||ratio>=hi)continue;
  const pos=new Set([...A,...B].filter(x=>x.type==='player').map(x=>x.pos));
  const offense=['QB','RB','WR','TE'],defense=['DL','LB','DB'];
  const coverage=([...(pos)].some(x=>offense.includes(x))&&[...(pos)].some(x=>defense.includes(x)));
  if(coverage!==(n%2===0))continue;
  const gap=Object.fromEntries(score.map(k=>{const v=assetTotals(A,B,k);return [k,(v[0]-v[1])/Math.max(...ra)];}));
  gap.live=e(A,B).adjusted/Math.max(...ra);
  const disagree=Math.min(...Object.values(gap))<-.015&&Math.max(...Object.values(gap))>.015;
  const agree=Object.values(gap).every(x=>Math.sign(x)===Math.sign(gap.raw));
  if(status==='disagreement'&&!disagree||status==='agreement'&&!agree)continue;
  topSig.add(signKey);for(const p of top)use.set(p.id,1+(use.get(p.id)||0));
  const flip=rng()<.5, publicAsset=q=>({name:q.name,pos:q.pos,kind:q.type,...(q.type==='player'?{sleeper_id:q.id}:{draft_slot:'illustrative only'})});
  const id='pkg-continuity-study-'+String(panel.length+1).padStart(3,'0');
  panel.push({id,left:(flip?B:A).map(publicAsset),right:(flip?A:B).map(publicAsset)});
  outcomes.push({id,cell,axis:flip?'B-first':'A-first',body_raw:[flip?ra[1]:ra[0],flip?ra[0]:ra[1]],model_signed_gaps:Object.fromEntries(Object.entries(gap).map(([k,v])=>[k,flip?-v:v]))});
  n++;
 }
 assert.equal(n,4,cell);counts[cell]=n;
}
assert.equal(panel.length,144);
const provenance={source_pinned:book.pinned_git_source,source_clock:book.captured_at_utc,source_receipt_sha256:require('node:crypto').createHash('sha256').update(raw).digest('hex'),
 seed,attemptCount,counts,responses_collected:false,weights_tuned_from_this_panel:false,
 note:'Prototype design. Outcome-free. Do not send publicly or begin votes without explicit user approval. Separate randomized per-voter sides if actually activated.'};
fs.mkdirSync(out,{recursive:true});
for(const [f,v] of Object.entries({'BLIND_OFFER_PANEL.json':panel,'BLIND_PANEL_SCORING_KEY.json':outcomes,'BLIND_PANEL_PROVENANCE.json':provenance}))
 fs.writeFileSync(path.join(out,f),JSON.stringify(v,null,2)+'\n');
