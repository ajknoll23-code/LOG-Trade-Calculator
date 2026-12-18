#!/usr/bin/env python3
"""Time-ordered opportunity-efficiency test; keep separate from dynasty FVs."""
from collections import defaultdict,Counter
from pathlib import Path
from statistics import mean,median
import json
import market_compare as c
from role_review_shadow import PUB,PATS,OFF,POS,read_data,top12
from exact_2026_points import source_inputs

def observed(w,k,pos,s,pts):
    row=s.get((w,k));points=pts.get((w,k))
    if row is None or points is None:return None
    try: n=int(row[('offense' if pos in OFF else 'defense')+'_snaps'])
    except (KeyError,ValueError,TypeError):return None
    return (w,n,points) if 1<=n<=150 else None

def forecast(w,players,snaps,points):
    pools=defaultdict(list)
    for k,p in players.items():
        pos=p['position']
        if pos not in POS:continue
        history=[y for j in range(1,w) if (y:=observed(j,k,pos,snaps,points)) is not None]
        latest=[x for x in history if x[0]>=w-4]
        if len(history)<4 or len(latest)<2:continue
        pools[pos].append((k,p,history))
    out=[]
    for pos,rows in pools.items():
        if len(rows)<15:continue
        tot_s=sum(sum(h[1] for h in history) for k,p,history in rows)
        tot_p=sum(sum(h[2] for h in history) for k,p,history in rows)
        for k,p,h in rows:
            s=sum(x[1] for x in h);a=sum(x[2] for x in h);last=h[-3:]
            prior=(tot_p-a)/(tot_s-s)
            recent_snaps=sum((i+1)*x[1] for i,x in enumerate(last))/sum(range(1,len(last)+1))
            ds=.70*recent_snaps+.30*s/len(h)
            rate=(a+200*prior)/(s+200)
            out.append(dict(id=k,position=pos,key=p['key'],n=len(h),season=a/len(h),
                recent=mean(x[2] for x in last),proj_snaps=ds,proj_rate=rate,split=ds*rate))
    return out

def main():
    snaps,_,names,kick=read_data()
    latest,_=c.scope_map(c.read('analysis/full-candidate-normal.json'))
    points,snaps=source_inputs(set(names.values())|set(latest),snaps)
    all=[]
    for w,pat in PATS.items():
        [f]=PUB.glob(pat+'*');doc=c.read(f);assert doc['captured_at_utc'][:10]<min(kick[w])
        m=doc['model']['calculator_values']
        players,_=c.unique([dict(id=names[k],key=k,position=x['pos']) for k,x in m.items() if k in names])
        run=forecast(w,players,snaps,points)
        for u in run:
            if (obs:=observed(w,u['id'],u['position'],snaps,points)) is not None:
                all.append(u|dict(week=w,actual=obs[2],actual_snaps=obs[1]))
    refs=['season','recent','split']
    print('Order: season PPG, trailing three PPG, exposure × shrunk efficiency')
    for label,cut in [('all',lambda r:True),('conditional >=10 snaps',lambda r:r['actual_snaps']>=10)]+[(p,lambda r,p=p:r['position']==p) for p in sorted(POS)]:
        pool=[r for r in all if cut(r)]
        groups=defaultdict(list)
        for r in pool:groups[r['position'],r['week']].append(r)
        multi=[group for group in groups.values() if len(group)>=16]
        print(label,'N',len(pool),'MAE',*[round(mean(abs(x[k]-x['actual']) for x in pool),3) for k in refs],
            'top-12 hits',*[sum(len(top12({x['id']: x[k] for x in group})&
                                  top12({x['id']:x['actual'] for x in group})) for group in multi) for k in refs])
    for w in PATS:
        pool=[r for r in all if r['week']!=w]
        print('omit',w,'split minus season MAE',round(mean(abs(x['split']-x['actual'])-abs(x['season']-x['actual']) for x in pool),3))
    next_game=forecast(15,latest,snaps,points)
    print('W15 examples (advisory, conditional active, nothing activated)')
    for r in next_game:
        if r['id'] in ['12501','13345','8131','6770','5870','13269','13377','13453','13379','13388','13376','13371','13363','13375','11675','7666','10873','13482','11712']:
            print(r['key'],*[round(r[k],2) for k in refs],round(r['proj_snaps'],1))
    Path('analysis/exposure-forecast-metrics.json').write_text(json.dumps(all,indent=2)+'\n')
if __name__=='__main__':main()
