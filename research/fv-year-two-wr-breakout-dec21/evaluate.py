"""Test repeatable Year-2 WR growth signals dated after Week 14.

Use only already recorded games for same exact GSIS ID; no future usage
in prediction features. Current LOG prices are not inputs or labels.
"""
import csv
import json
from collections import defaultdict
from math import expm1,log1p
from pathlib import Path
import random
import runpy
from statistics import mean,pstdev
import sys

RD=Path(__file__).resolve().parents[1]
solve=runpy.run_path(str(RD/'fv-year-two-dec21/evaluate.py'))['solve']
BASE={
 'rookie_ppg':('y1_points','y1_gp'),
 'current_ppg':('y2_points','y2_gp'),
 'recent_ppg':('y2_points','y2_gp','late_points','late_gp'),
 'current_and_prior':('y2_points','y2_gp','y1_points','y1_gp'),
 'sustained_opportunity':('y2_points','y2_gp','y2_targets','late_targets','early_targets','y1_targets'),
 'growth_and_efficiency':('y2_points','y2_gp','y2_targets','late_targets','early_targets','y1_targets','rate_delta','efficiency'),
}
TRAIN=range(2014,2018)
HELD=range(2019,2024)
YEAR=17  # Static calendar cutoff for the short-horizon comparison.

def read(inputs,mode,freeze=False):
    players=defaultdict(dict)
    for y in range(2014,2027 if freeze else 2026):
        found=set()
        for r in csv.DictReader((inputs/f'{y}.csv').open()):
            if r['season_type']!='REG':continue
            w=int(r['week'])
            if y==2026 and w>14:continue
            found.add(w)
            if r['position']!='WR' or not r['player_id']:continue
            p=players[y].setdefault(r['player_id'],{})
            if w in p:raise ValueError('duplicate exact player-week')
            g=lambda key:float(r.get(key) or 0)
            targets=g('targets')
            yds=g('receiving_yards'); ruyds=g('rushing_yards')
            if mode=='half':
                pts=(g('fantasy_points')+g('fantasy_points_ppr'))/2
            else:
                bonus=lambda n:3 if n>=200 else 2 if n>=100 else 0
                pts=(.5*g('receptions')+.2*g('carries')+.1*(yds+ruyds)+
                     6*(g('receiving_tds')+g('rushing_tds')+g('special_teams_tds'))-
                     2*(g('reception_fumbles_lost')+g('rushing_fumbles_lost'))+
                     2*(g('receiving_2pt_conversions')+g('rushing_2pt_conversions'))+bonus(yds)+bonus(ruyds))
            p[w]=(pts,targets)
        assert found==set(range(1,15 if y==2026 else 18+(y>=2021)))
    ids=set();result=[];unmatched=0
    for r in csv.DictReader((inputs/'draft_picks.csv').open()):
        y=int(r['season']);id=r['gsis_id']
        if (y not in TRAIN and y not in HELD and not (freeze and y==2025)) or r['position']!='WR':continue
        if not id:
            unmatched+=1;continue
        if id in ids or any(id in players[k] for k in range(2014,y)):raise ValueError('bad historical ID')
        ids.add(id)
        first=players[y].get(id,{})
        current=players[y+1].get(id,{})
        prior=[x for w,x in first.items()]
        y2=[x for w,x in current.items() if w<=14]
        first7=[x for w,x in current.items() if w<=7]
        second7=[x for w,x in current.items() if 8<=w<=14]
        pts=lambda xs:sum(p for p,t in xs)
        targets=lambda xs:sum(t for p,t in xs)
        p1,y1t=pts(prior),targets(prior)
        p2,y2t=pts(y2),targets(y2)
        newrate=y2t/max(len(y2),1)
        oldrate=y1t/max(len(prior),1)
        # Predeclared subgroup: appears in at least five Year-2 NFL stat rows
        # and increases target volume by >=1 per recorded game to >=3/game.
        breakout=len(y2)>=5 and newrate>=3 and newrate-oldrate>=1
        f={'y1_points':log1p(max(p1,0)), 'y1_gp':len(prior),'y2_points':log1p(max(p2,0)), 'y2_gp':len(y2),
           'y2_targets':log1p(y2t),'y1_targets':log1p(y1t),'late_points':log1p(max(pts(second7),0)), 'late_gp':len(second7),
           'early_targets':log1p(targets(first7)),'late_targets':log1p(targets(second7)),
           'rate_delta':newrate-oldrate, 'efficiency':max(p2,0)/max(y2t,15)}
        nxt=pts(players[y+2].get(id,{}).values()) if y<2025 else None
        ros=pts(x for w,x in current.items() if 15<=w<=YEAR) if y<2025 else None
        identity={'name':r['pfr_player_name'] if r.get('pfr_player_name') else r.get('player_name') or r.get('player'),
                  'gsis':id,'rookie_targets':y1t,'current_targets_through_w14':y2t,'recorded_games_through_w14':len(y2)}
        result.append((y,f,breakout,ros,nxt,identity))
    return result,unmatched

