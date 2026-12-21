(function(){
  'use strict';
  const $=id=>document.getElementById(id);
  const el=(tag,text)=>{const a=document.createElement(tag);if(text!=null)a.textContent=text;return a;};
  const comps=$('trade-comps'), lineup=$('lineup-impact');
  const routes=['lineup-impact','trade-comps','logTradeComps'];
  let ready=false, visited=false;
  function route(){
    const parsed=new URL(location.href);
    let hash=parsed.hash.slice(1);
    if(!routes.includes(hash))hash='trade-comps';
    if(hash==='logTradeComps')hash='trade-comps';
    if(parsed.hash!=='#'+hash||parsed.searchParams.has('trade-trial')){
      parsed.hash=hash;parsed.searchParams.delete('trade-trial');history.replaceState(null,'',parsed);
    }
    const show=hash==='lineup-impact';
    comps.hidden=show;lineup.hidden=!show;
    for(const a of document.querySelectorAll('[data-tool]')){
      if((a.dataset.tool==='lineup')===show)a.setAttribute('aria-current','page');
      else a.removeAttribute('aria-current');
    }
    if(!show&&!ready){
      ready=true;
      if(window.LOGTradeComps){
        window.LOGTradeComps.mount($('compsMount'));
        const details=$('logTradeComps');if(details)details.open=true;
      }else $('compsMount').textContent='Trade Comps could not load. Reload to try again.';
    }
    if(show&&!visited){visited=true;load();}
  }
  const leagueId='1326679131051532288', origin='https://api.sleeper.app/v1',
    form=$('impactForm'), week=$('impactWeek'), refresh=$('impactRefresh'), compare=$('impactCompare'),
    status=$('impactStatus'), result=$('impactResults'), teams={}, picks={}, sent={A:new Set(),B:new Set()},
    positions=['A','B'];
  const names=new Map();
  let labels={}, snapshot, config, weekData, loadedAt=0, loading=false, refreshTimer;
  const teamName=id=>labels[id]||'LOG team '+id;
  const name=id=>weekData?.scores.get(id)?.name||names.get(id)||'Sleeper player '+id;
  function request(url,signal){
    return fetch(url,{signal,cache:'no-store'}).then(r=>{if(!r.ok)throw Error('Data unavailable. Try refreshing.');return r.json();});
  }
  function clear(text){
    result.replaceChildren();if(text)status.textContent=text;
  }
  function sync(side){
    const team=teams[side].value, players=snapshot?.teams.get(team);
    if(players){
      for(const id of sent[side])if(!players.has(id))sent[side].delete(id);
    }else sent[side].clear();
    const list=[...(players||[])].filter(id=>!sent[side].has(id)).sort((a,b)=>name(a).localeCompare(name(b)));
    picks[side].replaceChildren(new Option('Choose a player…',''),...list.map(id=>new Option(name(id),id)));
    picks[side].disabled=loading||!players||!list.length;
    const target=form.querySelector('[data-sent="'+side+'"]');target.replaceChildren();
    for(const id of sent[side]){
      const line=el('li',name(id));const remove=el('button','Remove');remove.type='button';
      remove.setAttribute('aria-label','Remove '+name(id));remove.onclick=()=>{sent[side].delete(id);changed(side);};
      line.append(remove);target.append(line);
    }
  }
  function changed(side){
    sync(side);
    clear(weekData?'Review the selections, then compare lineups.':null);
    compare.disabled=!weekData||loading||(!sent.A.size&&!sent.B.size);
  }
  for(const s of positions){
    teams[s]=form.elements['team'+s];picks[s]=form.elements['pick'+s];
    teams[s].onchange=()=>{sent[s].clear();changed(s);};
    picks[s].onchange=()=>{if(snapshot?.teams.get(teams[s].value)?.has(picks[s].value))sent[s].add(picks[s].value);changed(s);};
  }
  async function load(){
    if(loading)return;loading=true;weekData=null;compare.disabled=true;refresh.disabled=true;week.disabled=true;
    clearTimeout(refreshTimer);
    const ctl=new AbortController(), timeout=setTimeout(()=>ctl.abort(),17000), core=window.LOGLineupCore;
    clear('Checking current LOG rosters and Sleeper projections…');
    for(const s of positions){teams[s].disabled=true;picks[s].disabled=true;}
    try{
      if(!core)throw Error('Lineup engine could not load. Reload and try again.');
      const [league,rosters,nfl,rosterLabels]=await Promise.all([
        request(origin+'/league/'+leagueId,ctl.signal),request(origin+'/league/'+leagueId+'/rosters',ctl.signal),
        request(origin+'/state/nfl',ctl.signal),request('data/league_rosters.json',AbortSignal.timeout(5000)).catch(()=>null)
      ]);
      config=core.settings(league);snapshot=core.ownership(rosters);
      if(nfl?.season!==config.season||nfl.season_type!=='regular'||!Number.isInteger(nfl.display_week)||
         nfl.display_week<1||nfl.display_week>18)throw Error('Weekly projections are unavailable for this LOG season.');
      if(String(rosterLabels?.league_id)===leagueId&&Array.isArray(rosterLabels.rosters)){
        labels={};
        for(const row of rosterLabels.rosters){
          if(!snapshot.teams.has(String(row.roster_id)))continue;
          if(typeof row.team_name==='string')labels[row.roster_id]=row.team_name;
          for(const p of [...(row.starters||[]),...(row.bench||[])])
            if(typeof p.name==='string')names.set(String(p.player_id),p.name);
        }
      }
      const min=nfl.display_week,max=Math.min(18,min+2),previous=Number(week.value),
        target=previous>=min&&previous<=max?previous:Math.min(max,min+1);
      week.replaceChildren(...Array.from({length:max-min+1},(_,i)=>new Option('Week '+(min+i),min+i)));
      week.value=target;
      for(const side of positions){
        const select=teams[side], old=select.value;
        select.replaceChildren(new Option('Choose a LOG team…',''),...[...snapshot.teams.keys()]
          .sort((a,b)=>teamName(a).localeCompare(teamName(b))).map(id=>new Option(teamName(id),id)));
        select.value=snapshot.teams.has(old)?old:'';
      }
      weekData=core.projections(await request(core.weeklyProjectionURL(config.season,target),ctl.signal),config,target);
      for(const p of weekData.scores.values())names.set(p.id,p.name);
      loadedAt=Date.now();
      clear('Week '+target+' projections loaded. Choose two teams and the players going each way.');
      refreshTimer=setTimeout(()=>{weekData=null;compare.disabled=true;clear('Lineup inputs are more than 15 minutes old. Refresh to compare.');},15*60000+50);
    }catch(e){clear(e.name==='AbortError'?'Sleeper timed out. Try refreshing.':e.message);}
    finally{
      clearTimeout(timeout);loading=false;refresh.disabled=false;week.disabled=!week.options.length;
      for(const side of positions){teams[side].disabled=!snapshot;sync(side);}
      compare.disabled=!weekData||(!sent.A.size&&!sent.B.size);
    }
  }
  function cutText(r){
    return r.cuts?r.cuts+' required '+(r.cuts===1?'cut':'cuts')+' · '+r.afterSize+'/'+r.cap+' active spots before IR/taxi moves.':'No cut required · '+r.afterSize+'/'+r.cap+' active spots.';
  }
  function showTeam(id,r,missing){
    const box=el('section');box.className='log-impact-team';
    if(missing){
      box.append(el('h3',teamName(id)),el('p','Starter changes and points withheld.'),el('p',cutText(r)));
      return box;
    }
    const delta=window.LOGLineupCore.projectedDelta(r,config.slots.length);
    box.append(el('h3',teamName(id)),el('p',delta===null?
      'No complete points comparison: '+r.before.filled+'/'+config.slots.length+' starter slots projected before; '+r.after.filled+'/'+config.slots.length+' after.':
      (delta>0?'+':'')+delta.toFixed(1)+' projected LOG pts ('+r.before.total.toFixed(1)+' → '+r.after.total.toFixed(1)+')'));
    const b=r.before.starters.filter(Boolean),a=r.after.starters.filter(Boolean);
    const change=(left,right)=>left.filter(p=>!right.some(q=>q.id===p.id)).map(p=>p.name+(p.questionable?' (Q)':'')).join(', ');
    box.append(el('p','Into lineup: '+(change(a,b)||'None')),el('p','Out of lineup: '+(change(b,a)||'None')),
      el('p',cutText(r)));
    if(r.before.missing||r.after.missing)box.append(el('p',r.before.missing+' before / '+r.after.missing+' after without a usable projection (bye, unavailable, or missing).'));
    const details=el('details');details.append(el('summary','See all starter slots'));
    const slots=el('ul');const ptext=p=>p?p.name+(p.questionable?' (Q)':'')+' · '+p.total.toFixed(1):'No eligible projection';
    config.slots.forEach((s,i)=>slots.append(el('li',s.code+': '+ptext(r.before.starters[i])+' → '+ptext(r.after.starters[i]))));
    details.append(slots);box.append(details);return box;
  }
  form.onsubmit=e=>{
    e.preventDefault();clear();
    if(!weekData||Date.now()-loadedAt>=15*60000){clear('Refresh before comparing.');return;}
    const a=teams.A.value,b=teams.B.value;
    if(!snapshot.teams.has(a)||!snapshot.teams.has(b)||a===b){clear('Choose two different LOG teams.');return;}
    if(!sent.A.size&&!sent.B.size){clear('Add at least one player.');return;}
    const A=[...sent.A],B=[...sent.B],core=window.LOGLineupCore;
    if(A.some(p=>!snapshot.teams.get(a).has(p))||B.some(p=>!snapshot.teams.get(b).has(p))){clear('Player ownership changed. Refresh and choose again.');return;}
    try{
      const left=core.scenario(snapshot.teams.get(a),A,B,config,weekData.scores);
      const right=core.scenario(snapshot.teams.get(b),B,A,config,weekData.scores);
      const uncovered=[...A,...B].filter(id=>!weekData.scores.has(id)).map(name);
      clear(uncovered.length ? 'Week '+week.value+' · No usable projection for '+uncovered.join(', ')+'. Only roster counts are shown.' :
        'Week '+week.value+' · Sleeper projections, partial LOG scoring. No roster changes are made.');
      result.append(showTeam(a,left,uncovered.length),showTeam(b,right,uncovered.length));
    }catch(e){clear(e.message);}
  };
  refresh.onclick=load;week.onchange=load;
  addEventListener('hashchange',route);route();
})();
