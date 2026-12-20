#!/usr/bin/env python3
"""Fetch and verify public receipts without modifying the repository."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys

HERE=Path(__file__).resolve().parent
LEAGUE='https://api.sleeper.app/v1/league/1326679131051532288'

def source(name):
    if name=='league.json':
        return LEAGUE
    if m:=re.fullmatch(r'week-(\d{4})\.csv\.gz',name):
        return f'https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_{m[1]}.csv.gz'
    if m:=re.fullmatch(r'sleeper-w(\d{1,2})\.json',name):
        return f'https://api.sleeper.com/stats/nfl/2026/{m[1]}?season_type=regular'
    if m:=re.fullmatch(r'log-w(\d{1,2})\.json',name):
        return LEAGUE+'/matchups/'+m[1]
    raise ValueError(name)

def main():
    assert len(sys.argv)==2,'Supply a scratch directory for receipts'
    root=Path(sys.argv[1])
    root.mkdir(parents=True,exist_ok=True)
    hashes=json.loads((HERE/'results.json').read_text())['input_sha256']

    def verify(name):
        p=root/name
        data=p.read_bytes() if p.exists() else subprocess.check_output(
            ['curl','-fLsS','--max-time','45','--retry','1',source(name)])
        if hashlib.sha256(data).hexdigest()!=hashes[name]:
            raise ValueError(f'{name} changed; obtain the original receipt for an exact replay')
        if not p.exists():
            p.write_bytes(data)
    with ThreadPoolExecutor(max_workers=6) as e:
        list(e.map(verify,hashes))
    print(f'Verified {len(hashes)} frozen public receipts')

if __name__=='__main__':
    main()
