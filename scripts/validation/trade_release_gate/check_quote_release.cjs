'use strict';

// Read-only. Run the deployed JS against dated, committed roster receipts,
// without fetching live data or executing any browser entry-point effects.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');

const POSITIONS = new Set(['QB','RB','WR','TE','DL','LB','DB','K']);
const IDP = new Set(['DL','LB','DB']);
const idValid = v => typeof v === 'string' && /^[1-9]\d{0,11}$/.test(v);
const DAY = 86400000;
const isoDay = v => {
  assert.match(v, /^\d{4}-\d{2}-\d{2}$/);
  const date = new Date(v + 'T00:00:00Z');
  assert.equal(date.toISOString().slice(0,10), v);
  return date;
};
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
const trip = (old, now) => Math.abs(now - old) >= Math.max(250, .15 * old);

function quoteAuditClock(day, at) {
  const midnight = isoDay(day);
  if (at == null) return midnight; // reproduce legacy date-pinned release receipts
  assert.match(at, /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$/, 'Strict UTC audit timestamp required');
  const ms = new Date(at);
  const canonical = at.length === 20 ? at.replace('Z', '.000Z') : at;
  assert.ok(Number.isFinite(ms.getTime()) && ms.toISOString() === canonical && at.slice(0,10) === day,
    'Audit timestamp must be real and belong to the UTC audit day');
  return ms;
}

function replay(root, day, at=null) {
  const date = quoteAuditClock(day, at);
  class FrozenDate extends Date {
    constructor(...args) { super(...(args.length ? args : [date.getTime()])); }
    static now() { return date.getTime(); }
  }
  const html = fs.readFileSync(path.join(root,'index.html'),'utf8');
  const runtime = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)]
    .map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
  assert.ok(runtime, 'Missing production calculator');
  const end = runtime.indexOf("\ndocument.getElementById('resetBtn')");
  assert.ok(end > 0, 'Missing entry point boundary');
  const league = read(path.join(root,'data/league_rosters.json'));
  const mine = read(path.join(root,'data/my_roster.json'));
  assert.equal(league.rosters.length, 12, 'Incomplete league receipt');
  if (at != null) {
    for (const [name, receipt] of [['league', league], ['personal', mine]]) {
      assert.ok(Number.isFinite(receipt.synced_at) && receipt.synced_at > 0 &&
        receipt.synced_at * 1000 <= date.getTime(), 'Invalid or future '+name+' roster receipt at audit timestamp');
    }
  }
  const boards = {};
  for (const [name, order] of [['static',''],['league','L'],['personal-first','ML'],['league-first','LM']]) {
    const store = new Map();
    const document = {getElementById:id=>{
      if(!store.has(id)) store.set(id,{dataset:{},style:{},setAttribute(){},focus(){}});
      return store.get(id);
    }};
    const receipt = JSON.parse(vm.runInNewContext(runtime.slice(0,end) + `
      render = () => {};
      for(const mode of order) if(mode === 'L') mergeLeagueRosters(league); else mergeLiveRoster(mine);
      const universal = typeof CAL26_FV_OWNER_ANCHORS === 'undefined' ? {} : CAL26_FV_OWNER_ANCHORS;
      const quarterback = typeof QA21_OWNER_APPROVED_QB_ROSTER_FV === 'undefined' ? {} : QA21_OWNER_APPROVED_QB_ROSTER_FV;
      const ownerPolicy = {canonical: universal, quarterback};
      const rows = Object.entries(PLAYER_DB).map(([key,p]) => {
        const anchor = p.pos === 'QB' && Object.hasOwn(quarterback,key) ? quarterback[key] : universal[key] ?? null;
        const raw = Object.hasOwn(PROD_MULT,key) ? PROD_MULT[key] : null;
        const priced = typeof quotePriceInputs === 'function' ? quotePriceInputs(key,p.pos,p.age,p.role) : null;
        const prod = priced ? priced.production : productionMultiplier(key, p.role);
        const id = p.fv_age_sleeper_id || tradeQuoteStaticProofId(key,p.pos) || null;
        return {key,id,pos:p.pos,fv:playerValueByKey(key),age:p.age,role:p.role,raw,
          positionWeight:POSITION_WEIGHT[p.pos],birthDate:p.birth_date ?? null,
          ageMultiplier:effectiveAgeMultiplier(p.pos,p.age,priced ? priced.curveRole : p.role,key,prod,raw),
          productionMultiplier:prod,anchor,runtimeOnly:p.runtimeSyncedOnly === true};
      });
      JSON.stringify({rows,ownerPolicy});
    `,{Date:FrozenDate,URLSearchParams,window:{location:{search:''}},document,league,mine,order,
      localStorage:{getItem:()=>null},console:{warn(){},log(){}}},{timeout:10000}));
    boards[name]=receipt.rows;
    if (name==='static') {
      // Keep the public replay board enumeration unchanged for all existing consumers.
      Object.defineProperty(boards,'ownerPolicy',{value:receipt.ownerPolicy,enumerable:false});
    } else assert.deepEqual(receipt.ownerPolicy,boards.ownerPolicy,'Roster load changed owner pin declarations');
    assert.ok(boards[name].length >= 300, 'Incomplete quote board: '+name);
  }
  return boards;
}

