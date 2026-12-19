const assert=require('node:assert/strict');
const test=require('node:test');
const {parseArchive,matchGrade,leaderboardRows,sideGrade}=require('../../assets/log-trade-comps');
const archive=parseArchive(require('../../data/trade_history.json'));
const gradeData=require('../../data/trade_grades.json');

test('standings reconcile with point receipts for every franchise',()=>{
  const {standings,graded,pending}=leaderboardRows(archive,gradeData);
  assert.equal(standings.length,12);
  assert.equal(graded+pending,archive.trades.length);
  const sum=k=>standings.reduce((n,r)=>n+r[k],0);
  assert.equal(sum('wins'),sum('losses'));
  assert(Math.abs(sum('net'))<.01);
  assert.equal(sum('pending'),archive.trades.filter(t=>matchGrade(t,gradeData)?.team_status!=='graded')
    .reduce((n,t)=>n+t.sides.length,0));
  for(const r of standings){
    assert.equal(r.wins+r.losses+r.ties,r.graded);
    assert.equal(r.graded+r.pending,r.trades);
  }
  if(archive.trades.length===95 && gradeData.through['2026']===14){
    assert.equal(graded,60); assert.equal(pending,35);
    const r=standings[0];
    assert.deepEqual([r.id,r.wins,r.losses,r.ties,r.net,r.pending],[4,10,3,1,159124,8]);
  }
});
test('season scope still lists all franchises and cannot count other years',()=>{
  const {standings,graded,pending}=leaderboardRows(archive,gradeData,'2024');
  assert.equal(standings.length,12);
  assert.equal(graded+pending,archive.trades.filter(t=>t.league_season==='2024').length);
  assert(standings.some(r=>r.name==='Dynasty Quest'));
});
test('pending and partial grades are not counted as wins or ranked points',()=>{
  const none=leaderboardRows(archive,null);
  assert.equal(none.graded,0);assert.equal(none.pending,archive.trades.length);
  assert(none.standings.every(r=>r.rank===null&&r.net===0));
  const open=archive.trades.find(t=>matchGrade(t,gradeData)?.team_status==='open_picks');
  assert.equal(sideGrade(matchGrade(open,gradeData),open.sides[0].roster_id),'Open');
  assert.equal(sideGrade({team_status:'incomplete'},1),'Partial');
});
test('per-team grades use club points, not career production',()=>{
  const t=archive.trades.find(t=>t.transaction_id==='1114249640074932224');
  const g=matchGrade(t,gradeData);
  assert.equal(sideGrade(g,7),'Loss');assert.equal(sideGrade(g,8),'Win');
  const initial=archive.trades.find(t=>t.transaction_id==='1111360850427785216');
  assert(initial.sides.every(s=>sideGrade(matchGrade(initial,gradeData),s.roster_id)==='Tie'));
});

