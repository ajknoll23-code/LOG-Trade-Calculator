"""Point-in-time year-two production comparison; no production valuation effect.

Usage: python evaluate.py /path/to/nflverse-csvs [log|half]
Uses only historical regular-season stats, and exact GSIS NFL draft IDs.
"""
from collections import Counter, defaultdict
from csv import DictReader
import json
from math import expm1, log1p, log2
from pathlib import Path
import random
from statistics import mean, pstdev
import sys

TRAIN = range(2014, 2018)
TEST = range(2019, 2025)
POS = ('RB','WR','TE')
# Definitions fixed before reading test outputs. Same fixed ridge penalty across variants.
FEATURES = {
    'points': ('first_points',),
    'points_per_game': ('first_points','ppg','games'),
    'opportunity': ('first_points','games','work'),
    'draft': ('capital',),
    'opportunity_plus_draft': ('first_points','games','work','capital'),
    'draft_as_sparse_prior': ('first_points','games','work','sparse_capital'),
}

def read(path, mode):
    data, weeks = {},{}
    for y in range(2014,2026):
        data[y] = d = defaultdict(lambda: [0.,0,0.])
        weeks[y] = set()
        pairs = set()
        for r in DictReader((path/f'{y}.csv').open()):
            if r['season_type'] != 'REG' or not r['player_id']:
                continue
            id, w = r['player_id'], int(r['week'])
            if (id,w) in pairs:
                raise ValueError(f'Duplicate exact player-week: {y} {id} {w}')
            pairs.add((id,w))
            weeks[y].add(w)
            if r['position'] not in POS:
                continue
            g = lambda k: float(r.get(k) or 0)
            if mode == 'half':
                points = (g('fantasy_points')+g('fantasy_points_ppr'))/2
            else:
                # Match the prior research proxy: yardage bonuses are tiered, not stacked.
                def bonus(n):
                    return 3 if n>=200 else 2 if n>=100 else 0
                pts_yards=.1*(g('rushing_yards')+g('receiving_yards'))
                pts_td=6*(g('rushing_tds')+g('receiving_tds')+g('special_teams_tds'))
                penalty=-2*(g('reception_fumbles_lost')+g('rushing_fumbles_lost'))
                pts_two=2*(g('rushing_2pt_conversions')+g('receiving_2pt_conversions'))
                points=.5*g('receptions')+.2*g('carries')+pts_yards+pts_td+penalty+pts_two+bonus(g('rushing_yards'))+bonus(g('receiving_yards'))
            row=d[id]
            row[0]+=points
            row[1]+=1
            row[2]+=g('carries')+g('targets')
        assert weeks[y] == set(range(1,19 if y>=2021 else 18)),(y,weeks[y])
    drafted=[]; counts=Counter(); used=set()
    for r in DictReader((path/'draft_picks.csv').open()):
        y,p,id,pick=int(r['season']),r['position'],r['gsis_id'],int(r['pick'])
        if y not in range(2014,2025) or p not in POS: continue
        if not id: counts['missing exact draft ID']+=1;continue
        if id in used: raise ValueError('duplicate exact draft ID '+id)
        used.add(id)
        if any(id in data[k] for k in range(2014,y)): counts['pregame history before NFL draft']+=1;continue
        pts,games,work=data[y].get(id,(0.,0,0.))
        capital=log2(1+128/pick)
        f={'first_points':log1p(max(pts,0)),'ppg':log1p(max(pts/max(games,1),0)),
           'games':games, 'work':log1p(work),'capital':capital,'sparse_capital':capital/(1+work/60)**.5}
        drafted.append((y,p,id,f,[sum(data[k].get(id,[0])[0] for k in range(y+1,y+h+1)) for h in (1,2) if y+h<=2025]))
    return drafted,counts

