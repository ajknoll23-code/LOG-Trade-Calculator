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
    return { seasons, trades, synced: timeMs(Math.round(raw.synced_at * 1000)) };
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
    return {...row,sides:normalizedSides};
  }
  function gradeCaption(grade, team) {
    if (!grade) return 'Not graded in this snapshot yet';
    const status=team?grade.team_status:grade.status;
    const prefix=team?'Receiving teams':'All production';
    if (status==='open_picks') return prefix+': open · future picks still unspent';
    if (status==='incomplete') return prefix+': incomplete · some results unverified';
    const leaders=team?grade.team_leaders:grade.leaders;
    const margin=team?grade.team_margin:grade.margin;
    if (leaders.length!==1) return prefix+': tied on points to date';
    return prefix+': '+rosterLabel(leaders[0])+' leads by '+fmtPoints(margin)+' LOG pts';
  }
  function assetLabel(a,side) {
    if (a.type==='faab') return '$'+a.amount+' FAAB · not scored';
    const team=a.team_points===null ? 'pending' : fmtPoints(a.team_points);
    const total=a.points===null ? 'pending' : fmtPoints(a.points);
    const suffix=' · '+team+' team / '+total+' total';
    const note=a.team_status==='pick_moved'?' · pick moved before it was used':
      (a.team_credit_ended_at?' · team credit stopped '+dateFormat.format(a.team_credit_ended_at):'');
    if (a.type==='player') return a.name+suffix+note+(a.status==='scored'&&a.team_status!=='incomplete'?'':' · partial or unverified');
    const base=a.draft_type==='startup' ? `${a.season} startup R${a.round} · via roster #${a.original_roster_id}` : labelPick(a);
    if (a.status==='pending_pick') return base+' · not drafted yet'+note;
    if (!a.name) return base+' · selection unverified';
    return base+' (#'+a.overall+') → '+a.name+suffix+
      (a.drafted_by!==side?' · later used by '+rosterLabel(a.drafted_by):'')+note+
      (a.status==='scored'&&a.team_status!=='incomplete'?'':' · partial or unverified');
  }
  function card(trade, seasons, newestSeason, grade) {
    const article = text('article', null, 'log-trade-comp-card');
    const when = trade.when ? dateFormat.format(trade.when) + (trade.validCompletion ? '' : ' (submitted)') : 'Date unavailable';
    article.append(text('h3', `${trade.league_season} · ${trade.shape} · ${when}`));
    const format = seasons.get(trade.league_season);
    const formatDiffers = !sameFormat(format, newestSeason);
    article.append(text('p', formatLabel(format) + (formatDiffers ? ' · Different format from latest' : '')));
    article.append(text('p', gradeCaption(grade,true), 'log-trade-grade-verdict'));
    if(grade) article.append(text('p', gradeCaption(grade,false), 'log-trade-grade-total'));
    const sides = text('div', null, 'log-trade-comp-sides');
    for (const [i, side] of trade.sides.entries()) {
      const group = text('div', null, 'log-trade-comp-side');
      const g=grade?.sides[i];
      group.append(text('h4', rosterLabel(side.roster_id)+' received'));
      if (g) {
        const box=text('dl',null,'log-trade-grade-compare');
        box.append(text('dt','Team points'),text('dd',fmtPoints(g.team_points)),
          text('dt','Total since trade'),text('dd',fmtPoints(g.points)));
        group.append(box);
      }
      const entries = g ? g.assets.map(a=>assetLabel(a.type==='player'
        ? {...a,name:side.received_players.find(p=>p.player_id===a.player_id)?.name ?? a.name} : a,side.roster_id)) : [
        ...side.received_players.map(p => p.name),
        ...side.received_picks.map(labelPick),
        ...side.received_faab.map(n => `$${n} FAAB`),
      ];
      if (entries.length) {
        const list = text('ul');
        list.append(...entries.map(value => text('li', value)));
        group.append(list);
      } else group.append(text('p', 'No listed assets'));
      sides.append(group);
    }
    article.append(sides);
    return article;
  }

  function mount(pane) {
    if (!pane || pane.querySelector('#logTradeComps')) return;
    const details = text('details', null, 'log-trade-comps');
    details.id = 'logTradeComps';
    const body = text('div', null, 'log-trade-comps-body');
    details.append(text('summary', 'LOG Trade Comps'), body);
    const caption = text('p', 'Team points count only official LOG starts for the receiving team until the player or pick left again. Bench points, bye weeks without a matchup, and later reacquisitions don’t count. Total points show all NFL regular-season production after the deal, using each season’s LOG scoring. Picks follow the actual draftee. Undrafted picks are pending. Dates are UTC.');
    const filters = text('div', null, 'log-trade-comp-filters');
    const search = text('input');
    search.type = 'search';
    search.placeholder = 'Player name or pick year';
    search.autocomplete = 'off';
    const year = text('select'); option(year, 'all', 'All seasons');
    const shape = text('select');
    [['all','All trades'],['picks','With draft picks'],['players','Players only'],['faab','With FAAB']]
      .forEach(([value,label]) => option(shape, value, label));
    const order = text('select');
    [['new','Newest first'],['old','Oldest first'],['team','Largest team-point gap'],['margin','Largest total-point gap']]
      .forEach(([value,label])=>option(order,value,label));
    filters.append(labeled('Search', search), labeled('Season', year), labeled('Trade type', shape), labeled('Sort',order));
    filters.hidden = true;
    const status = text('p', ''); status.setAttribute('role', 'status'); status.tabIndex = -1;
    const freshness = text('p', '');
    const gradeStatus = text('p','','log-trade-grade-status'); gradeStatus.setAttribute('role','status');
    const retryGrades = text('button','Retry grades'); retryGrades.type='button'; retryGrades.hidden=true;
    const list = text('div', null, 'log-trade-comp-results');
    const retry = text('button', 'Retry'); retry.type = 'button'; retry.hidden = true;
    const more = text('button', 'Show more'); more.type = 'button'; more.hidden = true;
    body.append(caption, filters, status, freshness, gradeStatus, retryGrades, retry, list, more);
    pane.append(details);
    let archive = null;
    let loading = false, gradeLoading=false, gradeData=null;
    let shown = PAGE_SIZE;

    function render() {
      if (!archive) return;
      const terms = normalized(search.value).split(/\s+/).filter(Boolean);
      const accepted = new Map();
      const matching = archive.trades.filter(t => {
        const g=matchGrade(t,gradeData);
        if(g)accepted.set(t.transaction_id,g);
        const withDraftedPlayers = t.searchable+' '+normalized(g?.sides.flatMap(s=>s.assets.map(a=>a.name||'')).join(' '));
        return (year.value === 'all' || t.league_season === year.value) &&
        (shape.value === 'all' || (shape.value === 'picks' && t.hasPicks) ||
          (shape.value === 'players' && t.hasPlayers && !t.hasPicks && !t.hasFAAB) ||
          (shape.value === 'faab' && t.hasFAAB)) &&
        terms.every(term => withDraftedPlayers.includes(term));
      });
      if (order.value==='old') matching.sort((a,b)=>a.when-b.when || a.transaction_id.localeCompare(b.transaction_id));
      if (order.value==='margin'||order.value==='team'){
        const team=order.value==='team';
        const rank=t=>{const g=accepted.get(t.transaction_id);
          return (team?g?.team_status:g?.status)==='graded'?(team?g.team_margin:g.margin):-1;};
        matching.sort((a,b)=>rank(b)-rank(a)||b.when-a.when);
      }
      const newestSeason = archive.seasons.get([...archive.seasons.keys()].sort().at(-1));
      const visible = matching.slice(0,shown);
      list.replaceChildren(...visible.map(t => card(t, archive.seasons, newestSeason, accepted.get(t.transaction_id))));
      status.textContent = matching.length === 0 ? 'No completed trades match these filters.' :
        `Showing ${visible.length} of ${matching.length} matching trades · ${archive.trades.length} in archive`;
      more.hidden = visible.length >= matching.length;
    }

    async function load() {
      if (loading || archive) return;
      loading = true;
      retry.hidden = true;
      status.textContent = 'Loading completed trades…';
      try {
        archive = await readCurrent('trade_history.json',parseArchive);
        [...archive.seasons.keys()].sort().reverse().forEach(s => option(year,s,s));
        freshness.textContent = archive.synced ? `Archive refreshed ${dateFormat.format(archive.synced)}.` : '';
        filters.hidden = false;
        render();
        loadGrades();
      } catch (_error) {
        archive = null;
        status.textContent = 'Trade history is unavailable. Your trade and values are unchanged.';
        retry.hidden = false;
      } finally {
        loading = false;
      }
    }
    async function loadGrades(){
      if(gradeLoading || gradeData) return;
      gradeLoading=true; retryGrades.hidden=true; gradeStatus.textContent='Loading point grades…';
      try {
        gradeData=await readCurrent('trade_grades.json',parseGrades);
        const matched=archive.trades.map(t=>matchGrade(t,gradeData)).filter(Boolean);
        const open=matched.filter(g=>g.status==='open_picks').length;
        const incomplete=matched.filter(g=>g.status==='incomplete').length;
        const latest=Object.keys(gradeData.through).filter(y=>gradeData.through[y]>0).sort().at(-1);
        gradeStatus.textContent=`${matched.length} of ${archive.trades.length} trades scored to date · ${open} with open picks`+
          (incomplete?` · ${incomplete} with incomplete evidence`:'')+
          (gradeData.through[latest]?` · through ${latest} Week ${gradeData.through[latest]}`:'');
        render();
      }catch(_e){
        gradeData=null; retryGrades.hidden=false; gradeStatus.textContent='Points are unavailable. Trade receipts are still visible.';
      }finally{gradeLoading=false;}
    }
    retryGrades.addEventListener('click',loadGrades);
    [search,year,shape,order].forEach(el => el.addEventListener(el === search ? 'input' : 'change', () => {
      shown = PAGE_SIZE;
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
  window.LOGTradeComps = { mount };
})();
