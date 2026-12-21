'use strict';
// Retrospective replay from public GitHub Pages commit custody, NOT a prospective quote capture.
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict'),vm=require('node:vm'),{createHash}=require('node:crypto');
const [baseline,historyDir]=process.argv.slice(2);
const read=f=>JSON.parse(fs.readFileSync(f,'utf8'));
const digest=f=>createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const info=read(path.join(historyDir,'DEPLOYMENT_STAMPS.json'));
const evidence=read(path.join(baseline,'research/package-adjustment-v1/prospective/trade_evidence.json'));
const exactKeys=new Set(['QB','RB','WR','TE','K','DL','LB','DB']);
const group=p=>({DE:'DL',DT:'DL',NT:'DL',OLB:'LB',ILB:'LB',CB:'DB',S:'DB',FS:'DB',SS:'DB'})[p]||p;
const samePos=(a,b)=>a===b||group(a)===group(b);
const idOk=x=>typeof x==='string'&&/^\d{1,12}$/.test(x);
const names=x=>String(x??'').normalize('NFKC').toLowerCase().replace(/[.’'\-]/g,'').replace(/\s+/g,' ').trim();
function load(h,stamp){
 const d=path.join(historyDir,h), html=fs.readFileSync(path.join(d,'index.html'),'utf8');
 const js=[...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map(x=>x[1]).find(x=>x.includes('const PLAYER_DB = {'));
 if(!js)throw Error('no exact application quote source');
 const stop=js.search(/\ndocument\.getElementById\(['"]resetBtn['"]\)/);
 if(stop<=0)throw Error('unsupported historical entry-point');
 const epoch=new Date(stamp).getTime();a.ok(Number.isFinite(epoch));
 class FrozenDate extends Date{constructor(...args){super(...(args.length?args:[epoch]));}static now(){return epoch;}}
 const f=['index.html','data/league_rosters.json','data/my_roster.json','scripts/artifacts/generated/value_uncertainty.json'];
 const [league,mine,unc]=f.slice(1).map(x=>read(path.join(d,x)));
 const element={dataset:{},style:{},classList:{add(){},remove(){},toggle(){}},setAttribute(){},focus(){}};
 const document={getElementById:()=>element,querySelector:()=>null,querySelectorAll:()=>[]};
 const take=order=>JSON.parse(vm.runInNewContext(js.slice(0,stop)+`
   for(const mode of order)if(mode==='l')mergeLeagueRosters(league);else mergeLiveRoster(mine);
   JSON.stringify(Object.entries(PLAYER_DB).map(([key,p])=>{
     const id=p.fv_age_sleeper_id||(typeof tradeQuoteStaticProofId==='function'?tradeQuoteStaticProofId(key,p.pos):null)||p.runtimeQuoteSleeperId||null;
     return {key,pos:p.pos,id:id?String(id):null,fv:playerValueByKey(key)};
   }));
 `,{Date:FrozenDate,window:{location:{search:''}},document,localStorage:{getItem:()=>null},URLSearchParams,console:{warn(){},log(){}},league,mine,order},{timeout:10000}));
 let runtime;let loadOrdersAgree=false;let boards;
 if(/function mergeLeagueRosters\(/.test(js)&&/function mergeLiveRoster\(/.test(js)){
   boards=['l','lm','ml'].map(take);
   const norm=x=>JSON.stringify([...x].sort((a,b)=>a.key.localeCompare(b.key)));
   loadOrdersAgree=boards.every(x=>norm(x)===norm(boards[0]));
   runtime=boards[1];
 }else throw Error('historical roster hydration unsupported');
 const idx=new Map();
 const put=(key,pos,id,source)=>{
  const k=names(key);if(!k||!pos||!idOk(id))return;
  const xs=idx.get(k)??[];xs.push({pos:group(pos),id,source});idx.set(k,xs);
 };
 for(const [key,r] of Object.entries(unc.players??{}))put(key,r.pos,String(r.sleeper_id??''),'same_revision_archived_ids');
 function walk(x){
  if(Array.isArray(x)){x.forEach(walk);return;}
  if(x===null||typeof x!=='object')return;
  const id=String(x.player_id??'');
  if(idOk(id))put(x.name??x.full_name,x.position??x.pos,id,'same_revision_roster_owners_not_exported');
  for(const v of Object.values(x))if(v&&typeof v==='object')walk(v);
 }
 walk(league);walk(mine);
 const byId=new Map(), rejected=new Set();
 for(const p of runtime){
  if(!exactKeys.has(p.pos)||!Number.isSafeInteger(p.fv)||p.fv<=0)continue;
  const matching=idx.get(names(p.key))?.filter(x=>samePos(x.pos,p.pos))??[];
  const ids=new Set(matching.map(x=>x.id));if(idOk(p.id))ids.add(p.id);
  if(ids.size!==1)continue;
  const id=[...ids][0];
  if(byId.has(id)){rejected.add(id);continue;}
  byId.set(id,{...p,id,identitySource:idOk(p.id)?'exact_app':'same_revision_unique_catalog_or_roster'});
 }
 for(const id of rejected)byId.delete(id);
 return {byId,boards,loadOrdersAgree,hashes:Object.fromEntries(f.map(k=>[k,digest(path.join(d,k))]))};
}
const out={status:'Historical replay only. Deployment server timestamp and immutable code can narrow input-era uncertainty, NOT prospective price or fairness evidence.',
 timing:'Uses last completed successful Pages workflow before each trade in a two-day lookup. Excludes a Pages workflow in flight at execution. GitHub raw historical snapshots are not observed user browser state or proof of external runtime inputs.',
 cases:[]};
for(const row of info.cases){
 const trade=evidence.trades[row.id];
 if(!row.selected||row.runs_not_done_at_trade){
  out.cases.push({id:row.id,status:'no_unambiguous_pages_basis'});continue;
 }
 const time=Date.parse(trade.created_at_utc),at=Date.parse(row.selected.updated_at);
 a.ok(at<time);a.equal(row.selected.conclusion,'success');
 try{
  const w=load(row.selected.head_sha,trade.created_at_utc);
  const all=trade.sides.flatMap(s=>s.received_assets);
  const player=all.filter(x=>x.type==='player');
  const matched=player.filter(x=>w.byId.has(x.player_id)).map(x=>{
    const q=w.byId.get(x.player_id);
    return {id:x.player_id,key:q.key,legacyArchive:x.fv,retrospectivePagesFV:q.fv,identity:q.identitySource};
  });
  out.cases.push({id:row.id,sourcePagesRun:row.selected.id,sourceSha:row.selected.head_sha,pagesEndedBeforeTradeHours:row.elapsed_hr,inputHashes:w.hashes,
   allLoadOrdersAgree:w.loadOrdersAgree,matchedIDs:matched.length,playerAssets:player.length,pricedPickCount:all.filter(x=>x.type==='pick'&&x.fv!=null).length,
   noNewPickPrice:true,status:matched.length!==player.length?'some_players_unresolved':w.loadOrdersAgree?'matched_historical_build':'load_modes_differ_research_only',
   quoteDifferences:matched.filter(x=>x.legacyArchive!==x.retrospectivePagesFV)});
 }catch(err){out.cases.push({id:row.id,sourcePagesRun:row.selected.id,sourceSha:row.selected.head_sha,status:'could_not_replay_exact_browser_source',error:String(err.message)});}
}
console.log(JSON.stringify(out,null,2));
