"""Triage archived display-only market gap flags against independent production evidence."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd

def collect(casebook,tiers):
    records={}
    for r in casebook['rows']:
        k=str(r['id'])
        records[k]={'sleeper':k,'position':r['pos'],'live':r['log_fv'],'direction':r['direction'],
                    'player_archive':r['name'],'source':'percentile','injury_flag':r['injury_tag'],
                    'status_flag':r['roster_status']}
    for r in tiers['results']:
        k=str(r['id'])
        tags={t['direction'] for t in r['tests']}
        if len(tags)!=1:continue
        notion=tags.pop()
        if k in records:
            assert records[k]['live']==r['logFv'] and records[k]['position']==r['pos'] and records[k]['direction']==notion
            records[k]['source']='both'
        else:records[k]={'sleeper':k,'position':r['pos'],'live':r['logFv'],'direction':notion,
                         'player_archive':r['key'],'source':'tier','injury_flag':None,'status_flag':None}
    return pd.DataFrame(records.values())

def confirm(market,board,cases):
    m=market.merge(board,on='sleeper',how='left',validate='one_to_one')
    sizes=board.pos.value_counts()
    casegroup=cases.groupby('id').value_rank.agg(['min','max','count'])
    out=[]
    for r in m.itertuples():
        if pd.isna(r.id):
            out.append({'sleeper':r.sleeper,'player':r.player_archive,'position':r.position,'direction':r.direction,
                        'source':r.source,'status':'Unmatched'})
            continue
        assert int(r.live)==int(r.published_fv) and r.position==r.pos
        n=int(sizes.loc[r.pos]);s=int(r.published_fv_rank)
        z=casegroup.loc[r.id]
        assert z['count']==4
        threshold=max(5,math.ceil(.1*n))
        depth=int(r.current_games)
        gains=np.array([s-z['min'],s-z['max'],s-r.weekly_two_year_rank])
        if r.direction=='lower':gains=-gains
        if min(gains)>=threshold and depth>=8 and not r.owner_pin:status='Robust review'
        elif max(gains)<0:status='Opposite production evidence'
        elif min(gains)>0:status='Same direction; smaller or thinner'
        else:status='Mixed or injury/role-sensitive'
        out.append({'sleeper':r.sleeper,'player':r.player,'position':r.pos,'direction':r.direction,'source':r.source,
                    'status':status,'known_archive_injury_flag':r.injury_flag,'known_archive_roster_status':r.status_flag,
                    'panel':n,'current_fv':r.published_fv,'current_rank':s,'weekly_rank':r.weekly_two_year_rank,
                    'model_rank':r.two_stage_two_year_rank,'minimum_forecast_rank':int(z['min']),
                    'maximum_forecast_rank':int(z['max']),'w14_unit_games':depth,'min_directional_rank_gap':int(min(gains))})
    return pd.DataFrame(out)

def main():
    p=argparse.ArgumentParser()
    for name in ('casebook','tiers','board','cases'):
        p.add_argument(name,type=Path)
    p.add_argument('--out',type=Path,default=Path('market-triage.csv'))
    a=p.parse_args()
    cat=collect(json.loads(a.casebook.read_text()),json.loads(a.tiers.read_text()))
    b=pd.read_csv(a.board,dtype={'sleeper':str})
    c=pd.read_csv(a.cases)
    z=confirm(cat,b,c)
    z.sort_values(['status','position','player']).to_csv(a.out,index=False)
    print(z.status.value_counts().to_string())
    print(z[z.status.eq('Robust review')][['player','position','direction','current_rank','model_rank','minimum_forecast_rank','maximum_forecast_rank']].to_string(index=False))
if __name__=='__main__':main()
