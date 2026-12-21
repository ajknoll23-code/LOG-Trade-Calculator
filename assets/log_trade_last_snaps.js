/* Visible game evidence only; no price, optimizer or player-status assumptions. */
(function(){
  'use strict';
  const MAX_AGE=10*86400000;
  const int=(value,min,max)=>Number.isSafeInteger(value)&&value>=min&&value<=max;
  const isId=value=>typeof value==='string'&&/^[1-9][0-9]{0,11}$/.test(value);
  function validate(d,now){
    if(!d || d.schema!==1 || d.season!==2026 || !Number.isFinite(now) ||
       !int(d.full_week,1,18) || !int(d.latest_week,d.full_week,Math.min(18,d.full_week+1)) ||
       !int(d.expected_latest_games,12,16) || !int(d.latest_games,1,d.expected_latest_games) ||
       !int(d.verified_games,1,272) || !(d.rows && typeof d.rows==='object' && !Array.isArray(d.rows)) ||
       typeof d.through_game!=='string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(d.through_game) ||
       !/^[a-f0-9]{64}$/.test(d.snaps_sha256||''))return false;
    if((d.latest_week===d.full_week) !== (d.latest_games===d.expected_latest_games))return false;
    const t=Date.parse(d.through_game);
    return Number.isFinite(t) && new Date(t).toISOString().replace('.000Z','Z')===d.through_game && now>=t && now-t<=MAX_AGE;
  }
  function lastSnap(d,id,now){
    if(!isId(id) || !validate(d,now) || !Object.hasOwn(d.rows,id))return null;
    const a=d.rows[id];
    if(!Array.isArray(a) || a.length!==5 || !int(a[0],1,d.latest_week) ||
       typeof a[1]!=='string' || !/^[A-Z]{2,3}$/.test(a[1]) ||
       !a.slice(2).every(x=>int(x,0,130)) || !a.slice(2).some(x=>x>0))return null;
    const [week,team,offense,defense,special]=a;
    const box=d.box_actions && Object.hasOwn(d.box_actions,id) ? d.box_actions[id] : null;
    const newer=Array.isArray(box) && box.length===2 && box[0]===d.full_week+1 &&
      box[0]>week && int(box[0],1,18) && typeof box[1]==='string' && /^[A-Z]{2,3}$/.test(box[1]) ?
      {week:box[0],team:box[1]} : null;
    return {week,team,offense,defense,special,newer,full:d.full_week,
      latest:d.latest_week,games:d.latest_games,expected:d.expected_latest_games};
  }
  if(typeof module==='object' && module.exports){module.exports={lastSnap,validate};return;}
  if(typeof window!=='object')return;
  let doc=null,attempt=null;
  async function load(){
    const local='data/trade_last_snaps_2026.json';
    const canonical=window.location?.hostname==='ajknoll23-code.github.io' &&
       window.location.pathname.startsWith('/LOG-Trade-Calculator/');
    const urls=canonical ? ['https://raw.githubusercontent.com/ajknoll23-code/LOG-Trade-Calculator/refs/heads/main/'+local,local] : [local];
    for(const url of urls){
      const ctl=new AbortController(), timer=setTimeout(()=>ctl.abort(),4500);
      try{
        const r=await fetch(url,{signal:ctl.signal});
        if(r.ok){
          const d=await r.json();
          if(validate(d,Date.now()))return d;
        }
      }catch(_){/* Published UI may still have its last checked local snapshot. */}
      finally{clearTimeout(timer);}
    }
    return null;
  }
  window.logTradeLastSnaps=(id,now)=>{
    if(!isId(id))return null;
    if(!attempt){
      attempt=load().then(d=>{
          if(!d)return;
          doc=d;
          if(typeof window.logTradeLastSnapRerender==='function')window.logTradeLastSnapRerender();
        }).catch(()=>{doc=null;});
    }
    return lastSnap(doc,id,now);
  };
})();
