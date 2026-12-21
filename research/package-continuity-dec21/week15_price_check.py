"""Read-only partial week diagnostic with exact crosswalk and archived LOG scoring."""
from collections import defaultdict
from csv import DictReader
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import datetime as dt
import json, math, sys
import numpy as np

base,public,source,three = map(Path,sys.argv[1:5])
def read(p):return json.loads(p.read_text())
def table(p):
    with p.open(encoding='utf-8-sig') as f:return list(DictReader(f))
book=read(source)
quote={r['id']:r for r in book['verified_player_quotes']}
assert len(quote)==len(book['verified_player_quotes'])
sides=read(Path(__file__).parent/'REPRICE_SHADOW_TARGETS.json')
man=read(three)
three_only={r['id']:r['target'] for r in man['selected'].values()}
named={r['id']:k for k,r in man['selected'].items()}
named.update({'6794':'justin jefferson','7569':'nico collins','6819':'michael pittman','11752':'jeremiah trotter jr'})
weights=next(r['scoring_settings'] for r in read(base/'data/trade_history.json')['seasons'] if r['season']=='2026')
modes={'current':{},'staged_three':three_only,'research_five':sides['named_five'],'research_77':sides['full_77']}
assert len(modes['research_77'])==77
player_ids=defaultdict(set); pfr_ids=defaultdict(set)
for r in table(public/'ids.csv'):
    if r['pfr_id'] and r['sleeper_id']:
        pfr_ids[r['pfr_id']].add(r['sleeper_id']);player_ids[r['sleeper_id']].add(r['pfr_id'])
cross={p:next(iter(ids)) for p,ids in pfr_ids.items() if len(ids)==1 and len(player_ids[next(iter(ids))])==1}
games={r['game_id']:r for r in table(public/'games.csv') if r['season']=='2026' and r['week']=='15' and r['game_type']=='REG'}
final={k:g for k,g in games.items() if g['home_score'] and g['away_score']}
assert len(games)==16
snaps=defaultdict(dict)
for r in table(public/'snaps.csv'):
    if r['game_id'] not in final:continue
    g=final[r['game_id']]
    assert r['pfr_game_id']==g['pfr'] and {r['team'],r['opponent']}=={g['home_team'],g['away_team']}
    k=r['pfr_player_id']; assert k not in snaps[r['game_id']]
    snaps[r['game_id']][k]=r
checked={}
for game,people in snaps.items():
    teams=set([final[game]['away_team'],final[game]['home_team']])
    for t in teams:
        group=[q for q in people.values() if q['team']==t]
        if len(group)<30 or not all(sum(int(x[unit+'_snaps'])>0 for x in group)>=11 for unit in ('offense','defense')):
            break
    else:
        checked[game]=people
raw=read(public/'sleeper15.json')
def fp(r):
    assert all(isinstance(r.get(k,0),(int,float)) and math.isfinite(r.get(k,0)) for k in weights)
    return round(sum(r.get(k,0)*w for k,w in weights.items()),5)
summary={}; results=defaultdict(list)
for game,people in checked.items():
    for pfr_id,r in people.items():
        pid=cross.get(pfr_id)
        if not pid or pid not in quote:continue
        if pid not in raw:continue
        q=quote[pid]
        unit='offense' if q['pos'] in ['QB','RB','WR','TE'] else ('st' if q['pos']=='K' else 'defense')
        snapct=int(r[unit+'_snaps']);snapshare=float(r[unit+'_pct'])
        if snapct<=0:continue
        row={'id':pid,'pfr_id':pfr_id,'name':q['key'],'nfl_game':game,'team':r['team'],'pos':q['pos'],
             'snap_pct':snapshare,'snaps':snapct,'log_points':fp(raw[pid]),'current_fv':q['fv']}
        assert pid not in summary
        summary[pid]=row;results[q['pos']].append(row)
for pid,key in named.items():
    assert pid in summary, 'W15 input missing for '+key
    q=summary[pid]
    assert q['name']==key
def simulate(rows,seed):
    n=len(rows)
    ids=[q['id'] for q in rows]
    obs=np.array([q['log_points']for q in rows])
    ia,ib=np.triu_indices(n,1)
    good=obs[ia]!=obs[ib]
    ia,ib=ia[good],ib[good]
    truth=np.sign(obs[ia]-obs[ib])
    def marks(mode):
        fv=np.array([modes[mode].get(q['id'],q['current_fv']) for q in rows])
        return (np.sign(fv[ia]-fv[ib])*truth+1)*.5
    raw0=marks('current')
    rng=np.random.default_rng(seed)
    reps=[]
    for _ in range(500):
        mult=rng.poisson(size=n); p=mult[ia]*mult[ib]
        if p.sum():reps.append(p/p.sum())
    reps=np.asarray(reps)
    return {'players':n,'pairs':len(ia),'old':float(raw0.mean()),'challengers':{
        m:{'accuracy':float(np.asarray(mark).mean()),
           'delta_player_bootstrap_conditional_on_week':np.quantile(reps@(mark-raw0),[.025,.975]).tolist(),
           'different_pair_decisions':int(np.count_nonzero(mark-raw0)),
           'players_moved':sum(i in modes[m] for i in ids)}
        for m in modes if m!='current' for mark in [marks(m)]}}
groups={
  tag:{pos:simulate(rows,202615+i) for i,(pos,all0) in enumerate(sorted(results.items()))
       for rows in [[q for q in all0 if tag=='with_scoring_unit_snap' or q['snap_pct']>=.60]]
       if len(rows)>=9 and len(set(q['log_points'] for q in rows))>1}
  for tag in ('with_scoring_unit_snap','at_least_60pct_snaps')}
special=[]
for pid,key in named.items():
    r=summary[pid]
    bits={k:raw[pid][k] for k in weights if raw[pid].get(k,0)}
    special.append({**r,'scoring_components':bits,'receiving_targets':raw[pid].get('rec_tgt')})
snap_names=['games.csv','snaps.csv','ids.csv','sleeper15.json']
d={'scope':'W15 partial-week retrospective Short-horizon scored-performance check conditioned on playing time; not independent dynasty value or trade labels.',
   'observed_readout_utc':sys.argv[5],'reported_final':len(final),'scheduled':len(games),'complete_final_snaps':len(checked),
   'pending':[k for k in games if k not in checked],
   'source_sha256':{n:sha256((public/n).read_bytes()).hexdigest() for n in snap_names},
   'candidate_assertions':{'candidate_input_cutoff':man['week'],'current_reference':book['pinned_git_source']},
   'exact_current_quotes_with_snaps_and_box_rows':len(summary),'named_verified':special,'rank_diagnostics':groups}
print(json.dumps(d,indent=2))
