'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {replay} = require('../../scripts/validation/trade_release_gate/check_quote_release.cjs');
const version = require('node:crypto');
const [output, capturedAt] = process.argv.slice(2);
assert.ok(output && capturedAt && new Date(capturedAt).toISOString() === capturedAt,
  'Pass an output path and capture time in UTC ISO milliseconds');
const root = path.resolve(__dirname,'../..');
const head = execFileSync('git',['rev-parse','HEAD'],{cwd:root,encoding:'utf8'}).trim();
const inputs = {};
for(const file of ['index.html','data/league_rosters.json','data/my_roster.json']){
  const current=fs.readFileSync(path.join(root,file));
  const committed=execFileSync('git',['show',head+':'+file],{cwd:root,maxBuffer:4e6});
  assert.ok(current.equals(committed),file+' must match the captured commit');
  inputs[file]=version.createHash('sha256').update(current).digest('hex');
}
const asOf=capturedAt.slice(0,10);
const board=replay(root,asOf)['league-first'];
const counts=new Map();
for(const r of board) if(r.id) counts.set(r.id,(counts.get(r.id)??0)+1);
const rows=board.sort((a,b)=>a.key.localeCompare(b.key)).map(({key,id,pos,fv,runtimeOnly})=>({
  key,id,pos,fv,runtimeOnly,uniqueExactId: Boolean(id && counts.get(id)===1)
}));
const out={purpose:'Frozen incumbent for future LOG analysis; does not deploy or alter prices',
  capturedAt,asOf,productionCommit:head,method:'real calculator JS with committed LOG roster receipts',
  earliestEligibleWeek:16,totalRows:rows.length,rowsWithUniqueExactId:rows.filter(r=>r.uniqueExactId).length,
  inputs, rows};
fs.writeFileSync(output,JSON.stringify(out,null,2)+'\n',{flag:'wx'});
console.log(out.totalRows+' frozen rows, '+out.rowsWithUniqueExactId+' have a unique exact ID');
