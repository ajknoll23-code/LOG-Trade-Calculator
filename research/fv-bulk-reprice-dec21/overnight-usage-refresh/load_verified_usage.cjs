'use strict';
// Research adapter for explicitly versioned display-only usage, not a pricing input.
// Uses standard Web Crypto for content integrity; not a signature or a release gate.
const PURPOSE='observed_usage_display_only';
const units=Object.freeze({QB:'offensive',RB:'offensive',WR:'offensive',TE:'offensive',
 DL:'defensive',LB:'defensive',DB:'defensive',K:'special-teams'});
const bound=(x,min,max)=>Number.isSafeInteger(x)&&x>=min&&x<=max;
function pathFor(expected,now){
 if(!expected||expected.manifest_schema_version!==1||expected.purpose!==PURPOSE||
    !bound(expected.season,2024,2050)||!bound(expected.through_week,1,18)||
    !bound(expected.row_count,1,2000)||!(/^[0-9a-f]{40}$/.test(expected.source_revision))||
    !(/^[0-9a-f]{64}$/.test(expected.census_sha256))||!(/^[0-9a-f]{64}$/.test(expected.sha256))||
    !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(expected.closed_week_as_of_utc))throw Error('invalid usage provenance');
 const checked=new Date(expected.closed_week_as_of_utc);
 if(!Number.isFinite(checked.getTime())||checked.toISOString().replace('.000Z','Z')!==expected.closed_week_as_of_utc||
    checked.getTime()>now||![expected.season,expected.season+1].includes(checked.getUTCFullYear()))throw Error('invalid usage cutoff');
 const file='trade_observed_usage_v2_'+expected.season+'_w'+expected.through_week+'.json';
 if(expected.file!==file)throw Error('not the exact dated usage artifact');
 return './data/'+file;
}
async function verify(expected,data,crypto,now=Date.now()){
 if(!(data instanceof Uint8Array)||!bound(data.byteLength,10,256000)||!crypto?.subtle)throw Error('invalid usage payload');
 pathFor(expected,now);
 const sha=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),b=>b.toString(16).padStart(2,'0')).join('');
 if(sha!==expected.sha256)throw Error('usage manifest and content mismatch');
 const doc=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(data));
 if(!doc||doc.schema_version!==2||doc.purpose!==PURPOSE||!Array.isArray(doc.rows)||doc.rows.length!==expected.row_count||
    doc.source_revision!==expected.source_revision||doc.season!==expected.season||doc.through_week!==expected.through_week)
   throw Error('unexpected usage dataset identity');
 const rows=new Map();
 for(const v of doc.rows){
  if(!Array.isArray(v)||v.length!==10)throw Error('invalid usage row length');
  const [id,pos,played,observed,pct,recent,high,last,points,kind]=v;
  if(typeof id!=='string'||!(/^[1-9][0-9]{0,11}$/.test(id))||!Object.hasOwn(units,pos)||rows.has(id)||
     !bound(last,1,doc.through_week)||!bound(observed,1,last)||!bound(played,0,observed)||
     (high!==0&&high!==1)||(high===1&&(played<4||last<doc.through_week-2||pos==='K'))||
     (played===0?(pct!==null||recent!==null||points!==null):(!bound(pct,1,10000)||!bound(recent,1,10000)))||
     (points===null?kind!=='unavailable':(!bound(points,-2000,15000)||!['league_scored','all_actions'].includes(kind))))
    throw Error('invalid observed player data');
  rows.set(id,Object.freeze({pos,played,observed,pct,recent,high,last,points,kind}));
 }
 return Object.freeze({season:doc.season,week:doc.through_week,rows});
}
function describe(snapshot,id,pos){
 const x=snapshot?.rows.get(id);
 if(!x||x.pos!==pos)return null;
 const unit=units[pos];
 const usage=x.played===0?
  `No ${unit} snaps in ${x.observed} recorded game${x.observed===1?'':'s'}`:
  `${x.high?'Full-time usage · ':''}${Math.round(x.pct/100)}% ${unit} snaps · ${x.played} game${x.played===1?'':'s'}`;
 return {usage, scoring:x.points===null?null:`${(x.points/100).toFixed(1)} LOG PPG${x.kind==='all_actions'?' (all actions)':''}`,
   week:`${snapshot.season} W${snapshot.week}`};
}
module.exports={pathFor,verify,describe};
