#!/usr/bin/env python3
"""Verify pinned inputs, run exact independent replays, never touch production."""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def ensure(folder,download):
    folder.mkdir(parents=True,exist_ok=True)
    spec=json.loads((HERE/'receipts.json').read_text())
    for relative,h in spec['repo_sha256'].items():
        if digest(ROOT/relative)!=h:
            raise RuntimeError(f'Repo baseline changed: {relative}')

    def one(item):
        name,record=item
        p=folder/name
        if not p.exists() and download:
            data=subprocess.check_output(['curl','-fLsS','--max-time','55','--retry','1',record['source']])
            if hashlib.sha256(data).hexdigest()==record['sha256']:
                p.write_bytes(data)
        if not p.exists() or digest(p)!=record['sha256']:
            raise RuntimeError(f'Public source missing or changed: {name}')
    with ThreadPoolExecutor(max_workers=6) as e:
        list(e.map(one,spec['sources'].items()))
    m=folder/'market-manifest.json'
    if not m.exists():
        shutil.copy(HERE/'market-manifest.json',m)
    assert m.read_bytes()==(HERE/'market-manifest.json').read_bytes()
    print(f'Verified {len(spec["sources"])} public receipts and {len(spec["repo_sha256"])} baseline files',flush=True)

def replay(receipts):
    cache=str(ROOT/'data/players_cache.json')
    with tempfile.TemporaryDirectory(prefix='fv-sprint-recheck-') as tmp:
        t=Path(tmp)
        command=lambda program,args,runner=sys.executable:subprocess.check_call(
            [runner,str(HERE/program),*map(str,args)],cwd=ROOT,
            stdout=subprocess.DEVNULL)
        def replay(program,artifact,args,runner=sys.executable,custom=False):
            out=t/artifact
            argv=[*args,out] if custom else [*args,'--out',out]
            command(program,argv,runner)
            if out.read_bytes()!=(HERE/artifact).read_bytes():
                raise RuntimeError(f'Nonidentical replay: {artifact}')
            print(artifact+' verified byte for byte',flush=True)
        subprocess.check_call([sys.executable,str(HERE/'test_sprint.py')],cwd=ROOT)
        replay('intervals.py','interval-results.json',['--inputs',receipts])
        replay('long_horizon.py','long-horizon-results.json',
               ['--weekly-data',receipts,'--receipts',receipts,'--index',ROOT/'index.html'])
        for tag,opt in [('','1'),('-quarter','.25')]:
            x=t/f'position-impact{tag}.json'
            command('position-impact.cjs',[x,'2026-12-20',opt],'node')
            replay('position-replay.py',f'position{tag}-results.json',['--impact',x])
        replay('rookie.py','rookie-results.json',['--weekly',receipts,'--receipts',receipts])
        replay('workload.py','workload-results.json',['--weekly',receipts,'--receipts',receipts])
        replay('trade_coverage.py','trade-coverage-results.json',[])
        ext=['--weekly',receipts,'--receipts',receipts]
        replay('age_robustness.py','age-robustness-results.json',['--history',HERE/'long-horizon-results.json',*ext])
        replay('wr-shadow.cjs','wr-shadow-results.json',[HERE/'long-horizon-results.json'],'node',True)
        replay('production_shortlist.py','production-shortlist-results.json',[])
        replay('quote_drift.py','quote-drift-results.json',[])
        replay('market_signal.py','market-results.json',['--receipts',receipts])
        flags=['--snap-receipts',receipts,'--sleeper-annual',receipts,'--sleeper-audit',receipts,'--cache',cache]
        replay('idp_splash.py','idp-splash-results.json',flags)
        replay('idp_robustness.py','idp-robustness-results.json',flags+['--primary-results',HERE/'idp-splash-results.json'])
        replay('idp_tail_check.py','idp-tail-results.json',['--snap',receipts,'--annual',receipts,'--raw',receipts,
            '--cache',cache,'--results',HERE/'idp-splash-results.json'])
        replay('idp_rank_check.py','idp-rank-results.json',['--snap',receipts,'--annual',receipts,'--raw',receipts,
            '--cache',cache,'--results',HERE/'idp-splash-results.json'])
        replay('idp_role_check.py','idp-role-results.json',['--snap',receipts,'--annual',receipts,'--raw',receipts,
            '--cache',cache,'--results',HERE/'idp-splash-results.json'])
        replay('idp_pure_prior_check.py','idp-pure-prior-results.json',['--snap',receipts,'--annual',receipts,'--raw',receipts,
            '--cache',cache,'--results',HERE/'idp-splash-results.json'])
        freeze=json.loads((HERE/'idp-forward-freeze.json').read_text())
        replay('freeze_idp.py','idp-forward-freeze.json',['--snap-data',receipts,'--raw-data',receipts,
               '--cache',cache,'--study',HERE/'idp-splash-results.json','--capture',freeze['as_of_utc']])
        bio=t/'bio-validation.json'
        command('bio_registry.py',['--players',receipts/'players.csv','--out',bio])
        replay('idp_quote_coverage.cjs','idp-quote-coverage-results.json',
               [HERE/'idp-forward-freeze.json',bio],'node',True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--receipts',type=Path,required=True)
    p.add_argument('--download-missing',action='store_true')
    a=p.parse_args()
    ensure(a.receipts,a.download_missing)
    replay(a.receipts)
