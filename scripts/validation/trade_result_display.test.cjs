// node --test scripts/validation/trade_result_display.test.cjs
// Optional TRADE_RESULT_BASELINE points to the unchanged index.html for parity tests.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { test } = require('node:test');
const { Script } = require('node:vm');

const index = process.env.TRADE_RESULT_INDEX || path.join(__dirname, '../../index.html');
const html = fs.readFileSync(index,'utf8');
const baseline = process.env.TRADE_RESULT_BASELINE
  ? fs.readFileSync(process.env.TRADE_RESULT_BASELINE,'utf8') : null;

function sourceFromPage(source) {
  const needed = (start, end) => {
    const a = source.indexOf(start), b = source.indexOf(end,a+1);
    assert.ok(a >= 0 && b > a, 'Missing source delimiters: ' + start);
    return source.slice(a,b);
  };
  const summary = source.includes('function renderTradeDecisionBrief(')
    ? needed('function currentTradeMarketFinding(','function tradeMarketContextHTML(') +
      needed('function renderTradeDecisionBrief(','function tradeLastSnapsHTML(')
    : '';
  return summary + needed('function sideTotal(side){','function renderPackageAdjustment(){') +
    needed('function render(){','function normalizeName(s){');
}

function createFixture(source) {
  const nodes = new Map();
  const document = {
    getElementById(id) {
      if (!nodes.has(id)) nodes.set(id,{
        textContent:'',hidden:true,
        style:{
          setProperty(name,value){this[name]=value;},
          removeProperty(name){delete this[name];}
        }
      });
      return nodes.get(id);
    }
  };
  const state = { myTeamSide:'A' };
  // All fixture quotes are synthetic; stale-quote behavior is tested separately.
  const context = { document, state, savedTradePlayerQuoteIsStale:() => false };
  for (const stub of [
    'renderNeedsPanel','renderKTC','renderPackageVote','renderFullRoster','renderFindTargets',
    'renderPositionLeaders','renderRosterStrength','sidePanelHTML','renderPackageAdjustment',
    'renderTradeRobustness','renderTradeImpact','cal09RenderVisibleTradeInjuryRisk',
    'renderSensitivity','renderMauling','draftPickOwnershipNotice','saveTradeFormDrafts','restoreTradeFormDrafts'
  ]) context[stub] = () => '';
  const runtime = new Script(sourceFromPage(source) + '\nthis.api={render,sideTotal,tradeVerdictTotals};')
    .runInNewContext(context);
  const read = id => document.getElementById(id).textContent;
  return (a,b) => {
    const player = value => ({type:'player',pos:'WR',value});
    state.A = a.map(player);
    state.B = b.map(player);
    runtime.render();
    const totals = runtime.tradeVerdictTotals();
    return {
      model:{
        raw:[runtime.sideTotal('A'),runtime.sideTotal('B')],
        result:[totals.A,totals.B], applied:Boolean(totals.packageAdjustment),
        verdict:read('verdictText'), sub:read('verdictSub'), threshold:read('verdictThreshold'),
        fill:['fillA','fillB'].map(id => document.getElementById(id).style.width)
      },
      rawLabel:read('tradeResultRawHeading'),
      decisionHidden:document.getElementById('tradeDecisionBrief').hidden,
      decisionUncertainty:read('decisionUncertainty'),
      rawSides:['labelA','labelB'].map(read),
      adjustedHidden:document.getElementById('tradeResultAdjusted').hidden,
      adjustedSides:['tradeResultAdjustedA','tradeResultAdjustedB'].map(read)
    };
  };
}

