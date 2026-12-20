#!/usr/bin/env python3
"""Fetch public historical receipts to a scratch directory; enforce recorded SHA-256."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

HERE=Path(__file__).resolve().parent
ARCHIVE='https://raw.githubusercontent.com/ajknoll23-code/LOG-Trade-Calculator/'
SLEEPER='https://api.sleeper.app/v1/league/1326679131051532288'
SLUGS={'sleeper_2026_raw_weekly.json':'scripts/artifacts/generated/sleeper_2026_raw_weekly.json',
       'sleeper_2026_projections.json':'scripts/sleeper_2026_projections.json',
       'league_rosters.json':'data/league_rosters.json'}

def download(folder, refresh=False):
    folder.mkdir(parents=True,exist_ok=True)
    pinned=json.loads((HERE/'historical-manifest.json').read_text())
    expected=json.loads((HERE/'results.json').read_text())['input_sha256']
    urls={'league.json':SLEEPER,'games.csv':'https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv'}
    for w,s in pinned.items():
        urls |= {w+'-'+f:ARCHIVE+s['roster_commit' if f=='league_rosters.json' else 'projection_commit']+'/'+path
                 for f,path in SLUGS.items()}
        urls |= {f'match-{w}.json':SLEEPER+'/matchups/'+w, f'tx-{w}.json':SLEEPER+'/transactions/'+w,
                 f'stats-{w}.json':'https://api.sleeper.com/stats/nfl/2026/'+w+'?season_type=regular'}
    def one(f):
        out=folder/f
        if out.exists():
            data=out.read_bytes()
        else:
            with urlopen(urls[f],timeout=45) as r:
                data=r.read()
        ok=hashlib.sha256(data).hexdigest()==expected[f]
        if not ok and (not refresh or f.split('-',1)[-1] in SLUGS):
            raise RuntimeError(f'{f} does not match frozen receipt. Use a saved receipt, '
                               'or explicitly run a corrected-data replay in a new output directory.')
        out.write_bytes(data)
        return f,ok
    public=[f for f in expected if not f.startswith('snapshot/')]
    with ThreadPoolExecutor(max_workers=8) as p:
        for f,ok in p.map(one,public):
            if not ok: print('REFRESHED NONIDENTICAL RECEIPT',f)
    print(f'Checked {len(public)} public receipts; no repository writes')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('--allow-refreshed-outcomes',action='store_true',
                   help='Accept newer public data only for an explicitly labeled new replay')
    a=p.parse_args()
    download(a.directory,a.allow_refreshed_outcomes)