function rank(rows) {
  const ordered = [...rows].sort((a,b)=>b.fv-a.fv);
  const perc = new Map();
  for (let i=0;i<ordered.length;) {
    let j=i+1;
    while(j<ordered.length && ordered[j].fv===ordered[i].fv) j++;
    const pct = 100*(1-(i+(j-1))/2/(ordered.length-1));
    for(let k=i;k<j;k++) perc.set(ordered[k].id,pct);
    i=j;
  }
  return perc;
}

function marketAudit(rows, snapshots, day) {
  const feeds = new Set(), support = new Map(), coverage = [];
  for(const snap of snapshots){
    assert.ok(typeof snap.source === 'string' && /^[a-z0-9-]{2,40}$/.test(snap.source) && !feeds.has(snap.source),
      'Invalid or repeated source ID');
    feeds.add(snap.source);
    const age = (isoDay(day)-isoDay(snap.asOf))/DAY;
    const f = snap.format;
    assert.ok(f?.teams===12 && f.qbSlots===2 && f.ppr===.5 && f.tePremium===0 && f.dynasty===true &&
      ['offense','idp'].includes(f.scope) && (f.scope!=='idp' || f.idpScoring==='LOG'), 'Incompatible market snapshot');
    assert.ok(age>=0 && age<=14, 'Market snapshot must be at most 14 days old and not in the future');
    const ids = new Set();
    assert.ok(Array.isArray(snap.players) && snap.players.length>0, 'Empty market snapshot');
    const eligible = snap.players.map(p=>{
      assert.ok(idValid(p.id) && !ids.has(p.id) && Number.isFinite(p.value) && p.value>=0 &&
        (f.scope==='idp' ? IDP.has(p.pos) : POSITIONS.has(p.pos) && !IDP.has(p.pos) && p.pos!=='K'),
      'Bad or duplicate market player row');
      ids.add(p.id);
      return {id:p.id,pos:p.pos,fv:p.value};
    });
    const ownCounts = new Map();
    for(const row of rows) ownCounts.set(row.id,(ownCounts.get(row.id)||0)+1);
    const own = new Map(rows.filter(r=>idValid(r.id) && r.fv>0 && ownCounts.get(r.id)===1).map(r=>[r.id,r]));
    const matched = eligible.filter(r=>own.get(r.id)?.pos===r.pos);
    const cohorts = {};
    for(const pos of new Set(matched.map(r=>r.pos))){
      const group = matched.filter(r=>r.pos===pos);
      cohorts[pos] = {matched:group.length, compared:group.length>=15 && new Set(group.map(r=>r.fv)).size>=5};
      if(!cohorts[pos].compared) continue;
      const ext = rank(group), calc = rank(group.map(r=>own.get(r.id)));
      for(const r of group){
        if(!support.has(r.id)) support.set(r.id,[]);
        support.get(r.id).push({source:snap.source, gap:Math.round((calc.get(r.id)-ext.get(r.id))*100)/100});
      }
    }
    coverage.push({source:snap.source,asOf:snap.asOf,matched:matched.length,cohorts});
  }
  const flags = [];
  for(const r of rows){
    const gaps = support.get(r.id) || [];
    const sorted = gaps.map(x=>x.gap).sort((a,b)=>a-b);
    if(!sorted.length) continue;
    const median = (sorted[Math.floor((sorted.length-1)/2)] + sorted[Math.floor(sorted.length/2)])/2;
    const agreeing = gaps.filter(x=>Math.sign(x.gap)===Math.sign(median) && Math.abs(x.gap)>=25);
    if(Math.abs(median)>=25 && agreeing.length>=Math.min(2,gaps.length)){
      flags.push({key:r.key,id:r.id,pos:r.pos,fv:r.fv,percentileGap:median,
        sources:gaps,kind:agreeing.length>1?'multi-source-agreement':'one-source-only'});
    }
  }
  return {coverage,flags:flags.sort((a,b)=>Math.abs(b.percentileGap)-Math.abs(a.percentileGap))};
}

