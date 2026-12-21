const test=require('node:test'), assert=require('node:assert/strict');
const {settings,ownership,projections,optimize,scenario,sideTeams,weeklyProjectionURL}=require('../../assets/log_lineup_impact.js');
const league_id='1326679131051532288';
const cfg=settings({league_id,season:'2026',roster_positions:['QB','FLEX','SUPER_FLEX','IDP_FLEX','BN'],
 scoring_settings:{pass_td:4,rec:.5,idp_tkl_solo:1.5}});
const receipts=Array.from({length:12},(_,i)=>({league_id,roster_id:i+1,players:[String(i+1),String(i+41)],
 taxi:[String(i+41)],reserve:[]}));
const record=(id,stats,positions=['QB'],injury_status)=>({player_id:String(id),week:16,season:'2026',
 season_type:'regular',category:'proj',game_id:'test',updated_at:Date.now(),stats,
 player:{fantasy_positions:positions,first_name:'Test',last_name:String(id),injury_status}});
const scores=(...players)=>new Map(players.map(([id,total,tags])=>[String(id),{id:String(id),total,tags}]));
test('uses actual slots, scoring and 12 exact ownership rows, removes taxi',()=>{
 assert.equal(cfg.cap,5);assert.equal(cfg.slots.length,4);
 assert.throws(()=>settings({league_id,season:'2026',roster_positions:['QB','NOPE','BN'],scoring_settings:{x:1}}));
 assert.deepEqual([...ownership(receipts).teams.get('1')],['1']);
 assert.equal(ownership(receipts).owners.get('41'),'1');
 assert.throws(()=>ownership(receipts.slice(1)));
 const truncated=structuredClone(receipts); delete truncated[0].reserve;
 assert.throws(()=>ownership(truncated),/reserve\/taxi data is incomplete/);
 assert.throws(()=>ownership(receipts.map(r=>({...r,players:['1']}))));
});
test('applies LOG weights; zeros are measurable, missing or definitely unavailable rows are not',()=>{
 const result=projections([record(1,{pass_yd:0,pass_int:0,pass_td:2}),record(2,{rec:4,rec_yd:0,rec_td:0},['WR']),
   record(3,{idp_tkl_solo:8},['DB'],'Out'),record(4,{rec:0,rec_yd:0,rec_td:0},['WR']),
   record(5,{pts_ppr:50},['WR'])],cfg,16);
 assert.equal(result.scores.get('1').total,8);
 assert.equal(result.scores.get('2').total,2);
 assert.equal(result.scores.get('4').total,0);
 assert(!result.scores.has('3'));assert(!result.scores.has('5'));
 assert.throws(()=>projections([record(1,{pass_td:1}),record(1,{pass_td:2})],cfg,16));
 assert.throws(()=>projections([record(1,{pass_td:2})],cfg,15));
});
test('slots flex correctly and fills a valid negative QB rather than counting him absent',()=>{
 const pts=scores(['1',-2,['QB']],['2',19,['WR']],['3',8,['RB']],['4',11,['DL','LB']]);
 const res=optimize(cfg.slots,['1','2','3','4','99'],pts);
 assert.equal(res.filled,4);assert.equal(res.total,36);assert.equal(res.missing,1);
 assert.equal(res.starters[0].id,'1');
});
test('exact optimization against exhaustive assignments, incl. shortages and dual eligibility',()=>{
 let seed=1792;
 const rng=n=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)%n);
 for(let t=0;t<700;t++){
   const rows=Array.from({length:rng(8)},(_,i)=>[String(i+1),rng(61)-20,Array.from(new Set(Array.from({length:1+rng(3)},()=>['QB','RB','WR','TE','DL','DB','LB'][rng(7)])))]);
   const map=scores(...rows), keys=rows.map(r=>r[0]), result=optimize(cfg.slots,keys,map);
   let best=[0,0];
   function visit(i,available,count,total){
     if(i===cfg.slots.length){if(count>best[0]||(count===best[0]&&total>best[1]))best=[count,total];return;}
     visit(i+1,available,count,total);
     for(const id of available){const p=map.get(id);
       if(p.tags.some(tag=>cfg.slots[i].eligible.includes(tag)))visit(i+1,available.filter(x=>x!==id),count+1,total+p.total);}
   }
   visit(0,keys,0,0);
   assert.deepEqual([result.filled,result.total],best);
 }
});
test('detects one cut for a 2-for-1 on a full team, regardless of missing or unpriced bench',()=>{
 const roster=new Set(['1','2','3','4','5']);
 const pts=scores(['1',10,['QB']],['2',11,['WR']],['3',20,['WR']],['4',15,['DL']],['7',17,['RB']]);
 const data=scenario(roster,['2'],['6','7'],cfg,pts);
 assert.equal(data.cuts,1);
 assert.equal(data.afterSize,6);
 assert.equal(data.before.filled,4);
 assert.equal(data.after.total-data.before.total,6);
 assert.equal(data.after.missing,2);
 const log=settings({league_id,season:'2026',roster_positions:[...Array(17).fill('WR'),...Array(20).fill('BN')],scoring_settings:{rec:.5}});
 assert.equal(scenario(new Set(Array.from({length:37},(_,i)=>String(i+1))),['37'],['38','39'],log,new Map()).cuts,1);
});
test('assigns senders by exact IDs and rejects wrong teams, unverified quotes, and crossed ownership',()=>{
 const o=ownership(receipts);
 const data={A:[{id:'41',name:'Taxi asset'}],B:[{id:'2',name:'Other player'}]};
 assert.deepEqual(sideTeams(o,data,{A:'',B:''}),{A:'1',B:'2'});
 assert.throws(()=>sideTeams(o,data,{A:'2',B:''}));
 assert.throws(()=>sideTeams(o,{A:[{id:null,name:'What-if'}],B:[]},{A:'',B:''}));
 assert.throws(()=>sideTeams(o,{A:[{id:'1'},{id:'2'}],B:[]},{A:'',B:''}));
 assert.deepEqual(sideTeams(o,{A:[{id:'1'}],B:[]},{A:'',B:'2'}),{A:'1',B:'2'});
});

