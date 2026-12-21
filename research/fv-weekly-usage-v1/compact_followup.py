"""Aggregate second-pass diagnostics with no raw private roster or price stress inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import pandas as pd

def main():
    ap=argparse.ArgumentParser();ap.add_argument('folder',type=Path,default=Path('.'),nargs='?');a=ap.parse_args();d=a.folder
    results={}
    trial={
      'paired-order-receipt.json':['sample','pos'],
      'nonlinear-receipt.json':['slice','pos'],
      'starter-surplus-receipt.json':['pos','starter_pool'],
      'two-clocks-receipt.json':['pos'],
      'four-season-receipt.json':['scope','pos'],
      'sequential-receipt.json':['type','pos'],
      'identity-holdout-receipt.json':['sample','pos'],
    }
    for name,groups in trial.items():
        p=d/name
        if not p.exists():continue
        blob=json.loads(p.read_text())
        t=pd.DataFrame(blob['data'] if isinstance(blob,dict) else blob)
        if 'n_pairs' in t:t['pairs']=t.n_pairs
        s=t.groupby(groups).mean(numeric_only=True).drop(columns=['year','week','origin'],errors='ignore').reset_index()
        if 'pairs' in t:s['pairs']=t.groupby(groups).pairs.sum().values
        results[name]={'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'aggregates':json.loads(s.to_json(orient='records'))}
        if isinstance(blob,dict):
            results[name]['floor_distributions']=blob['floor_distributions']
    file=d/'followup-summary.json'
    file.write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':main()
