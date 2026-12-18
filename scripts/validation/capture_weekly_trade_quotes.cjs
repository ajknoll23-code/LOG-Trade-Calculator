'use strict';
// Replays local snapshots without network or file writes; JSON is stdout only.
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const [repo, asOf, candidate] = process.argv.slice(2);
if (!repo || !asOf || !Number.isFinite(Date.parse(asOf))) {
  throw new Error('Usage: node capture_weekly_trade_quotes.cjs REPO AS_OF_UTC [CANDIDATE_MARKET]');
}
const read = name => fs.readFileSync(path.join(repo, name), 'utf8');
const sha = b => crypto.createHash('sha256').update(b).digest('hex');
const html = read('index.html'), runtime = read('scripts/team_utility_projection_runtime.js'),
      league = read('data/league_rosters.json'), own = read('data/my_roster.json');
const baseline = read('scripts/artifacts/generated/market_values.json');
const alternate = candidate ? fs.readFileSync(candidate, 'utf8') : null;
(async () => {
  const b = await chromium.launch({ executablePath:process.env.CHROMIUM_PATH, args:['--no-sandbox'] });
  try {
    const page = await b.newPage(), errs = [];
    page.on('pageerror', err => errs.push(err.message));
    await page.clock.setFixedTime(new Date(asOf));
    await page.route('**/*', route => {
      const u = new URL(route.request().url()), headers = { 'access-control-allow-origin':'*' };
      if (u.hostname === 'log-review.invalid' && u.pathname === '/index.html')
        return route.fulfill({ contentType:'text/html', body:html });
      if (u.hostname === 'log-review.invalid' && u.pathname.endsWith('team_utility_projection_runtime.js'))
        return route.fulfill({ contentType:'text/javascript', body:runtime });
      if (u.hostname === 'raw.githubusercontent.com' && u.pathname.endsWith('/data/league_rosters.json'))
        return route.fulfill({ json:JSON.parse(league), headers });
      if (u.hostname === 'raw.githubusercontent.com' && u.pathname.endsWith('/data/my_roster.json'))
        return route.fulfill({ json:JSON.parse(own), headers });
      return route.abort();
    });
    await page.goto('https://log-review.invalid/index.html');
    await page.waitForFunction(() => !!window.TD_RUNTIME_PLAYER_VALUE_GUARD && Object.keys(LEAGUE_ROSTERS).length === 12);
    const result = await page.evaluate(([l,o,base,alt]) => {
      mergeLeagueRosters(l);
      mergeLiveRoster(o);
      const has = (x,k) => Object.prototype.hasOwnProperty.call(x,k);
      const rows = Object.entries(PLAYER_DB).map(([key,p]) => ({
        key, id:String(p.fv_age_sleeper_id || tradeQuoteStaticProofId(key,p.pos) ||
                       (typeof PACKAGE_UI_SLEEPER_IDS !== 'undefined' && PACKAGE_UI_SLEEPER_IDS[key]) || ''),
        position:p.pos, role:p.role, age:p.age, team:p.team, rostered:!!p.currentlyRostered,
        name:p.name || key, fv:playerValueByKey(key), provisional:p.provisionalRosterFV === true,
        owner_anchor:has(CAL26_FV_OWNER_ANCHORS,key),
        no_real_history:has(NO_REAL_PRODUCTION_HISTORY,key),
      }));
      const fixed = rows.map(({key,fv}) => [key,fv]);
      function market(payload) {
        MARKET_VALUE = payload;
        MARKET_VALUE_STATUS = 'ready';
        const counts = { available:0, no_archive_record:0, center_mismatch:0, other_guard:0 };
        for (const {key,fv} of rows) {
          const item = payload.players[key];
          if (marketValueForPlayer(key,fv)) counts.available++;
          else if (!item) counts.no_archive_record++;
          else if (item.fundamental_value !== fv) counts.center_mismatch++;
          else counts.other_guard++;
        }
        const valid = rows.find(({key,fv}) => marketValueForPlayer(key,fv));
        if (!valid || marketValueForPlayer(valid.key,valid.fv+1) ||
            marketValueForPlayer(valid.key,valid.fv,{ quoteKind:'what-if' }))
          throw new Error('Market evidence guard did not reject invalid quotes');
        if (JSON.stringify(fixed) !== JSON.stringify(rows.map(({key}) => [key,playerValueByKey(key)])))
          throw new Error('Market artifact changed Fundamental Value');
        return counts;
      }
      return { rows, market_coverage:{ archived:market(base), rebased:alt ? market(alt) : null } };
    }, [JSON.parse(league),JSON.parse(own),JSON.parse(baseline),alternate && JSON.parse(alternate)]);
    assert.deepEqual(errs,[]);
    process.stdout.write(JSON.stringify({
      trade_quote_schema:1, as_of:new Date(asOf).toISOString(),
      sha256:{ index:sha(html), runtime:sha(runtime), league:sha(league), own:sha(own) },
      ...result
    })+'\n');
  } finally { await b.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
