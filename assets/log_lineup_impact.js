/* Weekly roster scenario only. Does not change selections, quotes or verdicts. */
(function () {
  'use strict';
  const leagueId = '1326679131051532288';
  const origin = 'https://api.sleeper.app';
  const api = origin + '/v1';
  const weeklyProjectionURL = (season,week) => {
    const url=new URL(`${origin}/projections/nfl/${season}/${week}`);
    url.searchParams.set('season_type','regular');positions.forEach(pos=>url.searchParams.append('position[]',pos));
    return url;
  };
  const positions = ['QB','RB','WR','TE','K','DL','LB','DB'];
  const flex = {FLEX:['RB','WR','TE'],SUPER_FLEX:['QB','RB','WR','TE'],IDP_FLEX:['DL','LB','DB']};
  const idOK = x => typeof x === 'string' && /^[1-9][0-9]{0,15}$/.test(x);
  const excluded = new Set(['out','ir','pup','sus','suspended','na','doubtful','inactive','reserve','nfi','retired']);
  const core={QB:['pass_yd','pass_td','pass_int'],RB:['rush_yd','rush_td','rec','rec_yd','rec_td'],
    WR:['rec','rec_yd','rec_td'],TE:['rec','rec_yd','rec_td'],K:['fgm','xpm'],
    DL:['idp_tkl_solo','idp_tkl_ast'],LB:['idp_tkl_solo','idp_tkl_ast'],DB:['idp_tkl_solo','idp_tkl_ast']};
  function settings(doc) {
    if (String(doc?.league_id) !== leagueId ||
        !/^[0-9]{4}$/.test(doc?.season) || !doc?.scoring_settings ||
        !Array.isArray(doc.roster_positions) || doc.roster_positions.length > 65 ||
        !doc.roster_positions.includes('BN')) throw Error('LOG lineup rules unavailable.');
    const codes = doc.roster_positions.filter(s => s !== 'BN');
    const slots = codes.map(code=>({code,eligible:positions.includes(code) ? [code] : flex[code]}));
    const weights=Object.entries(doc.scoring_settings);
    if (!slots.length || slots.some(s=>!s.eligible) || !weights.length ||
        weights.some(([,w])=>!Number.isFinite(w))) throw Error('Unsupported LOG lineup rules.');
    return {slots,cap:doc.roster_positions.length,season:String(doc.season),weights};
  }
  function ownership(rows) {
    if (!Array.isArray(rows) || rows.length !== 12) throw Error('Complete Sleeper rosters unavailable.');
    const teams = new Map(), owners = new Map();
    function ids(xs) {
      if(!Array.isArray(xs) || !xs.every(idOK) || new Set(xs).size!==xs.length)
        throw Error('Sleeper roster is incomplete.');
      return new Set(xs);
    }
    for (const r of rows) {
      const team = String(r?.roster_id);
      if (String(r?.league_id)!==leagueId || !/^(?:[1-9]|1[0-2])$/.test(team) || teams.has(team))
        throw Error('Sleeper rosters could not be verified.');
      if(!Object.hasOwn(r,'taxi')||!Object.hasOwn(r,'reserve')) throw Error('Sleeper roster reserve/taxi data is incomplete.');
      const players=ids(r.players), taxi=ids(r.taxi ?? []), reserve=ids(r.reserve ?? []);
      if (!players.size || [...taxi].some(id=>!players.has(id)||reserve.has(id)) ||
          [...reserve].some(id=>!players.has(id))) throw Error('Sleeper roster is incomplete.');
      for(const id of players) {
        if(owners.has(id)) throw Error('Sleeper returned conflicting player ownership.');
        owners.set(id,team);
      }
      teams.set(team,new Set([...players].filter(id=>!taxi.has(id)&&!reserve.has(id))));
    }
    return {teams,owners};
  }
  function projections(rows, config, week) {
    if (!Array.isArray(rows) || rows.length === 0) throw Error('Weekly projections unavailable.');
    const seen=new Set(), scores=new Map();
    let newest=0;
    for (const row of rows) {
      if (row?.week!==week || row?.season!==config.season || row.season_type!=='regular' ||
          row.category!=='proj' || !idOK(row.player_id) || seen.has(row.player_id))
        throw Error('Sleeper projections did not match the selected week.');
      const id=row.player_id;
      seen.add(id);
      const p=row.player;
      const tags=(Array.isArray(p?.fantasy_positions) ? p.fantasy_positions : [])
        .filter(code=>positions.includes(code) && core[code].every(field=>Number.isFinite(row.stats?.[field])));
      if (!tags.length || !row.game_id || [p?.injury_status,p?.status,row.status].some(value=>excluded.has(String(value??'').trim().toLowerCase())) ||
          !row.stats || typeof row.stats!=='object') continue;
      let total=0, parts=0;
      for (const [stat,weight] of config.weights) {
        if (weight===0 || !Number.isFinite(row.stats[stat])) continue;
        parts++;
        total += row.stats[stat] * weight;
      }
      if (!parts || !Number.isFinite(total) || Math.abs(total)>250) continue;
      const name=[p.first_name,p.last_name].filter(x=>typeof x==='string'&&x.trim()).join(' ').trim();
      if (!name) continue;
      scores.set(id,{id,name,tags,total,questionable:String(p.injury_status??'').toLowerCase()==='questionable'});
      if (Number.isFinite(row.updated_at) && row.updated_at>0 && row.updated_at<=Date.now())
        newest=Math.max(newest,row.updated_at);
    }
    if (!scores.size) throw Error('No usable projections for this week.');
    return {scores,newest};
  }
  // Hungarian assignment. Real-slot bonuses dominate all possible point
  // differences, so a legal negative scorer still fills an otherwise empty slot.
  function optimize(slots, roster, scores) {
    const players=[...new Set(roster)].sort().map(id=>scores.get(id)).filter(Boolean);
    const n=slots.length, count=players.length, m=count+n;
    const bonus=100000, block=1000000;
    const cost=(i,j)=>j>count ? 0 :
      (players[j-1].tags.some(tag=>slots[i-1].eligible.includes(tag))
        ? -bonus-players[j-1].total : block);
    const u=new Float64Array(n+1), v=new Float64Array(m+1);
    const p=new Int32Array(m+1), way=new Int32Array(m+1);
    for(let i=1;i<=n;i++){
      p[0]=i; let j0=0;
      const min=new Float64Array(m+1).fill(Infinity), seen=new Uint8Array(m+1);
      do{
        seen[j0]=1; const i0=p[j0]; let delta=Infinity,j1=0;
        for(let j=1;j<=m;j++){
          if(seen[j]) continue;
          const cur=cost(i0,j)-u[i0]-v[j];
          if(cur<min[j]){min[j]=cur;way[j]=j0;}
          if(min[j]<delta){delta=min[j];j1=j;}
        }
        for(let j=0;j<=m;j++){
          if(seen[j]){u[p[j]]+=delta;v[j]-=delta;} else min[j]-=delta;
        }
        j0=j1;
      }while(p[j0]!==0);
      do{const last=way[j0];p[j0]=p[last];j0=last;}while(j0);
    }
    const starters=Array(n).fill(null);
    for(let j=1;j<=count;j++) if(p[j] && cost(p[j],j)!==block) starters[p[j]-1]=players[j-1];
    return {starters,total:starters.reduce((sum,row)=>sum+(row?.total??0),0),
      filled:starters.filter(Boolean).length,missing:roster.filter(id=>!scores.has(id)).length};
  }
  function scenario(roster, sent, received, config, scores) {
    const before=[...roster], next=before.filter(id=>!sent.includes(id)).concat(received);
    if(new Set(next).size!==next.length) throw Error('Duplicate player in scenario.');
    return {before:optimize(config.slots,before,scores),after:optimize(config.slots,next,scores),
      cap:config.cap,beforeSize:before.length,afterSize:next.length,cuts:Math.max(0,next.length-config.cap),next};
  }
  function sideTeams(snapshot,data,manual) {
    const out={};
    const seen=new Set();
    for(const side of ['A','B']){
      const owners=new Set();
      for(const a of data[side]){
        if(!idOK(a.id)) throw Error(`${a.name || 'A player'} has no verified Sleeper ID. Add the matched player, not a What-if quote.`);
        if(seen.has(a.id)) throw Error('The same player is on both sides of the trade.');
        seen.add(a.id);
        const owner=snapshot.owners.get(a.id);
        if(!owner) throw Error(`${a.name || 'A player'} is not on a verified LOG roster.`);
        owners.add(owner);
      }
      if(owners.size>1) throw Error(`Side ${side} sends players from multiple LOG teams.`);
      const verified=[...owners][0];
      if(manual[side] && verified && manual[side]!==verified)
        throw Error(`Side ${side} team does not own every player it sends.`);
      out[side]=verified || manual[side];
    }
    if(out.A&&out.A===out.B) throw Error('Select two different LOG teams.');
    return out;
  }

  const refreshAfterMs=15*60*1000;
  function projectedDelta(result,slots){
    if(result.before.filled!==slots || result.after.filled!==slots)return null;
    return Math.round((result.after.total-result.before.total)*10)/10;
  }
  const signedPoints=value=>value==null?'Points unavailable':`${value>0?'+':''}${value.toFixed(1)} projected pts`;
  if(typeof module!=='undefined' && module.exports) module.exports={settings,ownership,projections,optimize,scenario,sideTeams,weeklyProjectionURL,projectedDelta};
  if(typeof window==='object')window.LOGLineupCore=Object.freeze({settings,ownership,projections,scenario,weeklyProjectionURL,projectedDelta});
  if(typeof document==='undefined') return;
  const root=document.getElementById('logLineupImpact');
  if(!root) return;
  const week=root.querySelector('[data-impact-week]');
  const selects={A:root.querySelector('[data-impact-team-a]'),B:root.querySelector('[data-impact-team-b]')};
  const status=root.querySelector('[data-impact-status]');
  const body=root.querySelector('[data-impact-results]');
  const refresh=root.querySelector('[data-impact-refresh]');
  let input={A:[],B:[],names:{}}, initialized=false, busy=false, token=0, checkedAt=null, expiryTimer=null;
  let lastLoadError=false;
  const meter=document.getElementById('decisionLineupMount') || document.querySelector('.meter-wrap');
  const preview=meter ? document.createElement('section') : null;
  let previewText, previewButton, previewRows;
  if(preview){
    preview.className='log-impact-preview';
    preview.hidden=true;
    preview.setAttribute('aria-label','Lineup Impact');
    previewText=document.createElement('p');
    previewText.setAttribute('role','status');
    previewRows=document.createElement('ul');
    previewButton=document.createElement('button');
    previewButton.type='button';
    previewButton.className='tab-btn';
    previewButton.setAttribute('aria-controls','logLineupImpact');
    previewButton.textContent='Check lineup impact';
    preview.append(previewText,previewRows,previewButton);
    meter.append(preview);
    previewButton.addEventListener('click',()=>{
      root.open=true;
      if(!initialized || !baseline || Date.now()-checkedAt>=refreshAfterMs){
        initialized=true;
        if(!busy)load(!checkedAt && !week.value);
      }
      root.scrollIntoView({block:'nearest'});
      root.querySelector('summary')?.focus({preventScroll:true});
    });
  }
  let config=null, snapshot=null, baseline=null;
  let dataKey='', renderedKey='';
  let benchQuotes=()=>[];
  const wait=async(url,signal)=>{
    const r=await fetch(url,{cache:'no-store',signal});
    if(!r.ok) throw Error('Sleeper data could not be loaded. Try Refresh.');
    return r.json();
  };
  function node(tag,txt,className){
    const n=document.createElement(tag);
    if(txt!==undefined)n.textContent=txt;
    if(className)n.className=className;
    return n;
  }
  const teamName=id=>input.names[id] || `LOG team ${id}`;
  function syncOptions(){
    for(const side of ['A','B']){
      const select=selects[side], chosen=select.value;
      const names=Array.from({length:12},(_,i)=>String(i+1)).map(id=>[id,teamName(id)]);
      if(select.dataset.signature===JSON.stringify(names))continue;
      select.dataset.signature=JSON.stringify(names);
      select.replaceChildren(new Option(`Auto from Side ${side} players`,''),...names.map(([id,name])=>new Option(name,id)));
      select.value=chosen;
    }
  }
  function playerText(p){return p ? p.name+(p.questionable?' (Q)':'')+' · '+p.total.toFixed(1) : 'No eligible projection';}
  function showTeam(side,id,result){
    const card=node('section',undefined,'log-impact-team');
    card.append(node('h4',`Side ${side} · ${teamName(id)}`));
    const b=result.before,a=result.after;
    const d=projectedDelta(result,config.slots.length);
    if(d!==null){
      card.append(node('p',`${d>0?'+':''}${d.toFixed(1)} partial projected LOG pts`,'log-impact-total'));
      card.append(node('p',`${b.total.toFixed(1)} before → ${a.total.toFixed(1)} after`));
    }else{
      card.append(node('p',`No complete points comparison · ${b.filled}/${config.slots.length} starters projected before, ${a.filled}/${config.slots.length} after.`));
    }
    if(result.cuts){
      card.append(node('p',`${result.cuts} required ${result.cuts===1?'cut':'cuts'} · ${result.afterSize} players for ${result.cap} active spots. Counts before any IR/taxi moves.`,'log-impact-cuts'));
      const starters=new Set(a.starters.filter(Boolean).map(p=>p.id));
      const bench=result.next.filter(id=>!starters.has(id));
      const quotes=benchQuotes(bench);
      if(a.filled===config.slots.length && quotes.length===bench.length && quotes.length>=result.cuts){
        const names=quotes.sort((l,r)=>l.value-r.value||l.name.localeCompare(r.name))
          .slice(0,result.cuts).map(p=>p.name);
        card.append(node('p','Cut candidates (lowest FV outside projected starters): '+names.join(', ')));
      } else card.append(node('p','No named cuts: projected starters or bench prices are incomplete.'));
    }else card.append(node('p',`No cut required · ${result.afterSize}/${result.cap} active spots.`));
    if(b.missing||a.missing) card.append(node('p',`${b.missing} before / ${a.missing} after without a usable projection (including bye or unavailable players).`));
    const bIds=new Set(b.starters.filter(Boolean).map(p=>p.id));
    const aIds=new Set(a.starters.filter(Boolean).map(p=>p.id));
    const enters=a.starters.filter(p=>p&&!bIds.has(p.id)), exits=b.starters.filter(p=>p&&!aIds.has(p.id));
    if(enters.length||exits.length){
      if(enters.length) card.append(node('p','Into lineup: '+enters.map(p=>p.name).join(', ')));
      if(exits.length) card.append(node('p','Out of lineup: '+exits.map(p=>p.name).join(', ')));
    } else card.append(node('p','Same starters among players with projections.'));
    const details=node('details'), list=node('ul',undefined,'log-impact-slots');
    details.append(node('summary','See all starter slots'));
    config.slots.forEach((s,i)=>list.append(node('li',`${s.code}: ${playerText(b.starters[i])} → ${playerText(a.starters[i])}`)));
    details.append(list); card.append(details); body.append(card);
  }
  function updatePreview(message,results=null){
    if(!preview)return;
    preview.hidden=!(input.tradeComplete ?? (input.A.length>0 && input.B.length>0)) || (!input.A.length&&!input.B.length);
    if(preview.hidden){
      previewText.textContent='';
      previewRows.replaceChildren();
      return;
    }
    previewButton.disabled=busy;
    previewButton.textContent=busy?'Checking…':(results?'Lineup details':'Check lineup impact');
    preview.setAttribute('aria-busy',String(busy));
    previewText.textContent=message;
    previewRows.replaceChildren();
    if(results)for(const side of ['A','B']){
      const result=results[side],d=projectedDelta(result,config.slots.length);
      const cuts=result.cuts?result.cuts+' '+(result.cuts===1?'cut':'cuts')+' required':'No cut';
      previewRows.append(node('li',`Side ${side}: ${signedPoints(d)} · ${cuts}`));
    }
  }
  function render(){
    if(!initialized){
      updatePreview('Weekly lineup projections · separate from the trade verdict.');
      return;
    }
    if(busy){updatePreview('Checking Sleeper rosters and projections…');return;}
    if(!baseline || !snapshot){
      updatePreview(lastLoadError?'Lineup projections unavailable. Try again.':'Weekly lineup projections · separate from the trade verdict.');
      return;
    }
    if(!Number.isFinite(checkedAt) || Date.now()-checkedAt>=refreshAfterMs){
      status.textContent='Lineup data is more than 15 minutes old. Refresh before using it.';
      body.replaceChildren();
      updatePreview('Lineup data is more than 15 minutes old. Refresh to compare.');
      return;
    }
    syncOptions();
    const key=JSON.stringify([dataKey,input,selects.A.value,selects.B.value]);
    if(key===renderedKey)return;
    renderedKey=key;
    body.replaceChildren();
    if(!input.A.length&&!input.B.length){
      status.textContent='Add a rostered player to compare both teams. Picks do not add weekly points or fill a roster spot.';
      updatePreview('');
      return;
    }
    try{
      const match=sideTeams(snapshot,input,{A:selects.A.value,B:selects.B.value});
      if(!match.A||!match.B){
        status.textContent=`Choose the LOG team on Side ${match.A?'B':'A'} to see both lineups.`;
        updatePreview(status.textContent);
        return;
      }
      const results={};
      for(const side of ['A','B']){
        const other=side==='A'?'B':'A';
        results[side]=scenario(snapshot.teams.get(match[side]),input[side].map(p=>p.id),
          input[other].map(p=>p.id),config,baseline.scores);
      }
      for(const side of ['A','B'])showTeam(side,match[side],results[side]);
      status.textContent=`Week ${week.value} · Sleeper projections · partial LOG scoring${baseline.newest?' · newest provider update '+new Date(baseline.newest).toLocaleString():''}`;
      updatePreview(`Week ${week.value} lineup impact · partial LOG scoring`,results);
    }catch(err){
      body.replaceChildren();
      status.textContent=err.message;
      updatePreview('Lineup comparison unavailable. Open for details.');
    }
  }
  async function load(useCurrentWeek=false){
    const revision=++token, ctl=new AbortController(), timer=setTimeout(()=>ctl.abort(),16000);
    busy=true;lastLoadError=false;refresh.disabled=true;week.disabled=true;
    baseline=null;body.replaceChildren();status.textContent='Checking Sleeper rosters and projections…';
    render();
    try{
      let [league, rosters, nfl]=await Promise.all([
        wait(`${api}/league/${leagueId}`,ctl.signal),wait(`${api}/league/${leagueId}/rosters`,ctl.signal),
        wait(`${api}/state/nfl`,ctl.signal)
      ]);
      const checked=settings(league), owned=ownership(rosters);
      if(nfl?.season!==checked.season||nfl.season_type!=='regular'||
          !Number.isInteger(nfl.display_week) || nfl.display_week<1 || nfl.display_week>18)
        throw Error('Weekly projections are not available for this LOG season.');
      if(revision!==token)return;
      const min=nfl.display_week;
      const max=Math.min(18,min+2);
      const defaultWeek=Math.min(max,min+1);
      const requested=Number(week.value), target=(!useCurrentWeek&&requested>=min&&requested<=max)?requested:defaultWeek;
      week.replaceChildren(...Array.from({length:max-min+1},(_,i)=>new Option(`Week ${min+i}`,min+i)));
      week.value=String(target);
      const projected=projections(await wait(weeklyProjectionURL(checked.season,target).toString(),ctl.signal),checked,target);
      if(revision!==token)return;
      config=checked;snapshot=owned;baseline=projected;dataKey=String(revision);
      checkedAt=Date.now();
      clearTimeout(expiryTimer);
      expiryTimer=setTimeout(render,refreshAfterMs+10);
    }catch(err){
      if(revision===token){
        lastLoadError=true;
        status.textContent=err.name==='AbortError'?'Sleeper timed out. Try Refresh.':err.message;
      }
    }finally{
      clearTimeout(timer);
      if(revision===token){busy=false;refresh.disabled=false;week.disabled=false;render();}
    }
  }
  root.addEventListener('toggle',()=>{
    if(!root.open)return;
    if(!initialized){initialized=true;load(true);}else render();
  });
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)render();});
  week.addEventListener('change',()=>load());
  refresh.addEventListener('click',()=>load());
  for(const select of Object.values(selects)) select.addEventListener('change',render);
  window.logLineupImpactUpdate = (next,lookup)=>{input=next;benchQuotes=lookup;render();};
  if(typeof window.logLineupImpactSync==='function')window.logLineupImpactSync();
  if(root.open&&!initialized){initialized=true;load(true);}
})();