def models(rows,ind):
    out={}
    for name,fields in BASE.items():
        average=[mean(r[1][k] for r in rows) for k in fields]
        dev=[max(pstdev(r[1][k] for r in rows),1e-4) for k in fields]
        def vector(r,fields=fields,average=average,dev=dev):
            return [1.]+[(r[1][k]-a)/s for k,a,s in zip(fields,average,dev)]
        mat=list(zip(*(vector(r) for r in rows)))
        y=[log1p(max(r[ind],0)) for r in rows]
        coef=solve([[sum(a*b for a,b in zip(p,q))+(4 if i==j and i else 0) for j,q in enumerate(mat)] for i,p in enumerate(mat)],
                   [sum(a*b for a,b in zip(p,y)) for p in mat])
        out[name]=(lambda r,vector=vector,coef=coef:expm1(sum(a*b for a,b in zip(vector(r),coef))))
    return out

def evaluate(rows,ind):
    learn=[r for r in rows if r[0] in TRAIN]
    coefficients=models(learn,ind)
    scored=[(r,{m:abs(p(r)-r[ind]) for m,p in coefficients.items()}) for r in rows if r[0] in HELD]
    def pool(xs):return {'n':len(xs),'mae':{m:round(mean(a[m] for r,a in xs),3) for m in coefficients}}
    b=[(r,a) for r,a in scored if r[2]]
    years=sorted(set(r[0] for r,a in b))
    def class_ci(baseline):
        vals={y:[a['sustained_opportunity']-a[baseline] for r,a in b if r[0]==y] for y in years}
        rng=random.Random(359)
        draws=sorted(mean(e for y in rng.choices(years,k=len(years)) for e in vals[y]) for _ in range(4000))
        return [round(draws[100],3),round(draws[3899],3)]
    def rank_error(sample):
        model_errors=defaultdict(list)
        def pct(x):
            n=len(x)
            return [(sum(t<v for t in x)+.5*(sum(t==v for t in x)-1))/max(n-1,1) for v in x]
        for y in years:
            group=[r for r in sample if r[0]==y]
            if len(group)<2:continue
            observed=pct([r[ind] for r in group])
            for m,model in coefficients.items():
                proposed=pct([model(r) for r in group])
                model_errors[m].extend(100*abs(a-b) for a,b in zip(observed,proposed))
        return {m:round(mean(es),3) for m,es in model_errors.items()}
    return {'all':pool(scored),'breakouts':pool(b),'by_breakout_class':{y:pool([(r,a) for r,a in b if r[0]==y]) for y in years},
            'rank_error_all_pp':rank_error([r for r,a in scored]),
            'rank_error_breakouts_pp':rank_error([r for r,a in b]),
            'sustained_vs_current_ci95':class_ci('current_ppg'),
            'sustained_vs_recent_ci95':class_ci('recent_ppg'),
            'sustained_vs_current_and_prior_ci95':class_ci('current_and_prior')}

if __name__=='__main__':
    folder=Path(sys.argv[1]);mode=sys.argv[2] if len(sys.argv)>2 else 'log'
    assert mode in ('log','half')
    frozen='--freeze-2027' in sys.argv[3:]
    rows,missing=read(folder,mode,freeze=frozen)
    if not frozen:
        print(json.dumps({'mode':mode,'missing':missing,'weeks15_17':evaluate(rows,3),'year3':evaluate(rows,4)},indent=2))
    else:
        cand=models([r for r in rows if r[0] in TRAIN],4)
        prepared=[{**r[-1],'qualifies':r[2],'forecast_2027_points':{m:round(cand[m](r),3) for m in BASE}}
                  for r in rows if r[0]==2025]
        print(json.dumps({'mode':mode,'year1':2025,'year2':2026,'year2_input_through_week':14,'outcome_year':2027,
                          'forecast_only_not_trade_value':True,'holdout_unseen':True,'rows':prepared},indent=2))
