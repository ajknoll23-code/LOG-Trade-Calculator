(function(root){
  'use strict';
  // Presentation only: a frozen playing-time receipt never sets player value.
  const units=Object.freeze({QB:'offensive',RB:'offensive',WR:'offensive',TE:'offensive',
    DL:'defensive',LB:'defensive',DB:'defensive',K:'special-teams'});
  function parse(payload){
    if(!payload || payload.schema_version!==1 || payload.season!==2026 ||
       payload.through_week!==14 || payload.source_revision!=='7f58412ab629b725e863f7f96512e93b9f5894c1' || payload.purpose!=='observed_usage_display_only' ||
       !Array.isArray(payload.rows) || payload.rows.length!==617) throw Error('Unverified usage snapshot');
    const rows=new Map();
    const count=(x,lo,hi)=>Number.isSafeInteger(x)&&x>=lo&&x<=hi;
    for(const v of payload.rows){
      if(!Array.isArray(v)||v.length!==9)throw Error('Malformed usage row');
      const [id,pos,played,observed,percent,recent,high,last,points]=v;
      if(typeof id!=='string'||!/^[1-9][0-9]{0,11}$/.test(id)||!Object.hasOwn(units,pos)||
         rows.has(id) || !count(observed,1,14) || !count(played,0,observed) ||
         !count(last,1,14)||observed>last||!(high===0||high===1) ||
         (high===1&&(played<4||last<12||pos==='K')) ||
         (played>0?(!count(percent,1,10000)||!count(recent,1,10000)):(percent!==null||recent!==null||high!==0)) ||
         (points!==null&&(!played||!count(points,-2000,15000)))) throw Error('Invalid usage evidence');
      rows.set(id,Object.freeze({pos,played,observed,percent,recent,high,last,points}));
    }
    return rows;
  }
  function presentation(rows,id,pos){
    const r=rows?.get(id);
    if(!r||r.pos!==pos)return null;
    const week='2026 W14', unit=units[pos];
    if(!r.played)return {usage:`No ${unit} snaps in ${r.observed} recorded game${r.observed===1?'':'s'}`, scoring:null, week};
    // A recent full-time stretch does not make the season-average full time.
    const badge=r.high&&r.percent>=8000?'Full-time usage · ':'';
    const games=`${r.played} game${r.played===1?'':'s'}`;
    const change=r.played>=3&&Math.abs(r.percent-r.recent)>=500
      ? ` · ${Math.round(r.recent/100)}% last 3 active games` : '';
    const stale=r.last<12 ? ` · last recorded W${r.last}` : '';
    return {
      usage:`${badge}${Math.round(r.percent/100)}% ${unit} snaps · ${games}${change}${stale}`,
      scoring:r.points===null?null:`${(r.points/100).toFixed(1)} LOG PPG`,week
    };
  }
  const api=Object.freeze({parse,presentation});
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.logTradeObservedUsage=api;
})(typeof globalThis==='object'?globalThis:this);
