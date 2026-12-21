#!/usr/bin/env python3
"""Exact-ID, time-ordered LOG running-back youth premium study; never reads current quotes."""
import csv,datetime as dt,gzip,json,sys,collections as C
from pathlib import Path
import numpy as np
from sklearn.linear_model import Ridge,LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from scipy.stats import spearmanr
SC_PATH=Path(sys.argv[2])
DATA=Path(sys.argv[1])
score=json.loads(SC_PATH.read_text())['scoring_settings']
def read(p):return list(csv.DictReader(p.open(newline='')))
TEAM={'LA':'LAR','JAC':'JAX','WSH':'WAS','SD':'LAC','OAK':'LV','STL':'LAR'}
def tm(x):return TEAM.get(x,x)
yr=range(2018,2026)
cut=14
sched={}
for r in read(DATA/'games.csv'):
    y=int(r['season']);w=int(r['week'])
    if y not in yr or r['game_type']!='REG' or not r['home_score'] or not r['away_score']:continue
    for a,b in ((r['home_team'],r['away_team']),(r['away_team'],r['home_team'])):
        k=(y,w,tm(a)); assert k not in sched
        sched[k]=(r['gameday'],tm(b),r['game_id'])
maxw={y:max(w for yy,w,t in sched if yy==y) for y in yr}
cross=C.defaultdict(set); inv=C.defaultdict(set)
for r in read(DATA/'identity.csv'):
    i=r['sleeper_id'];p=r['pfr_id'];b=r['birthdate']
    if not i.isdigit() or p in ('','NA') or b in ('','NA'):continue
    try:dt.date.fromisoformat(b)
    except ValueError:continue
    cross[i].add((p,b));inv[p].add(i)
