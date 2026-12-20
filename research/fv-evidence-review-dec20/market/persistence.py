"""Review-only, dated single-provider persistence for the present dual-market flags."""
import json, datetime as D,collections as C, glob, math,statistics as S,sys,bisect
from pathlib import Path
root=Path(sys.argv[1]);input=Path(sys.argv[2]); J=lambda p:json.loads(p.read_text())
H=root/'research/model-history'
now=J(input/'proposal-stress-initial.json')
pos=('QB','RB','WR','TE')
snapshots=[(D.datetime.fromisoformat(x['captured_at_utc']),p.name,x['model']['calculator_values']) for p in (H/'snapshots').glob('*.json') for x in [J(p)]]
keys=C.defaultdict(set)
for wk in J(H/'outcomes/2026.json')['weeks'].values():
 for r in wk['players']:
  for k in r['model_keys']:keys[k].add(r['sleeper_id'])
def rank(m):
 a=sorted(m.values());return {k:100*(bisect.bisect_left(a,v)+bisect.bisect_right(a,v)-1)/(2*(len(a)-1)) for k,v in m.items()}
captures=[x for x in sorted(input.glob('sg-*.json')) if x.stem[3:] in {'2026-10-28','2026-11-11','2026-11-18','2026-11-24','2026-12-02','2026-12-09','2026-12-16','2026-12-17','2026-12-18'}]
gaps=C.defaultdict(list);dates=[]
for f in captures:
 x=J(f);d=f.stem[3:];assert x['asOf'][:10]==d and x['total']==len(x['rankings'])
 deadline=D.datetime.fromisoformat(d+'T00:00:00+00:00')
 stamp,source,model=max([z for z in snapshots if z[0]<deadline],default=(None,None,None),key=lambda z:z[0])
 if not stamp or deadline-stamp>D.timedelta(days=7):continue
 ext={}
 for y in x['rankings']:
  i=y.get('id');k=y.get('position')
  if i and k in pos and sum(z.get('id')==i for z in x['rankings'])==1 and math.isfinite(y['value']):
   ext[i]=(k,y['value'])
 eligible=C.defaultdict(dict)
 dup=set()
 for k,y in model.items():
  if len(keys[k])!=1:continue
  i=next(iter(keys[k]))
  if i in ext and y['pos']==ext[i][0] and y['value']>0:
   if i in eligible[y['pos']]:dup.add((y['pos'],i))
   eligible[y['pos']][i]=(y['value'],ext[i][1])
 for p,i in dup:eligible[p].pop(i,None)
 dates.append({'source_day':d,'log_capture':stamp.isoformat(),'log_snapshot':source,'matching_n':{p:len(r) for p,r in eligible.items()}})
 for p,z in eligible.items():
  if len(z)<15:continue
  b=rank({i:v[0] for i,v in z.items()});a=rank({i:v[1] for i,v in z.items()})
  for i in z:gaps[i].append((d,round(b[i]-a[i],4)))
rows=[]
for r in now['rows']:
 if not r['flag']:continue
 i=r['id']; direction=1 if r['marketGap']>0 else -1
 gh=gaps[i]
 stable=direction is not None and len(gh)>=4 and all(v*direction>0 for _,v in gh)
 strong=stable and sum(v*direction>=25 for _,v in gh)>=3
 rows.append({'name':r['name'],'id':i,'pos':r['pos'],'direction':direction,'historical_days':len(gh),'stable_direction':stable,'persistent_large':strong,
              'hist_median':round(S.median(v for _,v in gh),2) if gh else None,'observations':gh})
print(json.dumps({'dates':dates,'current_dual_flags':len(rows),'same_sign_all_4plus':sum(x['stable_direction'] for x in rows),'persistent_large':sum(x['persistent_large'] for x in rows),**({'rows':rows} if '--private-detail' in sys.argv[3:] else {})},indent=2))
