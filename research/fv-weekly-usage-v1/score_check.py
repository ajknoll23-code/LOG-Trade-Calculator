"""Check nflverse mapped points against official LOG starter and bench score receipts."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from backtest import score, TEAM_MAP, SCORE, POS

def identity(root):
    pair=pd.read_csv(root/'identity.csv',dtype=str)[['sleeper_id','gsis_id','pfr_id']].dropna().drop_duplicates()
    pair=pair[~pair.sleeper_id.duplicated(False)&~pair.gsis_id.duplicated(False)]
    idrows=pd.read_csv(root/'players.csv',dtype=str,usecols=['gsis_id','pfr_id']).dropna().drop_duplicates()
    idrows=idrows[~idrows.gsis_id.duplicated(False)&~idrows.pfr_id.duplicated(False)]
    return pair.merge(idrows,how='inner',on=['gsis_id','pfr_id'],validate='one_to_one')

def comparisons(root,receipt_dir):
    weights=json.loads((root/'scoring.json').read_text())['scoring_settings']
    d=pd.read_csv(root/'unified'/'stats-2026.csv',low_memory=False)
    d=d[d.season.eq(2026)&d.season_type.eq('REG')&d.week.between(7,14)&d.position_group.isin(POS)].copy()
    d=d[d.player_id.notna()]
    assert not d.duplicated(['player_id','week']).any()
    d['team']=d.team.replace(TEAM_MAP)
    g=pd.read_csv(root/'games.csv',low_memory=False)
    g=g[g.season.eq(2026)&g.game_type.eq('REG')&g.week.between(7,14)]
    clubs=pd.concat([g[['game_id','week',x]].rename(columns={x:'team'}) for x in ('home_team','away_team')])
    clubs['team']=clubs.team.replace(TEAM_MAP)
    assert len(d.merge(clubs,on=['game_id','team','week'],validate='many_to_one'))==len(d)
    d['mapped']=score(d.fillna({c:0 for c in set(SCORE)|{'def_punt_blocks','def_pat_blocks','def_fg_blocks'}}),weights)
    official=[]; coverage=Counter(); raw_rows=[]
    rawdir=root/'sleeper'
    for w in range(7,15):
        match=json.loads((receipt_dir/f'match-{w}.json').read_text())
        assert len(match)==12 and len({m['roster_id'] for m in match})==12
        seen=set()
        for m in match:
            starters=set(m['starters'])
            for i,pts in m['players_points'].items():
                assert i not in seen
                seen.add(i)
                if i.isdigit():official.append((int(w),i,float(pts),i in starters))
        path=rawdir/f'{w}.json'
        if path.exists():
            for r in json.loads(path.read_text()):
                st=r.get('stats',{})
                if not st or r.get('category')!='stat':continue
                assert str(r['season'])=='2026' and int(r['week'])==w
                row={'sleeper_id':str(r['player_id']),'week':w,'raw':sum(st.get(k,0)*v for k,v in weights.items()),'stat_categories':st}
                raw_rows.append(row)
    obs=pd.DataFrame(official,columns=['week','sleeper_id','official','starter'])
    linked=obs.merge(identity(root),how='inner',on='sleeper_id',validate='many_to_one')
    total=linked.merge(d,left_on=['gsis_id','week'],right_on=['player_id','week'],validate='one_to_one')
    total['err']=total.mapped-total.official
    total['abs_err']=total.err.abs()
    detail=total[['week','gsis_id','sleeper_id','starter','position_group','official','mapped','err','abs_err']].copy()
    if raw_rows:
        raw=pd.DataFrame(raw_rows)
        assert not raw.duplicated(['week','sleeper_id']).any()
        detail=detail.merge(raw,on=['week','sleeper_id'],how='left',validate='one_to_one')
        detail['raw_err']=detail.raw-detail.official
    out={}
    for name,frame in [('all',detail),*detail.groupby('position_group')]:
        out[name]=dict(n=len(frame),exact=int(frame.abs_err.le(.011).sum()),
            within_one=int(frame.abs_err.le(1.011).sum()),mae=float(frame.abs_err.mean()),
            severe=int(frame.abs_err.gt(3.011).sum()),bias=float(frame.err.mean()))
        if raw_rows:
            eligible=frame.raw_err.notna()
            out[name]['raw_comparable']=int(eligible.sum())
            out[name]['raw_exact']=int(frame.raw_err.abs().le(.011).sum())
    h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    return {'metrics':out,'total_official':len(obs),'exact_id_official':len(linked),'receipt_sha256':{
                str(w):h(receipt_dir/f'match-{w}.json') for w in range(7,15)}},detail

if __name__=='__main__':
    ap=ArgumentParser();ap.add_argument('data',type=Path);ap.add_argument('receipts',type=Path)
    ap.add_argument('--detail',type=Path);args=ap.parse_args()
    summary, rows=comparisons(args.data,args.receipts)
    if args.detail:rows.drop(columns=['stat_categories'],errors='ignore').to_csv(args.detail,index=False)
    print(json.dumps(summary,indent=2))
