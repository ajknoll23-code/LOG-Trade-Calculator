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