const ageAuditName=value=>String(value||'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
  .replace(/\b(?:jr|sr|ii|iii|iv)\b/g,'').replace(/[^a-z0-9]/g,'');
const ageAuditGroup=pos=>({DE:'DL',DT:'DL',NT:'DL',EDGE:'DL',ILB:'LB',MLB:'LB',OLB:'LB',CB:'DB',FS:'DB',SS:'DB',S:'DB'}[pos]||pos);
function birthdayInputAudit(rows, cache, day, at=null){
  const ageDate=isoDay(day),captured=cache?._fetched_at;
  if(!Number.isFinite(captured)||captured<=0||(at == null ? captured*1000>=ageDate.getTime()+DAY : captured*1000>quoteAuditClock(day,at).getTime())||
      !cache.players||typeof cache.players!=='object'||Array.isArray(cache.players))return {status:'no-dated-catalog',checked:0,flags:[]};
  const counts=new Map();
  for(const r of rows)if(idValid(r.id))counts.set(r.id,(counts.get(r.id)||0)+1);
  const out={status:'checked',checked:0,skipped:0,flags:[]};
  for(const quote of rows){
    const p=counts.get(quote.id)===1?cache.players[quote.id]:null;
    const names=ageAuditName(p?.full_name||(p?.first_name&&p?.last_name?p.first_name+' '+p.last_name:''));
    const positions=[p?.position,...(Array.isArray(p?.fantasy_positions)?p.fantasy_positions:[])].map(ageAuditGroup);
    if(!p||!names||names!==ageAuditName(quote.key)||!positions.includes(quote.pos)||!Number.isInteger(quote.age)){
      out.skipped++;continue;
    }
    const dob=p.birth_date;
    let birth;
    try{birth=isoDay(dob);}catch{out.skipped++;continue;}
    const observed=ageDate.getUTCFullYear()-birth.getUTCFullYear()-Number(day.slice(5)<dob.slice(5));
    if(observed<18||observed>55){out.skipped++;continue;}
    out.checked++;
    if(observed!==quote.age)out.flags.push({kind:'verified-whole-age-review',key:quote.key,id:quote.id,pos:quote.pos,published:quote.age,verified:observed,asOf:day});
  }
  return out;
}

function compare(before,after,snapshots,day,allowed) {
  const trouble = [], warnings = [], summary = {};
  const requireReview = flag => {
    flag.signature = JSON.stringify([flag.board,flag.kind,flag.id,flag.before,flag.after]);
    if(!allowed.has(flag.signature)) trouble.push(flag);
    return flag;
  };
  const ownerPolicy={checked:false,before:0,after:0,flags:[]};
  if (Object.hasOwn(before,'ownerPolicy') && Object.hasOwn(after,'ownerPolicy')) {
    ownerPolicy.checked=true;
    for (const scope of ['canonical','quarterback']) {
      const prior=before.ownerPolicy[scope],next=after.ownerPolicy[scope];
      assert.ok(prior && next && !Array.isArray(prior) && !Array.isArray(next) &&
        typeof prior==='object' && typeof next==='object', 'Missing owner pin ledger');
      ownerPolicy.before+=Object.keys(prior).length;
      ownerPolicy.after+=Object.keys(next).length;
      for (const key of [...new Set([...Object.keys(prior),...Object.keys(next)])].sort()) {
        const hasNext=Object.hasOwn(next,key);
        const a=Object.hasOwn(prior,key)?prior[key]:null;
        const b=hasNext?next[key]:null;
        const id=scope+':'+key;
        if (hasNext && (!key.trim()||!Number.isSafeInteger(b)||b<=0)) {
          const f={board:'owner-policy',kind:'invalid-owner-price-anchor',key,id,before:a,after:b};
          trouble.push(f);ownerPolicy.flags.push(f);
        } else if(a!==b) {
          ownerPolicy.flags.push(requireReview({board:'owner-policy',kind:'owner-price-anchor-change',
            key,id,before:a,after:b}));
        }
      }
    }
  }
  const fields = ['age','birthDate','role','raw','productionMultiplier','ageMultiplier','positionWeight','anchor'];
  for(const board of Object.keys(after).filter(key=>key!=='ownerPolicy')){
    const a = before[board], b = after[board];
    const byKey = new Map(a.map(r=>[r.key,r]));
    const byId = new Map();
    const candidateIds = new Map(), priorCounts = new Map();
    for(const r of a) if(idValid(r.id)){
      priorCounts.set(r.id,(priorCounts.get(r.id)||0)+1);
      byId.set(r.id,r);
    }
    for(const r of b) if(idValid(r.id)) candidateIds.set(r.id,(candidateIds.get(r.id)||0)+1);
    const flags = [];
    const paired = new Set();
    let unmatched = 0, changed = 0;
    for(const now of b){
      const sameName = byKey.get(now.key);
      if(!POSITIONS.has(now.pos) || !Number.isFinite(now.fv) || now.fv<=0){
        // Structural invalid quotes cannot be approved.
        const flag = {board,kind:'invalid-quote',key:now.key,id:now.id,before:sameName?.fv??null,after:now.fv};
        trouble.push(flag); flags.push(flag);
        continue;
      }
      if(now.anchor!=null && (!Number.isSafeInteger(now.anchor)||now.anchor<=0||now.fv!==now.anchor)){
        // If the declared pin and the actual quoted price differ, syntax is
        // not enough. This remains fatal even if someone approves a price delta.
        const f={board,kind:'owner-price-anchor-not-applied',key:now.key,id:now.id,before:now.anchor,after:now.fv};
        trouble.push(f);flags.push(f);
      }
      // This is a provenance requirement, not a price target. A runtime
      // floor quote may still have a separately documented owner anchor;
      // the underlying production multiplier must not inherit a role guess.
      if(now.runtimeOnly===true &&
          (now.raw===null || Number.isFinite(now.raw) && now.raw<=.15) &&
          now.productionMultiplier!==.15){
        const flag={board,kind:'runtime-floor-provenance-mismatch',key:now.key,id:now.id,
          before:sameName?.productionMultiplier??null,after:now.productionMultiplier,raw:now.raw};
        trouble.push(flag);flags.push(flag);
      }
      if(idValid(now.id) && candidateIds.get(now.id)>1 && (candidateIds.get(now.id)>priorCounts.get(now.id) || !priorCounts.has(now.id))){
        const flag = {board,kind:'new-id-collision',key:now.key,id:now.id,before:priorCounts.get(now.id)??0,after:candidateIds.get(now.id)};
        trouble.push(flag); flags.push(flag);
      }
      if(sameName && idValid(sameName.id) && now.id!==sameName.id){
        flags.push(requireReview({board,kind:'identity-drift',key:now.key,id:sameName.id,before:sameName.id,after:now.id}));
        continue;
      }
      const verified = idValid(now.id) && priorCounts.get(now.id)===1 && candidateIds.get(now.id)===1;
      const prev = verified ? byId.get(now.id) : sameName?.id===now.id ? sameName : null;
      if(!prev){
        unmatched++;
        warnings.push({board,kind:'new-or-unmatched-quote',key:now.key,id:now.id,pos:now.pos,fv:now.fv});
        continue;
      }
      paired.add(prev.key);
      if(now.fv!==prev.fv) changed++;
      if(prev.pos!==now.pos){
        flags.push(requireReview({board,kind:'position-drift',key:now.key,id:now.id||now.key,before:prev.pos,after:now.pos}));
      }
      if(trip(prev.fv,now.fv)){
        flags.push(requireReview({board,kind:'large-fv-move',key:now.key,id:now.id||now.key,before:prev.fv,after:now.fv,
          position:now.pos,identity:verified?'exact-id':'same-key-only',
          inputs:Object.fromEntries(fields.filter(f=>prev[f]!==now[f]).map(f=>[f,[prev[f],now[f]]])),
          context:Object.fromEntries(fields.map(f=>[f,now[f]]))}));
      }
    }
    for(const row of a) if(!paired.has(row.key) && !b.some(r=>r.key===row.key)){
      const isLoss = board==='static';
      const flag = {board,kind:isLoss?'missing-static-quote':'roster-quote-left-board',key:row.key,
        id:row.id||row.key,before:row.fv,after:null};
      if(isLoss) flags.push(requireReview(flag)); else warnings.push(flag);
    }
    summary[board] = {baseline:a.length,candidate:b.length,matched:paired.size,changed,unmatched,flags};
  }
  const market = marketAudit(after['league-first'],snapshots,day);
  return {status:trouble.length?'REVIEW_REQUIRED':'PASS',asOf:day,threshold:'>=15% and >=250 FV',
    boards:summary,ownerPolicy,trouble,warnings,market:{status:market.coverage.length?'compared':'not supplied',...market}};
}

function parseDatedReview(doc, day, at, now=new Date()) {
  // Keep historic date-only review arrays at midnight. An explicit receipt
  // can use the exact, settled UTC epoch where its new input became valid.
  if (Array.isArray(doc)) return {rows:doc,at};
  assert.ok(doc && Object.keys(doc).sort().join(',')==='records,replay_at,schema_version' &&
    doc.schema_version===2 && Array.isArray(doc.records) && typeof doc.replay_at==='string',
    'Invalid timestamped quote review receipt');
  const epoch=quoteAuditClock(day,doc.replay_at);
  assert.ok(Number.isFinite(now.getTime()) && epoch<=now,'Quote review receipt is future-dated');
  if(at!=null) assert.equal(quoteAuditClock(day,at).toISOString(),epoch.toISOString(),'Conflicting quote review clocks');
  return {rows:doc.records,at:doc.replay_at};
}

function main(argv) {
  const paths = {market:[]}, known = new Set(['base','candidate','as-of','at','review','out','market']);
  for(let i=0;i<argv.length;i+=2){
    const key=argv[i].slice(2), value=argv[i+1];
    assert.ok(known.has(key) && value && !value.startsWith('--'), 'Unknown or missing argument: '+argv[i]);
    if(key==='market') paths.market.push(value); else paths[key]=value;
  }
  assert.ok(paths.base && paths.candidate && paths['as-of'], 'Use --base DIR --candidate DIR --as-of YYYY-MM-DD');
  const allowed = new Set();
  if(paths.review){
    const review=parseDatedReview(read(paths.review),paths['as-of'],paths.at);
    paths.at=review.at;
    for(const row of review.rows){
      assert.ok(typeof row.signature==='string' && typeof row.reason==='string' && row.reason.trim().length>=12,
        'Review requires exact signature and a written reason');
      assert.ok(!allowed.has(row.signature), 'Duplicate review record');
      allowed.add(row.signature);
    }
  }
  const candidate=replay(paths.candidate,paths['as-of'],paths.at);
  const report = compare(replay(paths.base,paths['as-of'],paths.at),candidate,paths.market.map(read),paths['as-of'],allowed);
  report.replayAt=quoteAuditClock(paths['as-of'], paths.at).toISOString();
  const catalog=path.join(paths.candidate,'data/players_cache.json');
  report.ageInput=birthdayInputAudit(candidate['league-first'],fs.existsSync(catalog)?read(catalog):null,paths['as-of'],paths.at);
  report.warnings.push(...report.ageInput.flags);
  const json=JSON.stringify(report,null,2)+'\n';
  if(paths.out) fs.writeFileSync(paths.out,json);
  else process.stdout.write(json);
  if(report.trouble.length) process.exitCode=1;
}
if(require.main===module) main(process.argv.slice(2));
module.exports={replay,compare,marketAudit,rank,birthdayInputAudit,quoteAuditClock,parseDatedReview};
