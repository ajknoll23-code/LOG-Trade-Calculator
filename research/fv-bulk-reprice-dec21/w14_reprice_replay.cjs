'use strict';
// Review-only inverse quote check. No public files are ever rewritten.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),vm=require('node:vm'),a=require('node:assert/strict');
const [root,file,out]=process.argv.slice(2),cfg=JSON.parse(fs.readFileSync(file)),t='2026-12-21T06:29:00Z',ms=Date.parse(t);
const app=['index.html','free-agent-board.html'];
const data=['data/league_rosters.json','data/my_roster.json'];
const pack=Object.fromEntries([...app,...data].map(p=>[p,fs.readFileSync(path.join(root,p))]));
const {replay}=require(path.join(root,'scripts/validation/trade_release_gate/check_quote_release.cjs'));
const before=replay(root,t.slice(0,10),t);
const rows=new Map(cfg.rows.map(r=>[r.key,r]));
a.equal(rows.size,before['league-first'].length);
for(const x of before['league-first'])a.equal(rows.get(x.key).baseline,x.fv);
const html=pack['index.html'].toString();
const src=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(m=>m[1]).find(s=>s.includes('const PLAYER_DB = {'));
const end=src.indexOf("\ndocument.getElementById('resetBtn')"); a(end>0);
class Clock extends Date{constructor(...z){super(...(z.length?z:[ms]));}static now(){return ms;}}
const nodes=new Map();
const ctx={Date:Clock,URLSearchParams,window:{location:{search:''}},
  document:{getElementById:k=>{if(!nodes.has(k))nodes.set(k,{dataset:{},style:{},setAttribute(){},focus(){}});return nodes.get(k);}},
  roster:JSON.parse(pack[data[0]]),personal:JSON.parse(pack[data[1]]),
  localStorage:{getItem:()=>null},console:{warn(){},log(){}}};
const quote=vm.runInNewContext(src.slice(0,end)+`
  render=()=>{};mergeLeagueRosters(roster);mergeLiveRoster(personal);
  (k,r)=>{const old=PROD_MULT[k],had=Object.hasOwn(PROD_MULT,k);
    try{if(r!==null)PROD_MULT[k]=r;return playerValueByKey(k);}
    finally{if(had)PROD_MULT[k]=old;else delete PROD_MULT[k];}}
`,ctx);
const on=new Map(),blocked=[];
for(const [k,r] of rows)if(r.delta){
  a.equal(quote(k,null),r.baseline);a(r.id&&r.proposal>0);
  // Once between adjacent achievable outputs, center the inverse quote.
  function at(shift){
    let lo=.15,hi=1.55;
    for(let i=0;i<55;i++){const x=(lo+hi)/2;if(quote(k,x)<r.proposal+shift)lo=x;else hi=x;}
    return hi;
  }
  const raw=Number(((at(0)+at(1))/2).toFixed(12));
  if(quote(k,raw)!==r.proposal){blocked.push({key:k,want:r.proposal,reached:quote(k,raw)});continue;}
  on.set(k,raw);
}
function patch(buf){
  const marker='const PROD_MULT_DATA = {', v=buf.toString();
  a.equal(v.split(marker).length,2);
  let [first,second]=v.split(marker), i=second.indexOf('\n};');
  a(i>0);let tab=second.slice(0,i);
  for(const [k,raw] of on){
    a(!k.includes("'")&&!k.includes('\\'));
    const prefix="'"+k+"':";
    const at=tab.indexOf(prefix);
    if(at<0){tab='\n '+prefix+raw+','+tab;continue;}
    a.equal(tab.indexOf(prefix,at+prefix.length),-1);
    const tail=tab.slice(at+prefix.length);
    a(/^\s*-?\d+(?:\.\d+)?\s*,/.test(tail),k);
    tab=tab.slice(0,at)+prefix+raw+tail.replace(/^\s*-?\d+(?:\.\d+)?(?=\s*,)/,'');
  }
  return first+marker+tab+second.slice(i);
}
const temp=fs.mkdtempSync(path.join(os.tmpdir(),'w14-reprice-'));
try {
  fs.mkdirSync(path.join(temp,'data'));
  for(const p of app)fs.writeFileSync(path.join(temp,p),patch(pack[p]));
  for(const p of data)fs.writeFileSync(path.join(temp,p),pack[p]);
  const after=replay(temp,t.slice(0,10),t);
  a.deepEqual(after.ownerPolicy,before.ownerPolicy);
  const sizes={},staticVsLoaded=[];
  for(const mode of ['static','league-first','league','personal-first']){
    a.equal(after[mode].length,before[mode].length);
    sizes[mode]=0;
    for(let i=0;i<before[mode].length;i++){
      const x=before[mode][i],y=after[mode][i],r=rows.get(x.key);
      if(!on.has(x.key)){a.deepEqual(x,y);continue;}
      if(mode==='static'&&y.fv!==r.proposal)staticVsLoaded.push({key:x.key,baseline:x.fv,proposed:y.fv,loaded:r.proposal});
      if(mode!=='static')a.equal(y.fv,r.proposal,x.key+' '+mode);
      for(const k of ['key','id','pos','age','role','positionWeight','birthDate','anchor','runtimeOnly'])a.equal(y[k],x[k],k);
      sizes[mode]+=+(x.fv!==y.fv);
    }
  }
  for(const p of [...app,...data])a(fs.readFileSync(path.join(root,p)).equals(pack[p]));
  fs.writeFileSync(out,JSON.stringify({synthetic_only:true,sizes,blocked,staticVsLoaded},null,2)+'\n');
  console.log({sizes,blocked,staticVsLoaded:staticVsLoaded.length});
}finally{fs.rmSync(temp,{recursive:true,force:true});}