test('the browser requests exact weekly detailed projections from the verified .app feed',()=>{
 const url=weeklyProjectionURL('2026',16);
 assert.equal(url.origin,'https://api.sleeper.app');
 assert.equal(url.pathname,'/projections/nfl/2026/16');
 assert.equal(url.searchParams.get('season_type'),'regular');
 assert.deepEqual(url.searchParams.getAll('position[]'),['QB','RB','WR','TE','K','DL','LB','DB']);
});
test('missing core projection cannot become zero, and inactive status cannot be masked by Questionable',()=>{
 const rec=record(2,{rec:4,rec_yd:0,rec_td:0},['WR','DB']);
 const wrong=record(3,{rec:6},['WR']);
 const out=record(4,{rec:9,rec_yd:0,rec_td:0},['WR'],'Questionable');
 out.player.status='Inactive';
 const r=projections([rec,wrong,out],cfg,16);
 assert.deepEqual(r.scores.get('2').tags,['WR']);
 assert(!r.scores.has('3'));
 assert(!r.scores.has('4'));
 assert.throws(()=>projections([{...rec,category:'stats'}],cfg,16),/did not match/);
});

test('compact summary shows points only when both lineup assignments fill all slots',()=>{
 const {projectedDelta}=require('../../assets/log_lineup_impact.js');
 assert.equal(projectedDelta({before:{filled:2,total:10.14},after:{filled:2,total:9.98}},2),-0.2);
 assert.equal(projectedDelta({before:{filled:2,total:10.0},after:{filled:2,total:10.0}},2),0);
 assert.equal(projectedDelta({before:{filled:1,total:10.14},after:{filled:2,total:30}},2),null);
 assert.equal(projectedDelta({before:{filled:2,total:9},after:{filled:0,total:0}},2),null);
});
