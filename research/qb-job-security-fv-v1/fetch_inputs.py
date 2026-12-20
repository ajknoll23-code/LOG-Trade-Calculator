#!/usr/bin/env python3
"""Download reproducible public receipts to scratch; check expected SHA-256."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import re
import subprocess
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
SLEEPER='https://api.sleeper.com/stats/nfl/'
LEAGUE='https://api.sleeper.app/v1/league/1326679131051532288'

def source(name):
    if name=='games.csv':
        return 'https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv'
    if name=='league.json':
        return LEAGUE
    if match:=re.fullmatch(r'week-(\d{4})\.csv\.gz',name):
        return f'https://github.com/nflverse/nflverse-data/releases/download/stats_player/stats_player_week_{match[1]}.csv.gz'
    if match:=re.fullmatch(r'gs-(\d{4})-(\d{1,2})\.json',name):
        return f'{SLEEPER}{match[1]}/{match[2]}?season_type=regular'
    if match:=re.fullmatch(r'sleeper-w(\d{1,2})\.json',name):
        return f'{SLEEPER}2026/{match[1]}?season_type=regular'
    if match:=re.fullmatch(r'log-w(\d{1,2})\.json',name):
        return LEAGUE+'/matchups/'+match[1]
    raise ValueError(name)

def main():
    assert len(sys.argv)==2, 'Supply a receipt directory'
    folder=Path(sys.argv[1]); folder.mkdir(parents=True,exist_ok=True)
    expected=json.loads((HERE/'results.json').read_text())['input_sha256']
    def one(name):
        p=folder/name
        if p.exists():
            data=p.read_bytes()
        else:
            data=subprocess.check_output(['curl','-fLsS','--max-time','50','--retry','1',source(name)])
        if hashlib.sha256(data).hexdigest()!=expected[name]:
            raise ValueError(f'{name}: source changed since the study. Do not overwrite the frozen result.')
        if not p.exists():
            p.write_bytes(data)
    targets=[k for k in expected if k!='players_cache.json']
    with ThreadPoolExecutor(max_workers=8) as p:
        list(p.map(one,targets))
    print(f'Verified {len(targets)} public receipts')
if __name__=='__main__':
    main()