ids={i:next(iter(x)) for i,x in cross.items() if len(x)==1 and inv[next(iter(x))[0]]=={i}}
pid={p:i for i,(p,_) in ids.items()}
snap={};raw={};bad=set();receipts={}
for y in yr:
    team_games=set(); ss=C.defaultdict(dict);snap[y]=ss
    for r in read(DATA/f'snap-{y}.csv'):
        if r['game_type']!='REG':continue
        w=int(r['week']);t=tm(r['team'])
        sg=sched.get((y,w,t));assert sg and sg[1:]==(tm(r['opponent']),r['game_id']),(y,w,t,r['game_id'])
        team_games.add((w,t))
        if r['pfr_player_id'] not in pid or r['position'] not in ('RB','HB'):continue
        i=pid[r['pfr_player_id']]
        z=t,int(r['offense_snaps']),float(r['offense_pct'])
        if w in ss[i] and ss[i][w]!=z:bad.add((y,i))
        else:ss[i][w]=z
    assert team_games=={(w,t) for yy,w,t in sched if yy==y}
    rr=C.defaultdict(dict);raw[y]=rr; matches=0; mismatch=0
    for w in range(1,maxw[y]+1):
        with gzip.open(DATA/'raw'/f'{y}-{w}.json.gz','rt') as f:z=json.load(f)
        assert isinstance(z,list) and len(z)>=750
        for r in z:
            i=str(r.get('player_id') or '');t=tm(r.get('team'))
            if i not in ss or str(r.get('season'))!=str(y) or r.get('season_type')!='regular' or r.get('category')!='stat' or r.get('week')!=w:continue
            x=sched.get((y,w,t))
            if x is None or x[:2]!=(r.get('date'),tm(r.get('opponent'))):mismatch+=1;continue
            d=r.get('stats') or {}
            p=float(sum(d.get(k,0)*v for k,v in score.items()))
            op=float(d.get('rush_att',0)+d.get('rec_tgt',0))
            if w in rr[i] and rr[i][w]!=(t,p,op):bad.add((y,i))
            else:rr[i][w]=(t,p,op)
            matches+=1
    receipts[y]={'finished_games':len(team_games)//2,'score_rows':matches,'schedule_mismatches_skipped':mismatch}
    print(y,receipts[y],file=sys.stderr)
def active(i,y,w):
    dates=[(k,x) for k,x in snap[y].get(i,{}).items() if k<=w and x[1]>0]
    if (y,i) in bad:return None
    l={}
    for k,(t,n,p) in dates:
        z=raw[y].get(i,{}).get(k)
        if z is None or z[0]!=t:return None
        l[k]=(n,p,float(z[1]),float(z[2]),t)
    return l
def wrap(i,y,w,one_team):
    s=active(i,y,w)
    if s is None:return None
    if not s:return {'weeks':0,'games':0,'pts':0.,'op':0.,'snaps':0.,'latest':[]}
    teams={z[4] for z in s.values()}
    if one_team and len(teams)>1:return None
    # Current exact completed team-game denominator; no raw missing score is used as a real zero.
    one=next(iter(teams))
    use=sorted(w0 for yy,w0,t in sched if yy==y and w0<=w and (t==one if len(teams)==1 else True))
    denom=len(use) if len(teams)==1 else (16 if y<=2020 else 17)
    l=[s.get(k,(0,0.,0.,0.)) for k in use[-4:]] if len(teams)==1 else list(s.values())[-4:]
    return {'weeks':denom,'games':len(s),'pts':sum(v[2] for v in s.values()),'op':sum(v[3] for v in s.values()),'snaps':sum(v[0] for v in s.values()),'latest':l}
def features(y):
    out=[]
    day=dt.date.fromisoformat(max(d for (yy,w,_),(d,_,_) in sched.items() if yy==y and w==cut))
    for i in snap[y]:
        now=wrap(i,y,cut,True)
        if now is None or now['games']<4 or now['op']<25:continue
        a=(day-dt.date.fromisoformat(ids[i][1])).days/365.2425
        if not 20<=a<=36:continue
        old=wrap(i,y-1,maxw[y-1],False) if y>min(yr) else None
        if old is None:old=dict(weeks=0,games=0,pts=0,op=0,snaps=0)
        prev=old['pts']/max(1,old['weeks'])
        cur=now['pts']/now['weeks']
        op=now['op']/now['weeks'];pk=now['latest']
        v=(cur,now['snaps']/now['weeks'],op,now['games']/now['weeks'],np.mean([r[2] for r in pk]),np.mean([r[3] for r in pk]),prev,old['op']/max(1,old['weeks']),float(old['games']>0))
        outcomes=[]
        for h in range(1,3):
            if y+h not in yr:break
            w=wrap(i,y+h,maxw[y+h],False)
            if w is None:break
            k=16 if y+h<=2020 else 17
            outcomes.append(dict(pts=w['pts']*17/k,games=w['games'],touch_opp=w['op'],sustained=bool(w['games']>=10 and w['op']>=150)))
        if not outcomes:continue
        base=17*(.8*cur+.2*prev) if old['games'] else 17*cur
        out.append(dict(id=i,y=y,age=a,x=list(map(float,v)),youth_cliff_proxy=float(cur),base=base,op=op,targets=outcomes))
    return out
data={y:features(y) for y in range(2018,2025)}
def smoothstep(x):
    x=np.clip(x,0.,1.)
    return x*x*(3-2*x)
def synthetic_age(r,age,force_legacy=False):
    r=np.clip(r,.15,1.55)
    def f(x):
        if x<=25:
            pre=.55+.43*np.clip((r-.15)/1.40,0,1)
            base=pre+max(0,(x-21)/2)*(1-pre) if x<=23 else 1.
            if force_legacy and r>=.65 and x<=25:
                def pu(j):
                    return min(1.5,(.725 if j<=23 else 1.)+.384*np.sqrt(np.clip(25-j,0,4)))
                return (pu(23)+pu(24))/2 if x in (23,24) else pu(x)
            return base
        return max(.62,1-.38*np.clip((x-25)/5,0,1))
    lo=np.floor(age);frac=age-lo
    return f(lo)*(1-frac)+f(lo+1)*frac
def policies(rows,tag_quantile=.80):
    # No archive of historical hand tags. Top among contemporaneous W14 team-game production is a transparent 'Elite'-like proxy.
    th={y:float(np.quantile([r['youth_cliff_proxy'] for r in data[y]],tag_quantile)) for y in sorted({r['y'] for r in rows})}
    x=[]
    for r in rows:
        a=r['age'];b=r['base']
        raw=np.clip(.15+.050*r['youth_cliff_proxy'],.15,1.55) # explicit scale for historical diagnostic, not production multiplier reconstruction
        age0=synthetic_age(raw,a)
        cl=synthetic_age(raw,a,r['youth_cliff_proxy']>=th[r['y']])
        u=smoothstep((25-a)/4)*smoothstep((raw-.35)/.75)
        x.append([b,b*age0,b*cl,b*age0*(1+.10*u),b*age0*(1+.25*u)])
    return np.array(x)
names=('points_runrate','no_label_age_base','synthetic_elite_branch','smooth_10','smooth_25')
def mat(rows,mode):
    return np.array([r['x']+(
        [r['age']-25,(r['age']-25)**2,float(smoothstep((25-r['age'])/4))] if mode!='no_age' else [])+(
        [float(smoothstep((25-r['age'])/4))*r['x'][0]] if mode=='smooth_age' else []) for r in rows])
def target(rows,h):
    return np.array([sum(v['pts']*(1. if j==0 else .65) for j,v in enumerate(r['targets'][:h])) for r in rows])
def durable(rows,h):
    return np.array([all(v['sustained'] for v in r['targets'][:h]) for r in rows],dtype=int)
def pair(a,b):
    i,j=np.triu_indices(len(a),1)
    s=np.sign(np.round(a[i]-a[j],8));z=np.sign(np.round(b[i]-b[j],8));m=s!=0
    return float(np.mean(np.where(s[m]==z[m],1.,np.where(z[m]==0,.5,0.)))) if m.any() else None
def calc(tr,te,h):
    y,t=target(tr,h),target(te,h);d,dd=durable(tr,h),durable(te,h)
    a,b=policies(tr),policies(te)
    comp={}
    for j,k in enumerate(names):
        # Stable scale fit using strictly matured origins. Scale doesn't alter order.
        X=a[:,j]; scale=float(np.dot(X,y)/np.dot(X,X)); comp[k]=np.maximum(0,b[:,j]*scale)
    pro={}
    for m in ('no_age','additive_age','smooth_age'):
        k='ridge_'+m;X,XX=mat(tr,m),mat(te,m)
        m=make_pipeline(StandardScaler(),Ridge(alpha=50)).fit(X,y)
        comp[k]=np.maximum(0,m.predict(XX))
        p=make_pipeline(StandardScaler(),LogisticRegression(C=.25,max_iter=500)).fit(X,d)
        pro[k]=p.predict_proba(XX)[:,1]
    return comp,pro,t,dd
def stat(comp,pro,t,dd,subset):
    ii=np.flatnonzero(subset)
    ret={}
    for k,b in comp.items():
        if len(ii)<5:return None
        y=t[ii];b=b[ii]
        pt=pair(y,b)
        ret[k]={'MAE':float(np.mean(np.abs(y-b))),'pair_accuracy':pt}
        if k in pro:
            ret[k]['brier_sustained'] = float(np.mean((pro[k][ii]-dd[ii])**2))
    return ret
def ci_pooled(rows,prior,tag):
    d=C.defaultdict(list)
    for i,v in rows:d[i].append(v)
    ids=sorted(d)
    use=np.array([len(d[i]) for i in ids]); delta=np.array([sum(d[i]) for i in ids]); rng=np.random.default_rng(1377)
    a=rng.integers(len(ids),size=(2400,len(ids)))
    b=delta[a].sum(axis=1)/use[a].sum(axis=1)
    return {'scope':tag,'baseline':prior,'unique_players':len(ids),'observations':int(use.sum()),
      'MAE_delta':float(delta.sum()/use.sum()),'cluster95':list(map(float,np.quantile(b,[.025,.975])))}
folds=[];pool=C.defaultdict(list);prob_pool=C.defaultdict(list)
for h, origins in ((1,range(2021,2025)),(2,range(2022,2024))):
    for y in origins:
        eligible=[k for k in data if k+h<y]
        tr=[r for x in eligible for r in data[x] if len(r['targets'])>=h]
        te=[r for r in data[y] if len(r['targets'])>=h]
        assert tr and te and max(x['y']+h for x in tr)<y
        c,p,t,d=calc(tr,te,h)
        masks={'all':np.ones(len(te),dtype=bool),
                'young_productive':np.array([r['age']<=25 and r['op']>=8. for r in te]),
                'young_all':np.array([r['age']<=25 for r in te])}
        f={'origin':y,'training_origins':eligible,'target_years':list(range(y+1,y+h+1)),
          'train_n':len(tr),'heldout_n':len(te),'metrics':{k:{'n':int(m.sum()),'by':stat(c,p,t,d,m)} for k,m in masks.items()}}
        # Threshold proxy sensitivity tests only role branch; production, age, targets unchanged.
        chosen=[(r['age']<=25 and r['op']>=8.) for r in te]
        f['young_legacy_proxy_sensitivity']={str(q):pair(t[chosen],policies(te,q)[chosen,2]) for q in [.75,.8,.85]}
        folds.append(f)
        for mask,subset in masks.items():
            for k,ref in [('smooth_10','no_label_age_base'),('smooth_25','no_label_age_base'),('ridge_smooth_age','ridge_no_age'),('ridge_additive_age','ridge_no_age'),('ridge_smooth_age','ridge_additive_age')]:
                values=np.abs(c[k]-t)-np.abs(c[ref]-t)
                pool[(h,mask,k,ref)].extend((r['id'],float(v)) for r,v,keep in zip(te,values,subset) if keep)
                if k in p and ref in p:
                    bv=(p[k]-d)**2-(p[ref]-d)**2
                    prob_pool[(h,mask,k,ref)].extend((r['id'],float(v)) for r,v,keep in zip(te,bv,subset) if keep)
out={'study':'historical_RB_age_premium_review_only_no_current_quote_fit','coverage':receipts,
 'folds':folds,'pooled':[{**ci_pooled(z,ref,mask),'horizon':h,'candidate':k} for (h,mask,k,ref),z in pool.items()],
 'pooled_brier':[dict({key:value for key,value in ci_pooled(z,ref,mask).items() if key!='MAE_delta'},
    delta=float(np.mean([v for _,v in z])),horizon=h,candidate=k) for (h,mask,k,ref),z in prob_pool.items()]}
print(json.dumps(out,separators=(',',':'),allow_nan=False))
