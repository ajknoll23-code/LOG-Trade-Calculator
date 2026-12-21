#!/usr/bin/env python3
"""Build the display-only, intentionally minimal, Week 14 participation fixture."""
import csv
import hashlib
import io
import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

revision = '7f58412ab629b725e863f7f96512e93b9f5894c1'
source_blob = '7ba7d63aa57ac96c53df5cf1fb50ccd8a63b81f4'

def scale(value):
    return int((Decimal(value)*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP)) if value else None

def main(source, output):
    blob = Path(source).read_bytes()
    if hashlib.sha1(f'blob {len(blob)}\0'.encode()+blob).hexdigest() != source_blob:
        raise ValueError('Use the exact review-only Week 14 census blob')
    rows=[]
    for p in csv.DictReader(io.StringIO(blob.decode('utf-8'))):
        if p['participation_receipt']!='exact_crosswalk_verified' or not int(p['n_2026_observed_game_rows'] or 0):
            continue
        rows.append([p['sleeper_id'],p['pos'],int(p['n_2026_games_with_unit_snaps']),int(p['n_2026_observed_game_rows']),
            scale(p['mean_pct_active_games']),scale(p['recent3_active_pct']),
            int(p['observed_unit_usage']=='sustained_high_participation'),int(p['latest_observed_week']),scale(p['pts_per_active_game'])])
    if len(rows)!=617 or len({p[0] for p in rows})!=617:
        raise ValueError('The display payload needs exactly 617 verified one-to-one receipts')
    packet={'schema_version':1,'season':2026,'through_week':14,'purpose':'observed_usage_display_only','source_revision':revision,'rows':sorted(rows)}
    Path(output).write_text(json.dumps(packet,separators=(',',':'))+'\n',encoding='utf-8')

if __name__=='__main__':
    main(*sys.argv[1:])
