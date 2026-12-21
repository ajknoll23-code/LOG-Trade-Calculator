"""Actual historical LOG price snapshots vs out-of-time scoring, not exchange-price proof."""
import argparse,csv,datetime as dt,hashlib,json
from pathlib import Path
from collections import defaultdict
from zoneinfo import ZoneInfo
import numpy as np
from scipy.stats import rankdata
from sparse_offense_replay import cut_source, features,make_frame,rawfit,MODES,POSITIONS,load,TRAIN,VALID,CUTOFF,tm
WINDOWS=(5,8,11)
UTC=dt.timezone.utc
def table(p):
 with p.open() as f:return list(csv.DictReader(f))
def parse(ts):
 d=dt.datetime.fromisoformat(ts)
 if d.tzinfo is None:raise ValueError('capture lacks timezone')
 return d.astimezone(UTC)
def clock(p):
 g=defaultdict(list)
 for row in table(p):
  if row['season']!='2026' or row['game_type']!='REG':continue
  w=int(row['week'])
  if w<=CUTOFF:
   assert row['home_score'] and row['away_score']
  d=dt.datetime.fromisoformat(row['gameday']+'T'+row['gametime']).replace(tzinfo=ZoneInfo('America/New_York'))
  g[w].append(d.astimezone(UTC))
 return {w:(min(t),max(t)+dt.timedelta(hours=4)) for w,t in g.items()}
def agree(s,t):
 a,b=np.triu_indices(len(s),1)
 m=np.sign(np.round(t[a]-t[b],8))
 if not (m!=0).any():return None
 n=np.sign(s[a]-s[b])
 return round(float(np.where(n==m,1,np.where(n==0,.5,0))[m!=0].mean()),5)
def variants(g,model):
 fv=np.array([x['fv'] for x in g]); f=model(g)
 v=rankdata(fv);target=rankdata(f)
 rate={k:np.argsort(weights*v+(1-weights)*target,kind='stable')
       for k,weights in [('twentyfive_pct',.75),('half',.50)]}
 out={'baseline':fv,'football_only':f,'season_points_only':np.array([x['ppg_all_team'] for x in g])}
 for k,sort in rate.items():
  z=fv.copy();z[sort]=sorted(fv)
  assert sorted(z)==sorted(fv)
  out[k]=z
 return out
def main():
 p=argparse.ArgumentParser()
 for f in ('sources','repo','holdout','out'):p.add_argument(f,type=Path)
 a=p.parse_args();rs=a.repo/'research/fv-bulk-reprice-dec21'
 src=cut_source(a.sources,rs); train=make_frame(src); h=load(a.holdout)
 model={p:rawfit([x for x in train if x['year'] in (*TRAIN,VALID) and x['pos']==p], 'combined',
           h['results'][p]['frozen_ridge_alpha']['combined']) for p in POSITIONS}
 time=clock(a.sources/'games.csv')
 archives=[]
 for file in sorted((a.repo/'research/package-adjustment-v1/prospective/snapshots').glob('*_trade-evidence.json')):
  r=load(file)
  archives.append((parse(r['captured_at_utc']),file,r))
 current={r['sleeper_id']:r for r in table(rs/'ROLE_SNAP_CENSUS_W14.csv') if r['participation_receipt']=='exact_crosswalk_verified'}
 rev={v[0]:p for p,v in src[2].items()}
 m=[]
 for w in WINDOWS:
  assert all(t<=CUTOFF for t in range(w+1,w+4))
  opts=[(d,f,r) for d,f,r in archives if time[w][1]<=d<time[w+1][0]]
  if not opts:
   m.append({'week':w,'status':'no exact archived price window'})
   continue
  at,file,r=max(opts,key=lambda x:x[0])
  seen={};dup=set(); ownership_receipt=defaultdict(set)
  for team in r['rosters'].values():
   for player in team['players']:
    key=player.get('key'); identity=str(player.get('player_id') or '')
    if key and identity.isdigit():ownership_receipt[key].add(identity)
  for k,v in r['fundamental_values'].items():
   i=str(v.get('sleeper_id') or '')
   tag=ownership_receipt[k]
   if i and tag and tag!={i}:continue
   if not i and len(tag)==1:i=next(iter(tag))
   n=current.get(i)
   if i in seen:dup.add(i)
   if n and n['key']==k and n['pos']==v['pos'] and v['pos'] in POSITIONS:
    seen[i]=(k,v)
  g=defaultdict(list)
  for i,(k,v) in sorted(seen.items()):
   if i in dup or i not in rev or i in src[5][2026]:continue
   f=features(2026,rev[i],v['pos'],w,src)
   if not f:continue
   raw=src[4][2026].get(i,{})
   s=sum(raw[j][1] for j in range(w+1,w+4) if j in raw)
   assert f['id']==i
   g[v['pos']].append(f|{'fv':int(v['fv']),'next3_LOG_points':s,'next3_observed_game_rows':sum(j in raw for j in range(w+1,w+4))})
  o={'week':w,'capture':file.name,'archive_time_utc':at.isoformat(),'sha256':hashlib.sha256(file.read_bytes()).hexdigest(),'positions':{}}
  for pos,z in sorted(g.items()):
   if len(z)<4:continue
   rates=variants(z,model[pos])
   all_y=np.array([x['next3_LOG_points'] for x in z]); oe=np.array([x['next3_observed_game_rows']>0 for x in z])
   o['positions'][pos]={'n_players':len(z),'n_with_explicit_future_row':int(oe.sum()),'horizon':f'completed W{w+1}–W{w+3}',
    'pair_order':{k:agree(v,all_y) for k,v in rates.items()},
    'observed_future_only_pair_order':{k:agree(v[oe],all_y[oe]) if oe.sum()>=4 else None for k,v in rates.items()},
    'quotes_changed':{k:int(np.sum(v!=rates['baseline'])) for k,v in rates.items() if k in ('twentyfive_pct','half')}}
  m.append(o)
 a.out.write_text(json.dumps({'status':'research_only_not_trade_price_validation','windows':m},indent=2)+'\n')
 for e in m:print(e)
if __name__=='__main__':main()
