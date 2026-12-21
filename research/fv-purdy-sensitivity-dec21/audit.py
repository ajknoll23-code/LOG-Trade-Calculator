"""Purdy price sensitivity: exact LOG scoring and observed majority-snap QB work."""
from collections import defaultdict
from csv import DictReader
import json
from statistics import mean,median
from pathlib import Path
import sys

IDS={'brock purdy':'8183','joe burrow':'6770','dak prescott':'3294','bo nix':'11563'}
ALIASES={'LA':'LAR','WSH':'WAS','JAC':'JAX'}
NAMES={v:k for k,v in IDS.items()}
team=lambda t:ALIASES.get(t,t)
def load(root):
    scoring=json.loads((root/'league.json').read_text())['scoring_settings']
    schedule={}
    for g in DictReader((root/'games.csv').open()):
        season=int(g['season'])
        if g['game_type']!='REG' or season not in (2024,2025,2026):continue
        a,b=team(g['away_team']),team(g['home_team'])
        for club,opp in ((a,b),(b,a)):schedule[season,int(g['week']),club]=opp,g['gameday']
    stats=defaultdict(lambda:defaultdict(dict))
    for y in (2024,2025,2026):
        folder=root/(f'y{y}' if y<2026 else 'weekly')
        pairs=set()
        for w in range(1,19 if y<2026 else 16):
            for r in json.loads((folder/f'{w}.json').read_text()):
                if str(r.get('season'))!=str(y) or r.get('week')!=w or r.get('category')!='stat' or r.get('season_type')!='regular':continue
                player=r.get('player',{})
                if not ('QB' in (player.get('fantasy_positions') or []) or player.get('position')=='QB'):continue
                id=r.get('player_id')
                if not id or schedule.get((y,w,team(r.get('team'))))!=(team(r.get('opponent')),r.get('date')):continue
                if not r.get('game_id') or (w,id) in pairs:raise ValueError(f'Duplicate or unknown game: {y} {w} {id}')
                pairs.add((w,id))
                s=r.get('stats',{}); off=s.get('off_snp'); all_=s.get('tm_off_snp')
                if not (isinstance(off,(int,float)) and isinstance(all_,(int,float)) and 0<off<=all_ and off/all_>=.55):continue
                points=sum(s.get(k,0)*weight for k,weight in scoring.items())
                discount=.5*sum(s.get(k,0)*scoring.get(k,0.) for k in ('rush_td','rec_td','fum_rec_td','ret_td'))
                stats[y][id][w]=(points,points-discount)
    return dict(stats)
def report(stats,year,start,end,min_games):
    rows=[]
    for id,season in stats[year].items():
        x=[v[0] for w,v in season.items() if start<=w<=end]
        if len(x)>=min_games:rows.append((id,x))
    ranks=lambda scoring:sorted(rows,key=lambda x:(-scoring(x[1]),x[0]))
    raw=ranks(mean)
    trim=ranks(lambda x:mean(sorted(x)[:-2]))
    def result(id):
        if id not in {id_ for id_,r in rows}:return None
        x=next(x for id_,x in rows if id_==id)
        return {'active_games':len(x),'ppg':round(mean(x),3),'rank':1+min(i for i,(k,v) in enumerate(raw) if k==id),
                'trimmed_ppg':round(mean(sorted(x)[:-2]),3),'trimmed_rank':1+min(i for i,(k,v) in enumerate(trim) if k==id)}
    return {'n':len(rows),'players':{name:result(id) for name,id in IDS.items()},
            'qb13_18_ppg':round(median(mean(r) for id,r in raw[12:18]),3),
            'qb19_24_ppg':round(median(mean(r) for id,r in raw[18:24]),3)}

def sensitivity(stats, summaries):
    out={}
    for n,i in IDS.items():
        old={'brock purdy':.6856356563, 'joe burrow':.65,'dak prescott':.7677147946,'bo nix':.7470451366}[n]
        current=[p for w,p in stats[2026][i].items() if w<=14]; prior=list(stats[2025].get(i,{}).values())
        q=sorted(s[1] for s in current)[:-2]
        prior_retain=min(4,len(prior))
        stressed=(sum(q)+(mean(s[1] for s in prior)*prior_retain if prior_retain else 0))/(len(q)+prior_retain)
        upper=sorted(s[0] for s in current)[2:]
        adverse_to_down=(sum(upper)+(mean(s[0] for s in prior)*prior_retain if prior_retain else 0))/(len(upper)+prior_retain)
        a=summaries['2026_W1_14']; normal=mean(p[0] for p in current)
        targets={}
        for label in ('qb13_18_ppg','qb19_24_ppg'):
            denominator=a[label]
            convert=lambda p,d:min(1.55,max(.15,-.10+.75*(p/d)))
            more_prior=min(6,len(prior))
            tail=sorted(s[1] for s in current)[:-3]
            heavier=(sum(tail)+(mean(s[1] for s in prior)*more_prior if more_prior else 0))/(len(tail)+more_prior)
            adverse=convert(stressed,1.1*denominator)
            targets[label]={
                'plain_raw_target_gap':round(convert(normal,denominator)-old,4),
                'adverse_raw_target_gap':round(adverse-old,4),
                'heavier_stress_raw_target_gap':round(convert(heavier,1.15*denominator)-old,4),
                'stress_opposing_a_downward_move_gap':round(convert(adverse_to_down,.9*denominator)-old,4),
                'illustrative_one_third_retention_delta_in_pre_age_qb_fv': round(7150*(adverse-old)/3),
            }
        out[n]={'incumbent_raw':old,'adverse_score':round(stressed,2),'prior_season_weight':prior_retain,'target_gaps':targets}
    return out
if __name__=='__main__':
    data=load(Path(sys.argv[1]))
    blocks={f'{y}_FULL':report(data,y,1,18,8) for y in (2024,2025)}
    for a,b,m in ((1,7,4),(8,14,4),(1,14,8)):blocks[f'2026_W{a}_{b}']=report(data,2026,a,b,m)
    print(json.dumps({'blocks':blocks,'direction_only_sensitivity':sensitivity(data,blocks)},indent=2))
