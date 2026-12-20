/* Completed Sleeper receipts only. This section is independent of quote/valuation state. */
(function () {
  'use strict';
  const PAGE_SIZE = 12;
  const dataRoot = 'https://raw.githubusercontent.com/ajknoll23-code/LOG-Trade-Calculator/refs/heads/main/data/';
  async function readCurrent(name, parse) {
    for(const url of [dataRoot+name,'data/'+name]){
      const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),8000);
      try{
        const r=await fetch(url,{cache:'no-cache',signal:controller.signal});
        if(r.ok)return parse(await r.json());
      }catch(_error){ /* try the static deployment copy */ }
      finally{clearTimeout(timer);}
    }
    throw new Error('Data unavailable');
  }
  const fmtPoints = n => Number(n).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
  const rosterLabel = id => 'Roster #' + id;
  const dateFormat = new Intl.DateTimeFormat('en-US', {
    month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'
  });
  const normalized = value => String(value ?? '').normalize('NFKD')
    .replace(/[\u0300-\u036f'’]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  const ordinal = n => n+((n%100>=11&&n%100<=13)?'th':({1:'st',2:'nd',3:'rd'}[n%10]||'th'));
  const labelPick = p => `${p.season} ${ordinal(p.round)} · via roster #${p.original_roster_id}`;
  function text(tag, value, className) {
    const el = document.createElement(tag);
    if (value != null) el.textContent = value;
    if (className) el.className = className;
    return el;
  }
  function labeled(labelText, input) {
    const label = text('label', null);
    label.append(text('span', labelText), input);
    return label;
  }
  function option(select, value, label) { select.add(new Option(label, value)); }
  function timeMs(value) {
    return Number.isSafeInteger(value) && value >= Date.UTC(2020, 0, 1) &&
      value <= Date.now() + 86400000 ? value : 0;
  }
  function hasInt(value, max) { return Number.isSafeInteger(value) && value > 0 && value <= max; }
  function isObject(value) { return !!value && typeof value === 'object' && !Array.isArray(value); }
  function parseArchive(raw) {
    if (!isObject(raw) || !Array.isArray(raw.seasons) || !raw.seasons.length ||
        !Array.isArray(raw.trade_comps)) throw new Error('Invalid trade archive');
    const seasons = new Map();
    for (const season of raw.seasons) {
      if (!isObject(season) || !/^20\d{2}$/.test(season.season) || seasons.has(season.season) ||
          !Array.isArray(season.roster_positions) || !isObject(season.scoring_settings)) {
        throw new Error('Invalid season format');
      }
      seasons.set(season.season, season);
    }
    const tradeIds = new Set();
    const trades = raw.trade_comps.map(trade => {
      if (!isObject(trade) || typeof trade.transaction_id !== 'string' ||
          !/^\d+$/.test(trade.transaction_id) ||
          !seasons.has(trade.league_season) || !hasInt(trade.week, 18) ||
          !Array.isArray(trade.sides) || trade.sides.length < 2) {
        throw new Error('Invalid trade receipt');
      }
      const key = trade.league_season + ':' + trade.transaction_id;
      if (tradeIds.has(key)) throw new Error('Duplicate receipt');
      tradeIds.add(key);
      const rosters = new Set();
      for (const side of trade.sides) {
        if (!isObject(side) || !hasInt(side.roster_id, 100) || rosters.has(side.roster_id) ||
            !Array.isArray(side.received_players) ||
              !side.received_players.every(p => isObject(p) && typeof p.name === 'string' && !!p.name) ||
            !Array.isArray(side.received_picks) ||
              !side.received_picks.every(p => isObject(p) && /^20\d{2}$/.test(p.season) &&
                hasInt(p.round, 50) && hasInt(p.original_roster_id, 100)) ||
            !Array.isArray(side.received_faab) ||
              !side.received_faab.every(n => hasInt(n, 100000))) {
          throw new Error('Invalid receipt assets');
        }
        rosters.add(side.roster_id);
      }
      const created = timeMs(trade.created);
      const completed = timeMs(trade.completed);
      const validCompletion = completed && completed >= created;
      const when = validCompletion ? completed : created;
      const hasPicks = trade.sides.some(s => s.received_picks.length);
      const hasFAAB = trade.sides.some(s => s.received_faab.length);
      const countAssets = s => s.received_players.length + s.received_picks.length + s.received_faab.length;
      const hasPlayers = trade.sides.some(s => s.received_players.length);
      if (!trade.sides.some(countAssets)) throw new Error('Empty receipt');
      const shape = trade.sides.map(countAssets).sort((a,b) => a-b).join(' for ');
      const searchable = trade.sides.map(side => [...side.received_players.map(p => p.name),
        ...side.received_picks.map(labelPick)].map(normalized).join(' ')).join(' ');
      return { ...trade, hasPicks, hasFAAB, hasPlayers, shape, searchable, when, validCompletion };
    }).sort((a,b) => b.when-a.when || b.transaction_id.localeCompare(a.transaction_id));
    return { seasons, trades, teamNames:archiveTeamNames(raw,seasons), synced: timeMs(Math.round(raw.synced_at * 1000)) };
  }

  function formatLabel(season) {
    const slots = season.roster_positions;
    const idp = slots.filter(s => ['DL', 'LB', 'DB', 'IDP_FLEX'].includes(s)).length;
    const total = slots.filter(s => s !== 'BN').length;
    const solo = season.scoring_settings.idp_tkl_solo;
    return `${total} starters · ${idp} IDP · ${slots.includes('SUPER_FLEX') ? 'Superflex' : '1 QB'}` +
      (typeof solo === 'number' ? ` · ${solo} pts/solo tackle` : '');
  }
  function sameFormat(a,b) {
    const sorted = object => JSON.stringify(Object.entries(object).sort(([a],[b]) => a.localeCompare(b)));
    return JSON.stringify([...a.roster_positions].sort()) === JSON.stringify([...b.roster_positions].sort()) &&
      sorted(a.scoring_settings) === sorted(b.scoring_settings);
  }

  function parseGrades(raw) {
    if (raw?.schema_version !== 2 || !isObject(raw.grades) || !isObject(raw.through) ||
        !Object.entries(raw.through).every(([year,week])=>/^20\d{2}$/.test(year) && Number.isInteger(week)&&week>=0&&week<=18) ||
        !timeMs(raw.generated_at)) throw new Error('Invalid grade snapshot');
    return raw;
  }
  function sameAsset(grade,expected) {
    if (!isObject(grade) || grade.type!==expected.type || !['scored','incomplete','pending_pick','unverified_pick','unverified_time','not_scored'].includes(grade.status) ||
        !['scored','pick_moved','incomplete','pending_pick','unverified_pick','unknown','not_scored'].includes(grade.team_status) ||
        [grade.points,grade.team_points].some(n=>n!==null&&(!Number.isFinite(n)||Math.abs(n)>100000))) return false;
    const careerNumeric=['scored','incomplete'].includes(grade.status);
    const teamNumeric=['scored','incomplete','pick_moved'].includes(grade.team_status);
    if (careerNumeric!==(grade.points!==null)||teamNumeric!==(grade.team_points!==null)||
        (grade.team_status==='pick_moved'&&(expected.type!=='pick'||grade.team_points!==0))||
        (grade.status==='pending_pick'&&(expected.type!=='pick'||grade.name!==undefined))) return false;
    if (expected.type==='player') return grade.player_id===expected.player_id && typeof grade.name==='string';
    if (expected.type==='pick') return String(grade.season)===String(expected.season) && grade.round===expected.round &&
      grade.original_roster_id===expected.original_roster_id && (grade.name===undefined || (typeof grade.name==='string'&&hasInt(grade.overall,1000)&&hasInt(grade.drafted_by,100)));
    return grade.amount===expected.amount;
  }
  function matchGrade(trade,snapshot) {
    const row = snapshot?.grades?.[trade.league_season+':'+trade.transaction_id];
    if (!row || row.trade_id!==trade.transaction_id || row.season!==trade.league_season ||
        !['graded','open_picks','incomplete'].includes(row.status) || !Array.isArray(row.sides) ||
        row.sides.length!==trade.sides.length || !Array.isArray(row.leaders) ||
        !row.leaders.every(x=>trade.sides.some(s=>s.roster_id===x)) || !Number.isFinite(row.margin) || row.margin<0 ||
        !['graded','open_picks','incomplete'].includes(row.team_status) || !Array.isArray(row.team_leaders) ||
        !row.team_leaders.every(x=>trade.sides.some(s=>s.roster_id===x)) ||
        !Number.isFinite(row.team_margin) || row.team_margin<0) return null;
    const normalizedSides=[];
    for(const side of trade.sides){
      const found=row.sides.filter(g=>g?.roster_id===side.roster_id);
      if(found.length!==1) return null;
      const g=found[0];
      if (!Array.isArray(g.assets) || !Number.isFinite(g.points) || !Number.isFinite(g.team_points)) return null;
      const expected=[...side.received_players.map(p=>({...p,type:'player'})),...side.received_picks.map(p=>({...p,type:'pick'}))];
      if(side.received_faab.length)expected.push({type:'faab',amount:side.received_faab.reduce((a,b)=>a+b,0)});
      if(expected.length!==g.assets.length) return null;
      const unused=g.assets.slice(), assets=[];
      for(const p of expected){
        const j=unused.findIndex(a=>sameAsset(a,p));
        if(j<0) return null;
        assets.push(unused.splice(j,1)[0]);
      }
      if(Math.abs(g.points-assets.reduce((n,a)=>n+(a.points||0),0))>=.011 ||
         Math.abs(g.team_points-assets.reduce((n,a)=>n+(a.team_points||0),0))>=.011) return null;
      normalizedSides.push({...g,assets});
    }
    // The summary state must reconcile to the matched assets as well as the sums.
    // An unresolved pick is Open on both leaderboards, even after that pick has moved.
    const assets=normalizedSides.flatMap(side=>side.assets);
    const open=assets.some(asset=>asset.status==='pending_pick');
    const expectedStatus=assets.some(asset=>!['scored','pending_pick','not_scored'].includes(asset.status))
      ?'incomplete':open?'open_picks':'graded';
    const expectedTeamStatus=assets.some(asset=>!['scored','pending_pick','pick_moved','not_scored'].includes(asset.team_status))
      ?'incomplete':open?'open_picks':'graded';
    if(row.status!==expectedStatus||row.team_status!==expectedTeamStatus)return null;
    function matchesOutcome(field, leaders, margin){
      const totals=normalizedSides.map(s=>[s.roster_id,Math.round(s[field]*100)]).sort((a,b)=>b[1]-a[1]);
      const top=totals.filter(a=>a[1]===totals[0][1]).map(a=>a[0]);
      return leaders.length===top.length && new Set(leaders).size===top.length &&
        top.every(id=>leaders.includes(id)) && Math.round(margin*100)===totals[0][1]-totals[1][1];
    }
    if (!matchesOutcome('points',row.leaders,row.margin) ||
        !matchesOutcome('team_points',row.team_leaders,row.team_margin)) return null;
    return {...row,sides:normalizedSides};
  }
  function sideGrade(grade, roster) {
    if (!grade) return 'Pending';
    if (grade.team_status==='open_picks') return 'Open';
    if (grade.team_status!=='graded') return 'Partial';
    if (!grade.team_leaders.includes(roster)) return 'Loss';
    return grade.team_leaders.length===1 ? 'Win' : 'Tie';
  }
  function leaderboardRows(archive, gradeData, year='all') {
    const latest=[...archive.seasons.keys()].sort().at(-1);
    const labelYear=year==='all'?latest:year;
    const rows=new Map();
    function row(id) {
      if (!rows.has(id)) rows.set(id,{id,
        name:archive.teamNames.get(labelYear+':'+id)||archive.teamNames.get(latest+':'+id)||rosterLabel(id),
        wins:0,losses:0,ties:0,graded:0,pending:0,trades:0,pointsFor:0,pointsAgainst:0,net:0,totalNet:0});
      return rows.get(id);
    }
    // Franchise identity is the stable roster ID across linked LOG seasons.
    for(const key of archive.teamNames.keys()){
      const [y,id]=key.split(':');
      if((y===labelYear||y===latest)&&hasInt(Number(id),100)) row(Number(id));
    }
    const accepted=new Map();
    let graded=0,pending=0;
    const cents=n=>Math.round(n*100);
    for (const t of archive.trades) {
      if (year!=='all' && t.league_season!==year) continue;
      const g=matchGrade(t,gradeData);
      if(g)accepted.set(t.transaction_id,g);
      const settled=g?.team_status==='graded';
      if(settled)graded++; else pending++;
      const teamSum=settled?g.sides.reduce((n,s)=>n+cents(s.team_points),0):0;
      const rawSum=settled?g.sides.reduce((n,s)=>n+cents(s.points),0):0;
      for(const [i,side] of t.sides.entries()){
        const r=row(side.roster_id);
        r.trades++;
        if(!settled){r.pending++;continue;}
        r.graded++;
        const outcome=sideGrade(g,r.id);
        if(outcome==='Win')r.wins++;
        else if(outcome==='Loss')r.losses++;
        else r.ties++;
        const p=cents(g.sides[i].team_points), q=cents(g.sides[i].points);
        // Future multi-team deals use the mean of the other sides for net pts.
        const opponents=t.sides.length-1, against=(teamSum-p)/opponents;
        r.pointsFor+=p; r.pointsAgainst+=against; r.net+=p-against;
        r.totalNet+=q-(rawSum-q)/opponents;
      }
    }
    const standings=[...rows.values()].sort((a,b)=>Number(b.graded>0)-Number(a.graded>0)||
      Math.round(b.net)-Math.round(a.net)||b.wins-a.wins||a.name.localeCompare(b.name)||a.id-b.id);
    let rank=0,previous=null;
    standings.forEach((r,i)=>{
      if(!r.graded){r.rank=null;return;}
      const thisNet=Math.round(r.net);
      if(previous!==thisNet)rank=i+1;
      previous=thisNet;
      r.rank=rank;
    });
    return {standings,graded,pending,accepted};
  }

  function dashboardStats(archive, snapshot, year='all', roster=null) {
    const volume=new Map([...archive.seasons.keys()].sort().filter(y=>year==='all'||y===year)
      .map(y=>[y,{year:y,count:0,graded:0}]));
    const mix={players:0,picks:0,mixed:0,faab:0};
    const partners=new Map(), flips=[];
    const totals={deals:0,packages:0,graded:0,open:0,pending:0,decisive:0,
      pickEntries:0,resolved:0,undrafted:0,moved:0};
    for(const t of archive.trades){
      if(!volume.has(t.league_season)||roster!==null&&!t.sides.some(s=>s.roster_id===roster))continue;
      const v=volume.get(t.league_season);
      v.count++;
      totals.deals++;
      mix[t.hasFAAB?'faab':t.hasPicks?(t.hasPlayers?'mixed':'picks'):'players']++;
      if(t.sides.some(s=>s.received_players.length+s.received_picks.length>1))totals.packages++;
      totals.pickEntries+=t.sides.reduce((n,s)=>n+s.received_picks.length,0);
      const ids=t.sides.map(s=>s.roster_id).sort((a,b)=>a-b);
      if(roster!==null){
        for(const id of ids.filter(x=>x!==roster)){
          const k=String(id);
          const row=partners.get(k)||{ids:[id],count:0};
          row.count++; partners.set(k,row);
        }
      }else if(ids.length===2){
        const k=ids.join(':');
        const row=partners.get(k)||{ids,count:0};
        row.count++; partners.set(k,row);
      }
      const g=matchGrade(t,snapshot);
      if(g?.team_status==='graded'){totals.graded++;v.graded++;}
      else if(g?.team_status==='open_picks')totals.open++;
      else totals.pending++;
      if(!g)continue;
      for(const a of g.sides.flatMap(s=>s.assets).filter(a=>a.type==='pick')){
        if(exactPickSlot(a)){totals.resolved++;if(a.team_status==='pick_moved')totals.moved++;}
        else if(a.status==='pending_pick')totals.undrafted++;
      }
      if(g.team_status==='graded'&&g.status==='graded'&&g.team_leaders.length===1&&g.leaders.length===1){
        totals.decisive++;
        if(g.team_leaders[0]!==g.leaders[0])flips.push({trade:t,grade:g});
      }
    }
    return {...totals,mix,volume:[...volume.values()],
      partners:[...partners.values()].sort((a,b)=>b.count-a.count||a.ids[0]-b.ids[0]||(a.ids[1]||0)-(b.ids[1]||0)),
      flips:flips.sort((a,b)=>b.grade.team_margin-a.grade.team_margin||b.trade.when-a.trade.when||
        a.trade.transaction_id.localeCompare(b.trade.transaction_id))};
  }
  function teamName(teamNames, year, id) {
    return teamNames.get(year+':'+id) || rosterLabel(id);
  }
  function archiveTeamNames(raw, seasons) {
    const names=new Map(), candidates=new Map();
    for (const t of Array.isArray(raw.trades_with_picks)?raw.trades_with_picks:[]) {
      if (!seasons.has(t?.league_season) || !Array.isArray(t.sides)) continue;
      for (const s of t.sides) {
        const name=cleanTeam(s?.team_name);
        if (!name || !hasInt(s.roster_id,100)) continue;
        const key=t.league_season+':'+s.roster_id;
        if (!candidates.has(key)) candidates.set(key,new Set());
        candidates.get(key).add(name);
      }
    }
    for (const [key, values] of candidates)
      if(values.size===1) names.set(key,[...values][0]);
    for (const year of seasons.keys()) {
      const source=raw.team_labels_by_season?.[year];
      if (!isObject(source)) continue;
      for (const [id,value] of Object.entries(source)) {
        const name=cleanTeam(value);
        if (/^[1-9]\d{0,2}$/.test(id)&&Number(id)<=100&&name) names.set(year+':'+id,name);
      }
    }
    return names;
  }
  function cleanTeam(value) {
    if (typeof value!=='string') return '';
    const name=value.trim();
    return name.length && name.length<=120 ? name : '';
  }
  function pickName(p) {
    return p.draft_type==='startup' ? `${p.season} Startup R${p.round}` : `${p.season} Round ${p.round}`;
  }
  // LOG uses 12 seats in its verified draft archive. Overall selection,
  // not the originating roster or a Sleeper draft seat, determines the slot.
  const DRAFT_SEATS=12;
  const slotCode=(year,round,slot)=>year+' '+round+'.'+String(slot).padStart(2,'0');
  function exactPickSlot(a) {
    if(a?.type!=='pick'||typeof a.name!=='string'||!a.name.trim()||
        !/^20\d{2}$/.test(String(a.season))||!hasInt(a.round,50)||!hasInt(a.overall,1000))return '';
    const within=a.overall-DRAFT_SEATS*(a.round-1);
    return hasInt(within,DRAFT_SEATS)?slotCode(a.season,a.round,within):'';
  }
  function searchParts(value) {
    const slots=[];
    const rest=value.replace(/\b(20\d{2})\s+(\d{1,2})\.(\d{1,2})\b(?!\.)/g,(_match,year,r,s)=>{
      const round=Number(r),slot=Number(s);
      slots.push(hasInt(round,50)&&hasInt(slot,DRAFT_SEATS)?slotCode(year,round,slot):null);
      return ' ';
    });
    return {slots,terms:normalized(rest).split(/\s+/).filter(Boolean)};
  }
  function teamDelta(grade,roster) {
    if(grade?.team_status!=='graded'||grade.sides.length!==2)return null;
    const own=grade.sides.find(side=>side.roster_id===roster);
    const other=grade.sides.find(side=>side.roster_id!==roster);
    if(!own||!other||!Number.isFinite(own.team_points)||!Number.isFinite(other.team_points))return null;
    return Math.round(own.team_points*100)-Math.round(other.team_points*100);
  }
  function compareTeamTrades(a,b,accepted,roster,worst) {
    const x=teamDelta(accepted.get(a.transaction_id),roster),y=teamDelta(accepted.get(b.transaction_id),roster);
    if(x===null&&y!==null)return 1;
    if(y===null&&x!==null)return -1;
    return (x===null?0:worst?x-y:y-x)||b.when-a.when||a.transaction_id.localeCompare(b.transaction_id);
  }
  function scoreValue(n) {
    return Number.isFinite(n) ? fmtPoints(n) : '—';
  }
  function scoreCardScore(label, value, leading) {
    const score=text('div',null,'log-scorecell'+(leading?' log-scorecell-leader':''));
    score.append(text('dt',label),text('dd',scoreValue(value)));
    return score;
  }
  function asAssets(side, grade) {
    return grade ? grade.assets.map(a=>a.type==='player'
      ? {...a,name:side.received_players.find(p=>p.player_id===a.player_id)?.name ?? a.name} : a)
      : [...side.received_players.map(p=>({...p,type:'player'})),
         ...side.received_picks.map(p=>({...p,type:'pick'})),
         ...side.received_faab.map(amount=>({amount,type:'faab'}))];
  }
  function assetRow(a, graded) {
    const li=text('li',null,'log-score-asset');
    const label=a.type==='faab' ? '$'+a.amount+' FAAB' : (a.name || pickName(a));
    li.append(text('strong',label,'log-score-asset-name'));
    if(a.type==='pick') {
      const meta=a.name ? (exactPickSlot(a)||pickName(a)) : a.status==='pending_pick' ? 'Not drafted yet' : 'Draft pick';
      li.append(text('small',meta,'log-score-asset-meta'));
    }
    if(graded && a.type!=='faab' && (Number.isFinite(a.team_points)||Number.isFinite(a.points))){
      const points=text('small',null,'log-score-asset-points');
      points.append(text('span',scoreValue(a.team_points)+' team'),text('span',scoreValue(a.points)+' total'));
      li.append(points);
    }
    return li;
  }
  function tradePermalink(id) {
    const url=new URL(window.location.href);
    url.searchParams.delete('comps');
    url.searchParams.set('trade',id);
    url.hash='trade-comps';
    return url.href;
  }
  function card(trade, seasons, newestSeason, grade, names) {
    const article=text('article',null,'log-trade-comp-card');
    article.dataset.tradeId=trade.transaction_id;
    const fullName=id=>teamName(names,trade.league_season,id);
    const header=text('header',null,'log-score-header');
    const title=text('h3',null);
    if(trade.when){
      const dt=text('time',dateFormat.format(trade.when));
      dt.dateTime=new Date(trade.when).toISOString();
      const link=text('a',null,'log-trade-receipt-link');
      link.href=tradePermalink(trade.transaction_id);
      link.setAttribute('aria-label','Link to trade on '+dt.textContent);
      link.append(dt);
      title.append(link);
      if(!trade.validCompletion)title.append(' (submitted)');
    } else title.textContent='Date unavailable';
    const teamStatus=grade?.team_status;
    const settledLead=teamStatus==='graded' && grade.team_leaders.length===1;
    const chip=!grade?'Points pending':teamStatus==='open_picks'?'Open picks':
      teamStatus==='incomplete'?'Partial points':settledLead?'':'Team pts tied';
    header.append(title);
    if(chip)header.append(text('span',chip,'log-score-chip'));
    article.append(header);
    const sides=text('div',null,'log-trade-comp-sides');
    const notes=[];
    for(const [i,side] of trade.sides.entries()){
      const group=text('section',null,'log-trade-comp-side');
      const name=text('h4',fullName(side.roster_id));
      name.title=rosterLabel(side.roster_id)+' · '+trade.league_season;
      const outcome=sideGrade(grade,side.roster_id);
      const badge=text('p','Grade: '+outcome,'log-trade-side-grade');
      badge.dataset.outcome=outcome.toLowerCase();
      group.append(name,badge);
      const g=grade?.sides[i];
      const box=text('dl',null,'log-trade-grade-compare');
      box.append(scoreCardScore('Team pts',g?.team_points,settledLead && grade.team_leaders[0]===side.roster_id),
        scoreCardScore('Total pts',g?.points,false));
      if(settledLead && grade.team_leaders[0]===side.roster_id)
        box.firstElementChild.setAttribute('aria-label','Team points leader');
      group.append(box,text('p','Received','log-score-received'));
      const assets=asAssets(side,g);
      const list=text('ul',null,'log-score-assets');
      const showIndividual=Boolean(g)&&assets.filter(a=>a.type!=='faab').length>1;
      for(const a of assets){
        list.append(assetRow(a,showIndividual));
        if(a.type==='pick'){
          const pickTeam=teamName(names,String(a.season),a.original_roster_id);
          let path=(exactPickSlot(a)||pickName(a))+' · via '+pickTeam;
          if(a.name){
            path += ' · #'+a.overall+' overall became '+a.name;
            if(a.drafted_by!==side.roster_id)
              path += ' · drafted by '+teamName(names,String(a.season),a.drafted_by);
          }
          if(a.team_status==='pick_moved')path+=' · moved again before the draft';
          notes.push(path);
        }
        if(a.team_credit_ended_at)notes.push((a.name||pickName(a))+' · team credit ended '+dateFormat.format(a.team_credit_ended_at));
        if(a.status==='incomplete'||a.team_status==='incomplete')notes.push((a.name||pickName(a))+' · partial points');
      }
      if(assets.length)group.append(list);
      else group.append(text('p','No listed assets'));
      sides.append(group);
    }
    article.append(sides);
    const extra=text('footer',null,'log-score-more');
    const format=seasons.get(trade.league_season);
    extra.append(text('p','Trade details','log-trade-details-heading'),text('p',
      formatLabel(format)+(sameFormat(format,newestSeason)?'':' · Different format from latest')));
    if (grade?.team_status==='graded' && grade.team_leaders.length===1)
      extra.append(text('p',fullName(grade.team_leaders[0])+' leads in team points by '+fmtPoints(grade.team_margin)+'.'));
    if (grade?.status==='graded')
      extra.append(text('p',grade.leaders.length===1
        ? fullName(grade.leaders[0])+' leads in total points by '+fmtPoints(grade.margin)+'.'
        : 'Total points are tied.'));
    else if(grade?.status==='open_picks') extra.append(text('p','This trade still has undrafted picks.'));
    if(notes.length){
      const list=text('ul');
      list.append(...notes.map(n=>text('li',n)));
      extra.append(list);
    }
    article.append(extra);
    return article;
  }

  function dashboardContent(archive, snapshot, year, roster) {
    const d=dashboardStats(archive,snapshot,year,roster);
    const newest=[...archive.seasons.keys()].sort().at(-1);
    const label=id=>teamName(archive.teamNames,year==='all'?newest:year,id);
    const content=text('div',null,'log-dashboard-content');
    const stats=text('dl',null,'log-dashboard-metrics');
    const metric=(heading,value,note)=>{
      const tile=text('div',null,'log-dashboard-metric');
      tile.append(text('dt',heading),text('dd',String(value)),text('dd',note,'log-dashboard-caption'));
      stats.append(tile);
    };
    metric('Trades',d.deals,'Completed deals');
    const caveats=[d.open?`${d.open} with open picks`:'',d.pending?`${d.pending} partial or pending`:''].filter(Boolean);
    metric('Graded',snapshot?d.graded:'—',snapshot?(caveats.join(' · ')||'No grades pending'):'Points not loaded');
    metric('Package deals',d.packages,'2+ players or picks on either side');
    metric('Winner flips',snapshot?d.flips.length:'—',snapshot?`Of ${d.decisive} trades with an outright winner by both measures`:'Points not loaded');
    content.append(stats);
    const grid=text('div',null,'log-dashboard-grid');
    const panel=(title,heading)=>{
      const el=text('section',null,'log-dashboard-panel');
      el.append(text('h4',title),text('p',heading,'log-dashboard-caption'));
      grid.append(el);return el;
    };
    function bars(el,rows){
      const ul=text('ul',null,'log-dashboard-bars');
      const max=Math.max(1,...rows.map(r=>r.count));
      for(const r of rows){
        const li=text('li'), names=text('div',null,'log-dashboard-bar-label');
        names.append(text('span',r.label),text('strong',String(r.count)));
        const meter=text('div',null,'log-dashboard-track');meter.setAttribute('aria-hidden','true');
        const fill=text('span');fill.style.width=(100*r.count/max)+'%';meter.append(fill);
        li.append(names,meter);ul.append(li);
      }
      el.append(ul);
    }
    const activity=panel('Activity by season','Counts include offseason and draft-day deals.');
    bars(activity,d.volume.map(v=>({label:v.year+(snapshot?` · ${v.graded} graded`:''),count:v.count})));
    const mixPanel=panel('What was traded','Each deal counts once; any FAAB gets its own bucket.');
    const types=[['Players only','players'],['Picks only','picks'],['Players + picks','mixed'],['Includes FAAB','faab']];
    bars(mixPanel,types.map(([label,key])=>({label,count:d.mix[key]})));
    const matchups=panel(roster===null?'Most active pairings':'Most frequent partners',
      roster===null?'Top five two-team pairings by completed trades.':'Top five other franchises by completed trades together.');
    if(d.partners.length)bars(matchups,d.partners.slice(0,5).map(r=>({label:r.ids.map(label).join(' + '),count:r.count})));
    else matchups.append(text('p','No matching pairings.'));
    const picks=panel('Draft pick trail','Counts each time a pick was traded, including repeat moves.');
    if(snapshot){
      const rows=[['Matched to a draftee',d.resolved],['Still undrafted',d.undrafted],
        ['Not verified',d.pickEntries-d.resolved-d.undrafted]];
      bars(picks,rows.map(([label,count])=>({label,count})));
      picks.append(text('p',`${d.moved} resolved pick appearances were moved again before the draft.`,'log-dashboard-caption'));
    }else picks.append(text('p',`${d.pickEntries} pick appearances. Draft outcomes require the grade feed.`));
    const shifts=panel('When the winner changes','Team pts count LOG starts for the receiving team until the asset leaves. Total pts count all post-trade production. Ties and unresolved grades are excluded.');
    shifts.classList.add('log-dashboard-wide');
    if(d.flips.length){
      const list=text('ul',null,'log-dashboard-flips');
      for(const {trade:t,grade:g} of d.flips.slice(0,5)){
        const hist=id=>teamName(archive.teamNames,t.league_season,id);
        const li=text('li');
        const link=text('a',t.sides.map(s=>hist(s.roster_id)).join(' vs '));
        link.href=tradePermalink(t.transaction_id);
        li.append(link,text('small',(t.when?dateFormat.format(t.when)+' · ':'')+
          `Team pts: ${hist(g.team_leaders[0])} +${fmtPoints(g.team_margin)} · Total pts: ${hist(g.leaders[0])} +${fmtPoints(g.margin)}`));
        list.append(li);
      }
      shifts.append(list);
      if(d.flips.length>5)shifts.append(text('p','Showing the five largest Team pts gaps.','log-dashboard-caption'));
    }else shifts.append(text('p',snapshot?'No outright winner changes in this view.':'Winner comparisons require the grade feed.'));
    content.append(grid);
    return content;
  }
  function mount(pane) {
    if (!pane || pane.querySelector('#logTradeComps')) return;
    const details = text('details', null, 'log-trade-comps');
    details.id = 'logTradeComps';
    const body = text('div', null, 'log-trade-comps-body');
    details.append(text('summary', 'LOG Trade Comps'), body);
    const help=text('details',null,'log-score-help');
    help.append(text('summary','How points are counted'),text('p',
      'Team pts: official LOG starts for the receiving team until it moved the player or pick again. '+
      'Total pts: all post-trade production, regardless of who rostered the player. '+
      'Picks follow the actual draftee. Dates are UTC. Team labels are from that season’s Sleeper archive.'));
    const filters = text('div', null, 'log-trade-comp-filters');
    const search = text('input');
    search.type = 'search';
    search.placeholder = 'Player, team or 2024 2.12';
    search.autocomplete = 'off';
    const team=text('select'); team.setAttribute('aria-label','Team'); option(team,'','All teams');
    const year = text('select'); option(year, 'all', 'All seasons');
    const shape = text('select');
    [['all','All trades'],['picks','With draft picks'],['players','Players only'],['faab','With FAAB']]
      .forEach(([value,label]) => option(shape, value, label));
    const outcomeFilter=text('select');
    [['all','All statuses'],['graded','Graded'],['open_picks','Open picks'],['unsettled','Partial or pending']]
      .forEach(([value,label])=>option(outcomeFilter,value,label));
    const order = text('select');
    [['old','Oldest first'],['new','Newest first'],['team','Team point gap'],['margin','Total point gap']]
      .forEach(([value,label])=>option(order,value,label));
    option(order,'best-team','Best for this team');
    option(order,'worst-team','Worst for this team');
    const filterOptions=text('details',null,'log-score-options');
    const filterFields=text('div',null,'log-score-filter-fields');
    filterFields.append(labeled('Season',year),labeled('Trade type',shape),labeled('Grade status',outcomeFilter));
    filterOptions.append(text('summary','More filters'),filterFields);
    const searchField=labeled('Search',search);
    searchField.classList.add('log-trade-search-field');
    filters.append(searchField,labeled('Team',team),labeled('Sort',order),filterOptions);
    filters.hidden = true;
    const status = text('p', ''); status.setAttribute('role', 'status'); status.tabIndex = -1;
    const freshness = text('p', '');
    const gradeStatus = text('p','','log-trade-grade-status'); gradeStatus.setAttribute('role','status');
    const retryGrades = text('button','Retry grades'); retryGrades.type='button'; retryGrades.hidden=true;
    const list = text('div', null, 'log-trade-comp-results');
    const retry = text('button', 'Retry'); retry.type = 'button'; retry.hidden = true;
    const more = text('button', 'Show more'); more.type = 'button'; more.hidden = true;
    const listInfo=text('div',null,'log-score-list-info');
    listInfo.append(status,gradeStatus);
    help.append(freshness);
    const board=text('section',null,'log-trade-leaderboard');
    const boardTitle=text('h3','Team leaderboard'); boardTitle.id='logTradeLeaderboardTitle';
    board.setAttribute('aria-labelledby',boardTitle.id);
    const boardTop=text('div',null,'log-leaderboard-top');
    const jump=text('button','Jump to trades'); jump.type='button';
    boardTop.append(boardTitle,jump);
    const boardStatus=text('p','Leaderboard loads with trade history.','log-leaderboard-status');
    const table=text('table',null,'log-leaderboard-table'); table.hidden=true;
    table.setAttribute('aria-label','Teams ranked by net team points');
    const thead=text('thead'), heading=text('tr');
    for(const label of ['Team','W–L–T','Net pts','Open']){
      const th=text('th',label); th.scope='col';
      if(label==='Net pts')th.setAttribute('aria-label','Net team points');
      heading.append(th);
    }
    thead.append(heading);
    const tbody=text('tbody');
    table.append(thead,tbody);
    board.append(boardTop,boardStatus,table);
    const historyTitle=text('h3','Trade history','log-trade-history-title');
    historyTitle.id='logTradeHistoryTitle'; historyTitle.tabIndex=-1;
    const teamFilter=text('div',null,'log-active-team'); teamFilter.hidden=true;
    const teamFilterSummary=text('p');
    const clearTeam=text('button','Clear team'); clearTeam.type='button';
    teamFilter.append(teamFilterSummary,clearTeam);
    const directTrade=text('div',null,'log-linked-trade'); directTrade.hidden=true;
    const directLabel=text('p','Showing one linked trade');
    const clearDirect=text('button','Show all trades'); clearDirect.type='button';
    directTrade.append(directLabel,clearDirect);
    const navigation=text('div',null,'log-comps-views');
    navigation.setAttribute('role','group'); navigation.setAttribute('aria-label','Trade Comps views');
    const showReceipts=text('button','Trade History');
    const showDashboard=text('button','Trade Dashboard');
    const history=text('div'); history.id='logCompHistory';
    const dashboard=text('section',null,'log-trade-dashboard'); dashboard.id='logCompDashboard';
    const dashHeading=text('h3','Trade Dashboard'); dashHeading.id='logCompDashboardTitle';
    dashboard.setAttribute('aria-labelledby',dashHeading.id);
    for(const [button,section] of [[showReceipts,history],[showDashboard,dashboard]]){
      button.type='button'; button.setAttribute('aria-controls',section.id); navigation.append(button);
    }
    const dashSeason=text('select'); option(dashSeason,'all','All seasons');
    const dashTeam=text('select'); option(dashTeam,'','All franchises');
    const dashControls=text('div',null,'log-dashboard-controls');
    dashSeason.setAttribute('aria-label','Dashboard season');
    dashTeam.setAttribute('aria-label','Dashboard franchise');
    dashControls.append(labeled('Season',dashSeason),labeled('Franchise',dashTeam));
    dashControls.hidden=true;
    const dashStatus=text('p','Loading completed trades…','log-dashboard-caption'); dashStatus.setAttribute('role','status');
    const dashRetry=text('button','Retry dashboard data'); dashRetry.type='button'; dashRetry.hidden=true;
    const dashResults=text('div');
    dashboard.append(dashHeading,dashControls,dashStatus,dashRetry,dashResults);
    history.append(board,historyTitle,directTrade,teamFilter,filters,listInfo,help,retryGrades,retry,list,more);
    body.append(navigation,history,dashboard);
    pane.append(details);
    let archive = null;
    let loading = false, gradeLoading=false, gradeData=null;
    let shown=PAGE_SIZE, selectedTeam=null, lastBoard=null;
    const linkParam=new URL(window.location.href).searchParams.get('trade');
    let linkedId=typeof linkParam==='string'&&/^\d{15,22}$/.test(linkParam)?linkParam:null;
    let dashboardOpen=false;
    function setCompsView(open,changeUrl){
      dashboardOpen=open;
      history.hidden=open; dashboard.hidden=!open;
      showDashboard.setAttribute('aria-pressed',String(open));
      showReceipts.setAttribute('aria-pressed',String(!open));
      if(changeUrl){
        const url=new URL(window.location.href);
        if(open)url.searchParams.set('comps','dashboard'); else url.searchParams.delete('comps');
        url.searchParams.delete('trade');
        clearLinked();
        window.history.replaceState(window.history.state,'',url);
        if(!open)render();
      }
      if(open)renderDashboard();
    }
    function renderDashboard(){
      if(!dashboardOpen)return;
      dashRetry.hidden=archive?retryGrades.hidden:retry.hidden;
      if(!archive){
        dashControls.hidden=true;
        dashStatus.textContent=retry.hidden?'Loading completed trades…':'Trade history is unavailable.';
        return;
      }
      dashControls.hidden=false;
      const newest=Object.keys(gradeData?.through||{}).filter(y=>gradeData.through[y]>0).sort().at(-1);
      dashStatus.textContent=newest?`Points through ${newest} W${gradeData.through[newest]}. Results are to date, not trade-day values.`:
        retryGrades.hidden?'Trade counts available. Loading point grades…':'Trade counts available. Point grades could not load.';
      dashResults.replaceChildren(dashboardContent(archive,gradeData,dashSeason.value,dashTeam.value?Number(dashTeam.value):null));
    }
    const clearLinked=()=>{
      if(!linkedId)return;
      linkedId=null;
      const url=new URL(window.location.href);
      url.searchParams.delete('trade');
      window.history.replaceState(window.history.state,'',url);
    };
    clearDirect.addEventListener('click',()=>{
      clearLinked();
      shown=PAGE_SIZE;
      render();
      search.focus({preventScroll:true});
    });
    const showHistory=()=>{
      const sticky=document.querySelector('.log-app-shell.td-reorg-shell');
      historyTitle.style.scrollMarginTop=((sticky?.getBoundingClientRect().height||0)+12)+'px';
      historyTitle.focus({preventScroll:true});
      historyTitle.scrollIntoView({block:'start',behavior:'instant'});
    };
    setCompsView(!linkedId&&new URL(window.location.href).searchParams.get('comps')==='dashboard',false);
    showReceipts.addEventListener('click',()=>{if(dashboardOpen)setCompsView(false,true);});
    showDashboard.addEventListener('click',()=>{if(!dashboardOpen)setCompsView(true,true);});
    dashSeason.addEventListener('change',renderDashboard);
    dashTeam.addEventListener('change',renderDashboard);
    dashRetry.addEventListener('click',()=>archive?loadGrades():load());
    jump.addEventListener('click',showHistory);
    clearTeam.addEventListener('click',()=>{
      selectedTeam=null;
      shown=PAGE_SIZE;
      render();
      team.focus();
    });
    team.addEventListener('change',()=>{
      clearLinked();
      const id=Number(team.value);
      selectedTeam=lastBoard?.standings.some(r=>r.id===id)?id:null;
      shown=PAGE_SIZE;
      render();
    });
    const signed=c=>c===0?'0.00':(c>0?'+':'')+fmtPoints(c/100);
    function renderLeaderboard(){
      if(!archive)return;
      lastBoard=leaderboardRows(archive,gradeData,year.value);
      const options=lastBoard.standings.slice().sort((a,b)=>a.name.localeCompare(b.name)||a.id-b.id);
      const signature=JSON.stringify(options.map(r=>[r.id,r.name]));
      if(team.dataset.options!==signature){
        team.dataset.options=signature;
        team.replaceChildren(new Option('All teams',''),...options.map(r=>new Option(r.name,String(r.id))));
      }
      tbody.replaceChildren();
      const seasonText=year.value==='all'?'All seasons':year.value;
      boardStatus.textContent=gradeData
        ? `${seasonText} · ${lastBoard.graded} graded · ${lastBoard.pending} open or pending. Ranked by net team points from graded deals. Tap a team to see its trades.`
        : 'Waiting for points. No team ranks are shown until grades load.';
      for(const r of lastBoard.standings){
        const tr=text('tr'); tr.dataset.teamId=String(r.id);
        const th=text('th'); th.scope='row';
        const button=text('button',null,'log-leader-team');
        button.type='button';
        button.setAttribute('aria-label','Show '+r.name+' trades');
        button.append(text('span',r.rank==null?'—':String(r.rank),'log-leader-rank'),text('span',r.name));
        button.addEventListener('click',()=>{
          clearLinked();
          selectedTeam=r.id;
          search.value='';
          shape.value='all';
          outcomeFilter.value='all';
          shown=PAGE_SIZE;
          render();
          showHistory();
        });
        th.append(button);
        const record=gradeData?[r.wins,r.losses,r.ties].join('–'):'—';
        const net=text('td',gradeData&&r.graded?signed(Math.round(r.net)):'—','log-leader-net');
        if(gradeData&&r.graded)net.dataset.sign=r.net>0?'positive':r.net<0?'negative':'neutral';
        tr.append(th,text('td',record),net,text('td',gradeData?String(r.pending):'—'));
        tbody.append(tr);
      }
      table.hidden=!lastBoard.standings.length;
    }
    function renderTeamFilter(){
      team.value=selectedTeam===null?'':String(selectedTeam);
      for(const item of order.options){
        if(item.value!=='best-team'&&item.value!=='worst-team')continue;
        item.hidden=item.disabled=selectedTeam===null;
      }
      if(selectedTeam===null&&(order.value==='best-team'||order.value==='worst-team'))order.value='old';
      teamFilter.hidden=selectedTeam===null;
      if(selectedTeam===null)return;
      const r=lastBoard?.standings.find(r=>r.id===selectedTeam);
      teamFilterSummary.replaceChildren();
      teamFilterSummary.append(text('strong',r?.name||rosterLabel(selectedTeam)));
      if(gradeData&&r?.graded){
        teamFilterSummary.append(text('small',
          `Graded deals: ${fmtPoints(r.pointsFor/100)} team pts for · ${fmtPoints(r.pointsAgainst/100)} against · ${signed(Math.round(r.totalNet))} total pts net`));
      }
    }

    function render() {
      if (!archive) return;
      const {terms,slots}=searchParts(search.value);
      if(!lastBoard)renderLeaderboard();
      const accepted=lastBoard.accepted;
      renderTeamFilter();
      directTrade.hidden=!linkedId;
      const matching = archive.trades.filter(t => {
        if(linkedId)return t.transaction_id===linkedId;
        const g=accepted.get(t.transaction_id);
        const outcome=g?.team_status;
        if(outcomeFilter.value==='unsettled' && (outcome==='graded'||outcome==='open_picks'))return false;
        if(outcomeFilter.value!=='all'&&outcomeFilter.value!=='unsettled'&&outcomeFilter.value!==outcome)return false;
        if(slots.length){
          const codes=new Set(g?.sides.flatMap(s=>s.assets.map(exactPickSlot)).filter(Boolean));
          if(!slots.every(code=>codes.has(code)))return false;
        }
        const teamLabels=t.sides.map(s=>teamName(archive.teamNames,t.league_season,s.roster_id)).join(' ');
        const withDraftedPlayers = t.searchable+' '+normalized(teamLabels)+' '+
          normalized(g?.sides.flatMap(s=>s.assets.map(a=>a.name||'')).join(' '));
        return (year.value === 'all' || t.league_season === year.value) &&
        (selectedTeam===null || t.sides.some(s=>s.roster_id===selectedTeam)) &&
        (shape.value === 'all' || (shape.value === 'picks' && t.hasPicks) ||
          (shape.value === 'players' && t.hasPlayers && !t.hasPicks && !t.hasFAAB) ||
          (shape.value === 'faab' && t.hasFAAB)) &&
        terms.every(term => withDraftedPlayers.includes(term));
      });
      if (order.value==='old') matching.sort((a,b)=>(a.when||Infinity)-(b.when||Infinity)||a.transaction_id.localeCompare(b.transaction_id));
      if (order.value==='margin'||order.value==='team'){
        const team=order.value==='team';
        const rank=t=>{const g=accepted.get(t.transaction_id);
          return (team?g?.team_status:g?.status)==='graded'?(team?g.team_margin:g.margin):-1;};
        matching.sort((a,b)=>rank(b)-rank(a)||b.when-a.when);
      }
      if(order.value==='best-team'||order.value==='worst-team'){
        matching.sort((a,b)=>compareTeamTrades(a,b,accepted,selectedTeam,order.value==='worst-team'));
      }
      const newestSeason = archive.seasons.get([...archive.seasons.keys()].sort().at(-1));
      const visible = matching.slice(0,shown);
      list.replaceChildren(...visible.map(t => card(t, archive.seasons, newestSeason, accepted.get(t.transaction_id), archive.teamNames)));
      directLabel.textContent=matching.length?'Showing one linked trade':'This linked trade is not in the archive.';
      status.textContent = matching.length === 0 ? (linkedId?'Trade not found.':'No completed trades match these filters.') :
        `Showing ${visible.length} of ${matching.length} matching trades`;
      more.hidden = visible.length >= matching.length;
    }

    async function load() {
      if (loading || archive) return;
      loading = true;
      retry.hidden = true;
      status.textContent = 'Loading completed trades…';
      renderDashboard();
      try {
        archive = await readCurrent('trade_history.json',parseArchive);
        const years=[...archive.seasons.keys()].sort().reverse();
        for(const y of years){option(year,y,y);option(dashSeason,y,y);}
        const depots=leaderboardRows(archive,null).standings.sort((a,b)=>a.name.localeCompare(b.name));
        for(const r of depots)option(dashTeam,String(r.id),r.name);
        freshness.textContent = archive.synced ? `Archive refreshed ${dateFormat.format(archive.synced)}.` : '';
        filters.hidden = false;
        render();
        if(linkedId)showHistory();
        renderDashboard();
        loadGrades();
      } catch (_error) {
        archive = null;
        status.textContent = 'Trade history is unavailable. Your trade and values are unchanged.';
        retry.hidden = false;
        renderDashboard();
      } finally {
        loading = false;
      }
    }
    async function loadGrades(){
      if(gradeLoading || gradeData) return;
      gradeLoading=true; retryGrades.hidden=true; gradeStatus.textContent='Loading point grades…';
      renderDashboard();
      try {
        gradeData=await readCurrent('trade_grades.json',parseGrades);
        const matched=archive.trades.map(t=>matchGrade(t,gradeData)).filter(Boolean);
        const open=matched.filter(g=>g.team_status==='open_picks').length;
        const incomplete=matched.filter(g=>g.team_status==='incomplete').length;
        const latest=Object.keys(gradeData.through).filter(y=>gradeData.through[y]>0).sort().at(-1);
        gradeStatus.textContent=(gradeData.through[latest]?`Pts through ${latest} W${gradeData.through[latest]}`:'')+
          (matched.length<archive.trades.length?` · ${matched.length} of ${archive.trades.length} matched`:'')+
          (incomplete?` · ${incomplete} partial`:'');
        gradeStatus.dataset.scored=String(matched.length);
        freshness.textContent += ` ${open} trades have open picks.`;
        renderLeaderboard();
        render();
      }catch(_e){
        gradeData=null; retryGrades.hidden=false; gradeStatus.textContent='Points are unavailable. Trade receipts are still visible.';
      }finally{gradeLoading=false;renderDashboard();}
    }
    retryGrades.addEventListener('click',loadGrades);
    [search,year,shape,outcomeFilter,order].forEach(el => el.addEventListener(el === search ? 'input' : 'change', () => {
      clearLinked();
      shown = PAGE_SIZE;
      if(el===year)renderLeaderboard();
      render();
    }));
    details.addEventListener('toggle', () => { if (details.open) load(); });
    retry.addEventListener('click', load);
    more.addEventListener('click', () => {
      shown += PAGE_SIZE;
      render();
      if (more.hidden) status.focus();
    });
  }
  if(typeof module!=='undefined'&&module.exports)module.exports={parseArchive,matchGrade,leaderboardRows,sideGrade,exactPickSlot,searchParts,teamDelta,compareTeamTrades,dashboardStats};
  if(typeof window!=='undefined')window.LOGTradeComps={mount};
})();
