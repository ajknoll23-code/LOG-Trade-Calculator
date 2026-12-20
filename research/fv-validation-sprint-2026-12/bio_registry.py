#!/usr/bin/env python3
"""Public archival identity bridge: full name AND exact DOB, no fuzzy matches."""
import argparse
import csv
from collections import defaultdict
import json
from pathlib import Path
import re

def build(path):
    out=defaultdict(set)
    with path.open() as f:
        for r in csv.DictReader(f):
            if not re.fullmatch(r'00-[0-9]{7}',r['gsis_id']) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',r['birth_date']):
                continue
            names={r['display_name'],r['football_name'],r['first_name']+' '+r['last_name']}
            for n in names:
                if not n.strip():continue
                name= re.sub(r'\s+(jr|sr|ii|iii|iv)\.?$','',n.lower().strip())
                key=re.sub('[^a-z0-9]','',name)+'|'+r['birth_date']
                out[key].add(r['gsis_id'])
    return {key:sorted(ids) for key,ids in sorted(out.items())}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--players',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.write_text(json.dumps(build(a.players),sort_keys=True)+'\n')
