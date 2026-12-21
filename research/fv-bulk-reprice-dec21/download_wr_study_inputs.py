"""Acquire public source fixtures to a new research data directory, not deployment inputs."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gzip,json,shutil,subprocess,time

def main():
    p=ArgumentParser()
    p.add_argument('dest',type=Path)
    p.add_argument('--current-cut',type=int,default=14,choices=range(4,19))
    p.add_argument('--workers',type=int,default=12,choices=range(1,21))
    a=p.parse_args()
    root=a.dest.resolve()
    root.mkdir(exist_ok=True,parents=True)
    for folder in ('raw','unified'):(root/folder).mkdir(exist_ok=True)
    here=Path(__file__).resolve().parent
    shutil.copyfile(here.parent/'player-role-v2/player_role_v2_b41c_league_scoring_snapshot.json',root/'scoring.json')
    base='https://github.com/nflverse/nflverse-data/releases/download'
    jobs=[('games.csv','https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv',True),
          ('players.csv',f'{base}/players/players.csv',True),
          ('identity.csv','https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv',True)]
    for y in range(2013,2027):
        jobs += [(f'unified/stats-{y}.csv',f'{base}/stats_player/stats_player_week_{y}.csv',y==2026),
                 (f'snap-{y}.csv',f'{base}/snap_counts/snap_counts_{y}.csv',y==2026)]
        n=a.current_cut if y==2026 else 17 if y<=2020 else 18
        jobs += [(f'raw/{y}-{w}.json.gz',f'https://api.sleeper.com/stats/nfl/{y}/{w}?season_type=regular',y==2026 and w==n)
                 for w in range(1,n+1)]
    def fetch(job):
        name,url,fresh=job
        target=root/name
        if not fresh and target.exists() and target.stat().st_size>100:return
        for i in range(4):
            try:
                d=subprocess.check_output(['curl','-fsSL','--compressed','--connect-timeout','8','--max-time','40',url])
                if name.endswith('.gz'):
                    v=json.loads(d)
                    assert isinstance(v,list) and len(v)>400
                    d=gzip.compress(d,1,mtime=0)
                else:
                    assert d.count(b'\n')>100 and b'<html' not in d[:100].lower()
                part=target.with_suffix(target.suffix+'.part')
                part.write_bytes(d)
                part.replace(target)
                return
            except (ValueError,AssertionError,subprocess.CalledProcessError) as exc:
                if i==3:raise RuntimeError('Could not load complete research source '+name) from exc
                time.sleep(1+i)
    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for j,_ in enumerate(pool.map(fetch,jobs),1):
            if j%30==0:print(f'Checked {j} of {len(jobs)} public source files',flush=True)
    print(f'Checked all {len(jobs)} public source files. Run game and identity joins before using.')
if __name__=='__main__':main()