test('a supported package keeps raw values visibly separate when the verdict reverses', () => {
  const calculate = createFixture(html);
  const result = calculate([5000],[3300,3100]);
  const num = value => value.toLocaleString(undefined,{maximumFractionDigits:0});
  assert.deepEqual(result.model.raw,[5000,6400]);
  assert.deepEqual(result.model.result,[7404.438549670887,6400]);
  assert.equal(result.model.verdict,'Slightly Favors Side A');
  assert.equal(result.rawLabel,'Raw FV · before adjustment');
  assert.deepEqual(result.rawSides,['SIDE A — '+num(5000),'SIDE B — '+num(6400)]);
  assert.equal(result.adjustedHidden,false);
  assert.equal(result.decisionHidden,false);
  assert.match(result.decisionUncertainty,/Package Adjustment reverses the lead. Raw FV is higher on Side B/);
  assert.deepEqual(result.adjustedSides,[num(7404),num(6400)]);
  assert.match(html,/After Package Adjustment · used for verdict/);
});

test('calculation-side reversal copy follows side orientation, not a hardcoded team', () => {
  const calculate = createFixture(html);
  const result = calculate([3300,3100],[5000]);
  assert.equal(result.model.verdict,'Slightly Favors Side B');
  assert.match(result.decisionUncertainty,/Package Adjustment reverses the lead. Raw FV is higher on Side A/);
});

test('incomplete, one-for-one and unsupported packages do not leave stale adjusted totals', () => {
  const calculate = createFixture(html);
  calculate([5000],[3300,3100]);
  for (const [poolA,poolB] of [[[],[]],[[5000],[]],[[5000],[5000]],[[5000],[4800,1500]]]) {
    const result = calculate(poolA,poolB);
    assert.equal(result.model.applied,false);
    assert.equal(result.adjustedHidden,true);
    assert.equal(result.decisionHidden,!poolA.length||!poolB.length);
    assert.deepEqual(result.adjustedSides,['','']);
    assert.equal(result.rawLabel,poolA.length && poolB.length
      ? 'Raw FV · used for verdict' : 'Raw FV · before adjustment');
  }
});

test('deployed source gives identical values, meter, and verdict before and after', {skip:!baseline}, () => {
  const old = createFixture(baseline), current = createFixture(html);
  const cases = [[[],[]],[[5000],[]],[[5000],[3300,3100]],[[3300,3100],[5000]]];
  for (const target of [2500, 4269.25, 5000, 5558.25, 6078.7, 9000]) {
    for (const scale of [.6,.9,1,1.2,1.35,1.48,1.52,1.6]) {
      for (const share of [.5,.512,.55,.6,.67]) {
        const pair = [target*scale*share,target*scale*(1-share)];
        cases.push([[target],pair],[pair,[target]],[[target], [pair[0], pair[1],target*.2]]);
      }
    }
  }
  for (const [a,b] of cases) {
    const {sub,threshold,...currentMath}=current(a,b).model;
    const {sub:oldSub,threshold:oldThreshold,...oldMath}=old(a,b).model;
    assert.deepEqual(currentMath,oldMath);
  }
  console.log('Value, meter and verdict parity validated for ' + cases.length + ' trade scenarios');
});

test('displayed gap respects fair and slight verdict boundaries', () => {
  const calculate = createFixture(html);
  for (const [b, verdict, marker] of [[9301,'Fair Trade','just under 7%'],[9300,'Slightly Favors Side A','7%'],[8001,'Slightly Favors Side A','just under 20%'],[8000,'Strongly Favors Side A','20%']]) {
    const {model}=calculate([10000],[b]);
    assert.equal(model.verdict,verdict);
    assert.ok(model.sub.includes(marker),model.sub);
  }
});

test('fractional premium never claims an exact consolidation threshold was met', () => {
  const calculate = createFixture(html);
  assert.match(calculate([5000],[3817.6875,3586.3125]).model.sub,/0\.44 FV short/);
  assert.match(calculate([5000],[3817.6875,3586.7625]).model.sub,/clears.*0\.01 FV/);
  assert.match(calculate([5000],[3817.6875,3586.7525]).model.sub,/clears.*less than 0\.01 FV/);
});