const {exactPickSlot,searchParts,teamDelta,compareTeamTrades}=require('../../assets/log-trade-comps');
test('exact draft codes derive from verified overall picks, not draft seats or original roster IDs',()=>{
  const {accepted}=leaderboardRows(archive,gradeData);
  const forTrade=id=>accepted.get(id).sides.flatMap(s=>s.assets);
  assert.equal(exactPickSlot(forTrade('1112871152503861248').find(a=>a.name==='Jahmyr Gibbs')),'2024 2.12');
  assert.equal(exactPickSlot(forTrade('1111360850427785216').find(a=>a.name==='Dontayvion Wicks')),'2024 33.02');
  assert.equal(exactPickSlot(forTrade('1111360850427785216').find(a=>a.name==='Carl Granderson')),'2024 33.01');
  assert.equal(exactPickSlot({type:'pick',season:'2024',round:2,overall:25,name:'Wrong round'}),'');
  assert.equal(exactPickSlot({type:'pick',season:'2024',round:2,overall:24}),'');
  const picks=[...accepted.values()].flatMap(g=>g.sides.flatMap(s=>s.assets)).filter(a=>a.type==='pick');
  assert.ok(picks.length>0);
  assert.ok(picks.every(p=>p.name?Boolean(exactPickSlot(p)):!exactPickSlot(p)));
});
test('pick searches preserve exact slots and ordinary name terms',()=>{
  assert.deepEqual(searchParts('Gibbs 2024 02.12'),{slots:['2024 2.12'],terms:['gibbs']});
  assert.deepEqual(searchParts('2024 3.6 + 2025 2.09'),{slots:['2024 3.06','2025 2.09'],terms:[]});
  assert.deepEqual(searchParts('2024 2.13'),{slots:[null],terms:[]});
  assert.deepEqual(searchParts('2024 Wicks'),{slots:[],terms:['2024','wicks']});
});
test('signed two-team rankings put missing or unresolved deals below every completed result',()=>{
  const {accepted}=leaderboardRows(archive,gradeData);
  for(let roster=1;roster<=12;roster++){
    const scoped=archive.trades.filter(t=>t.sides.some(s=>s.roster_id===roster));
    const expected=scoped.filter(t=>accepted.get(t.transaction_id)?.team_status==='graded').map(t=>{
      const [own,opp]=[true,false].map(own=>accepted.get(t.transaction_id).sides.find(s=>(s.roster_id===roster)===own));
      const number=Math.round((own.team_points-opp.team_points)*100);
      assert.equal(teamDelta(accepted.get(t.transaction_id),roster),number);
      return number;
    });
    for(const worst of [false,true]){
      const actual=scoped.slice().sort((a,b)=>compareTeamTrades(a,b,accepted,roster,worst))
        .map(t=>teamDelta(accepted.get(t.transaction_id),roster));
      assert.deepEqual(actual.slice(0,expected.length),expected.slice().sort((a,b)=>worst?a-b:b-a));
      assert(actual.slice(expected.length).every(value=>value===null));
    }
  }
});

const {dashboardStats}=require('../../assets/log-trade-comps');
test('dashboard independently reconciles receipt types, franchise pairings and outcome flips',()=>{
  const dash=dashboardStats(archive,gradeData);
  assert.equal(dash.deals,archive.trades.length);
  assert.equal(Object.values(dash.mix).reduce((a,b)=>a+b,0),dash.deals);
  assert.equal(dash.volume.reduce((n,v)=>n+v.count,0),dash.deals);
  assert.equal(dash.graded+dash.open+dash.pending,dash.deals);
  const franchise=4;
  for(const year of ['all',...archive.seasons.keys()]){
    const d=dashboardStats(archive,gradeData,year,franchise);
    const matches=archive.trades.filter(t=>(year==='all'||t.league_season===year)&&t.sides.some(s=>s.roster_id===franchise));
    assert.equal(d.deals,matches.length);
    for(const r of d.partners)assert.equal(r.count,matches.filter(t=>t.sides.some(s=>s.roster_id===r.ids[0])).length);
    assert(d.flips.every(({trade:t,grade:g})=>matches.includes(t)&&g.team_status==='graded'&&g.status==='graded'&&g.team_leaders[0]!==g.leaders[0]));
  }
  const noGrades=dashboardStats(archive,null);
  assert.equal(noGrades.deals,dash.deals);
  assert.equal(noGrades.graded,0);assert.equal(noGrades.open,0);assert.equal(noGrades.decisive,0);
  assert.equal(noGrades.pending,noGrades.deals);
  assert.deepEqual(noGrades.mix,dash.mix);
  if(archive.trades.length===95&&gradeData.through['2026']===14){
    assert.deepEqual(dash.volume.map(v=>v.count),[26,42,27]);
    assert.deepEqual([dash.graded,dash.open,dash.pending,dash.flips.length],[60,35,0,8]);
    assert.deepEqual([dash.pickEntries,dash.resolved,dash.undrafted],[234,178,56]);
    assert.deepEqual([dash.packages,dash.decisive,dash.moved],[67,51,47]);
    assert.deepEqual(dash.mix,{players:11,picks:22,mixed:62,faab:0});
    assert.equal(dash.flips[0].trade.transaction_id,'1113602766582145024');
  }
});
