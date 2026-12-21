import gzip,json,subprocess,sys,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
d=Path(sys.argv[1]);d.mkdir(exist_ok=True,parents=True);(d/'raw').mkdir(exist_ok=True)
base='https://github.com/nflverse/nflverse-data/releases/download'
jobs=[('games.csv','https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv'),
 ('identity.csv','https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv')]
for y in range(2018,2027):
 jobs += [(f'snap-{y}.csv',f'{base}/snap_counts/snap_counts_{y}.csv')]
 jobs += [(f'raw/{y}-{w}.json.gz',f'https://api.sleeper.com/stats/nfl/{y}/{w}?season_type=regular') for w in range(1,(14 if y==2026 else 17 if y<=2020 else 18)+1)]
def get(x):
 name,url=x; p=d/name
 if p.exists() and p.stat().st_size>256:return
 for i in range(4):
  try:
   v=subprocess.check_output(['curl','-fsSL','--compressed','--connect-timeout','6','--max-time','24',url])
   if name.endswith('.gz'):
    assert len(json.loads(v))>400;v=gzip.compress(v,mtime=0)
   else: assert v.count(b'\n')>100
   q=p.with_suffix(p.suffix+'.part');q.write_bytes(v);q.replace(p);return
  except Exception:
   if i==3:raise
   time.sleep(1+i)
with ThreadPoolExecutor(max_workers=14) as ex:
 for i,_ in enumerate(ex.map(get,jobs),1):
  if i%15==0:print(i,'/',len(jobs),flush=True)