def solve(mat, rhs):
    aug=[list(row)+[q] for row,q in zip(mat,rhs)]
    for i in range(len(aug)):
        j=max(range(i,len(aug)),key=lambda j:abs(aug[j][i]))
        aug[i],aug[j]=aug[j],aug[i]
        assert abs(aug[i][i])>1e-10
        pivot=aug[i][i]; aug[i]=[v/pivot for v in aug[i]]
        for j,row in enumerate(aug):
            if j==i:continue
            q=row[i]; aug[j]=[a-q*b for a,b in zip(row,aug[i])]
    return [r[-1] for r in aug]

def model(rows,fields,h):
    av=[mean(r[3][f] for r in rows) for f in fields]
    sd=[max(pstdev(r[3][f] for r in rows),1e-8) for f in fields]
    features=lambda row:[1.]+[(row[3][f]-a)/s for f,a,s in zip(fields,av,sd)]
    xs=[features(row) for row in rows]
    o=[log1p(max(row[4][h-1],0.)) for row in rows]
    z=list(zip(*xs));penalty=3.
    coef=solve([[sum(a*b for a,b in zip(z[i],z[j]))+(penalty if i==j and i else 0) for j in range(len(z))] for i in range(len(z))],
               [sum(a*b for a,b in zip(xx,o)) for xx in z])
    return lambda row:expm1(sum(a*b for a,b in zip(coef,features(row))))

def percentile(vals):
    n=len(vals)
    return [(sum(x<v for x in vals)+.5*(sum(x==v for x in vals)-1))/max(n-1,1) for v in vals]

def run(rows,h):
    groups={}
    for p in POS:
        fit=[r for r in rows if r[0] in TRAIN and r[1]==p]
        assert len(fit)>20
        models={k:model(fit,f,h) for k,f in FEATURES.items()}
        for y in TEST:
            if y+h>2025:continue
            assert max(r[0]+h for r in fit)<=y, (p,h,y)
            sample=[r for r in rows if r[0]==y and r[1]==p]
            assert len(sample)>3
            targets=[r[4][h-1] for r in sample]; target_ranks=percentile(targets)
            metrics={}
            for m,predict in models.items():
                predictions=[predict(row) for row in sample]; pred_ranks=percentile(predictions)
                metrics[m]=[[abs(a-b) for a,b in zip(predictions,targets)],[100*abs(a-b) for a,b in zip(pred_ranks,target_ranks)]]
            groups[y,p]=metrics
    def pool(keys):
        return {n:{'n':sum(len(groups[k][n][0]) for k in keys),'points_mae':round(mean(a for k in keys for a in groups[k][n][0]),3),
                        'rank_mae_pp':round(mean(a for k in keys for a in groups[k][n][1]),3)} for n in FEATURES}
    def sensitivity():
        # Bind same class together; also bound adjacent classes together when their outcome
        # seasons overlap. Treat only disjoint .23/21/19 outcome blocks for uncertainty.
        years=sorted({y for y,p in groups},reverse=True)[::h]
        sample={y:[b-a for p in POS for a,b in zip(groups[y,p]['opportunity'][1],groups[y,p]['draft_as_sparse_prior'][1])] for y in years}
        rng=random.Random(923)
        draws=sorted(mean(e for y in rng.choices(years,k=len(years)) for e in sample[y]) for _ in range(5000))
        return {'classes':years,'paired_rank_delta_pp':round(mean(e for a in sample.values() for e in a),3),
                'class_bootstrap_95':[round(draws[125],3),round(draws[4874],3)],'small_block_count':len(years)<5}
    return {'pooled':pool(list(groups)),'position':{p:pool([k for k in groups if k[1]==p]) for p in POS},
            'class':{str(y):pool([k for k in groups if k[0]==y]) for y in sorted({y for y,p in groups})},'sensitivity':sensitivity()}

if __name__=='__main__':
    mode=sys.argv[2] if len(sys.argv)>2 else 'log'
    assert mode in ('log','half')
    data,counts=read(Path(sys.argv[1]),mode)
    print(json.dumps({'score':mode,'exclusions':counts,'year2':run(data,1),'years2_3':run(data,2)},indent=2))
