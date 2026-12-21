#!/usr/bin/env python3
"""Observed opportunity + shrunk efficiency, W14 IDP research only. Reads no price-role labels as model features."""
import csv,gzip,datetime as dt,io,json,sys,subprocess,collections as c,concurrent.futures as cf
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

ROOT=Path(sys.argv[1] if len(sys.argv)>1 else '/tmp/snapaudit')
S=ROOT/'sources'
ARCHIVE=Path(sys.argv[2]) if len(sys.argv)>2 else S
D=ROOT/'review/research/fv-bulk-reprice-dec21'
sc=json.load(open(ROOT/'review/research/player-role-v2/player_role_v2_b41c_league_scoring_snapshot.json'))['scoring_settings']
baseline=json.load(open(ROOT/'quotes.json'))
assert baseline['pinned_git_source']=='621384bc79e47c7fae27e2c8269ca8b3b54c2541' and baseline['runtime_quote_count']==661
byid={x['id']:x for x in baseline['verified_player_quotes']}
assert len(byid)==653
cur={x['id']:x for x in json.load(open(ROOT/'board.json'))['fullBoard'] if x['id']}
cache=json.load(open(ROOT/'main/data/players_cache.json'))['players']
sources=['https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_{}.csv','https://api.sleeper.com/stats/nfl/{}/{}?season_type=regular']
P=('DL','LB','DB')
G={'DE':'DL','DT':'DL','NT':'DL','EDGE':'DL','OLB':'LB','ILB':'LB','MLB':'LB','LB':'LB','SS':'DB','FS':'DB','S':'DB','CB':'DB','DB':'DB','DL':'DL'}
A={'LA':'LAR','JAC':'JAX','WSH':'WAS','SD':'LAC','OAK':'LV'}
years=range(2019,2027)
def norm(x):return A.get(x,x)
def read(p):return list(csv.DictReader(open(p,newline='')))
def download(url):
    return subprocess.check_output(['curl','-fsSL','--compressed','--connect-timeout','8','--max-time','55','--retry','2',url])
links0=read(S/'identity.csv')
links={}
pi=c.defaultdict(set)
si=c.defaultdict(set)
for x in links0:
    i,p,b=x['sleeper_id'],x['pfr_id'],x['birthdate']
    if i.isdigit() and p not in ('','NA') and b not in ('','NA'):
        pi[p].add(i);si[i].add(p);links[i]=(p,b)
# Only independently reviewed one-to-one overlay, preserving exact module and position custody.
for x in json.load(open(D/'W14_IDENTITY_OVERLAY_DEC21.json'))['admitted']:
    i,p=x['sleeper_id'],x['pfr_id']
    c0=cache.get(i,{})
    b=x.get('dob') or x.get('birth_date') or x.get('birthdate') or (c0.get('birth_date') if str(c0.get('player_id'))==i else None)
    if (not pi.get(p) or pi[p]=={i}) and (not si.get(i) or si[i]=={p}) and b:
        pi[p].add(i);si[i].add(p);links[i]=(p,b)
links={i:(p,b) for i,(p,b) in links.items() if pi[p]=={i} and si[i]=={p}}
inv={p:i for i,(p,_) in links.items()}
sched=read(S/'games.csv')
sched={(int(x['season']),int(x['week']),norm(t)):(x['gameday'],norm(u),x['game_id']) for x in sched
       if x['game_type']=='REG' and x['home_score'] and x['away_score'] and int(x['season']) in years
       for t,u in [(x['home_team'],x['away_team']),(x['away_team'],x['home_team'])]}
wk_max={y:max(w for yy,w,t in sched if y==yy and (y!=2026 or w<=14)) for y in years}
tasks=[('snap',y,0) for y in years]+[('stat',y,w) for y in years for w in range(1,wk_max[y]+1)]
snap=c.defaultdict(lambda:c.defaultdict(dict))
raw=c.defaultdict(lambda:c.defaultdict(dict))
stkeys={'idp_tkl_solo','idp_tkl_ast'}
volkeys={k for k in sc if k.startswith(('idp_','def_')) and k not in stkeys}
volkeys|={'bonus_sack_2p','bonus_tkl_10p','blk_kick','ff','int','fum_rec_td','fum_rec','sack','safety'}
def load(task):
    k,y,w=task
    if k=='snap':
        local=ARCHIVE/f'snap-{y}.csv'
        f=local if local.exists() else (S/('snaps.csv' if y==2026 else 'snaps25.csv')) if y>=2025 else None
        payload=f.read_bytes() if f else download(sources[0].format(y))
        out=[]; tg=set()
        for x in csv.DictReader(io.StringIO(payload.decode())):
            week=int(x['week']); t=norm(x['team']); ri=x['pfr_player_id']
            if x['game_type']!='REG' or week>wk_max[y]:continue
            receipt=sched.get((y,week,t))
            assert receipt and receipt[1:]==(norm(x['opponent']),x['game_id']), (y,week,t,x)
            tg.add((y,week,t))
            if ri not in inv:continue
            i=inv[ri]; pos=G.get(x['position'])
            if pos not in P:continue
            out.append((i,week,t,pos,int(x['defense_snaps']),float(x['defense_pct'])))
        assert tg=={key for key in sched if key[0]==y and key[1]<=wk_max[y]}, (y,len(tg))
        return k,y,w,out
    local=ARCHIVE/'raw'/f'{y}-{w}.json.gz'
    z=json.loads(gzip.decompress(local.read_bytes()) if local.exists() else download(sources[1].format(y,w)))
    assert len(z)>=750 and isinstance(z,list),(y,w,len(z))
    out=[]
    for x in z:
        i=str(x.get('player_id') or ''); t=norm(x.get('team')); rec=sched.get((y,w,t))
        if i not in links or str(x.get('season'))!=str(y) or x.get('week')!=w or x.get('category')!='stat' or x.get('season_type')!='regular':
            continue
        if rec is None or rec[:2]!=(x.get('date'),norm(x.get('opponent'))):continue
        st=x.get('stats') or {}
        score=sum(st.get(k,0)*v for k,v in sc.items())
        stable=sum(st.get(k,0)*sc.get(k,0) for k in stkeys)
        volatile=sum(st.get(k,0)*sc.get(k,0) for k in sorted(volkeys))
        out.append((i,t,float(score),float(stable),float(volatile)))
    return k,y,w,out
bad_snap=set()
with cf.ThreadPoolExecutor(max_workers=16) as ex:
    for j,(k,y,w,out) in enumerate(ex.map(load,tasks)):
        if j%20==0:print('sources',j+1,len(tasks),file=sys.stderr,flush=True)
        if k=='snap':
            for i,v,t,p,n,s in out:
                incoming=(t,p,n,s)
                if v in snap[y][i] and snap[y][i][v]!=incoming:bad_snap.add((y,i))
                else:snap[y][i][v]=incoming
        else:
            for i,t,v,a,b in out:
                old=raw[y][i].get(w)
                if old is not None and old!=(t,v,a,b):raw[y][i][w]=('conflict',0,0,0)
                else:raw[y][i][w]=(t,v,a,b)
print('downloaded complete origins',file=sys.stderr,flush=True)
def bdays(i,y):
    try:return (dt.date(y,12,10)-dt.date.fromisoformat(links[i][1])).days/365.2425
    except ValueError:return float('nan')
def profile(i,y,cut,position=None):
    if (y,i) in bad_snap:return None
    ss={w:r for w,r in snap[y].get(i,{}).items() if w<=cut}
    if not ss:return None
    p=c.Counter(r[1] for r in ss.values()).most_common(1)[0][0]
    team=c.Counter(r[0] for r in ss.values()).most_common(1)[0][0]
    ts={t for t,_,_,_ in ss.values()}
    g=[]
    for w,t in sorted((w,t) for yy,w,t in sched if yy==y and w<=cut and t==team):
        z=ss.get(w)
        # Zero observed NFL defensive contribution, not an inference about game-day status.
        if z is None:g.append((w,0,0.,0.,0.,0.));continue
        if z[0]!=t:continue
        if z[2]<=0:g.append((w,0,0.,0.,0.,0.));continue
        score=raw[y].get(i,{}).get(w)
        if score is None or score[0]!=t:return None
        g.append((w,z[2],z[3],*score[1:]))
    # Exclude multiple-team clocks from fitted rates. Trades can be a distinct audit.
    if not g or len(ts)>1:return None
    return p,team,np.asarray(g),sum(a[2]>0 for a in ss.values())
def target(i,y):
    if (y,i) in bad_snap:return None
    if i not in snap[y]:
        if any(a[1]!=0 for a in raw[y].get(i,{}).values()):return None
        return (0.,0.,0.,0.,0)
    nn=[]; scored=[]; aa=[];bb=[]
    for w,(t,p,n,_) in snap[y][i].items():
        if n<=0:continue
        d=raw[y].get(i,{}).get(w)
        if d is None or d[0]!=t:return None
        nn.append(n);scored.append(d[1]);aa.append(d[2]);bb.append(d[3])
    return sum(scored),sum(nn),sum(aa),sum(bb),len(nn)
def rates(g,age,position,prev):
    n,s,p,a,b=(float(g[:,i].sum()) for i in range(1,6))
    past=prev[2] if prev is not None else None
    last=g[-4:]; last_n=float(last[:,1].sum())
    old_n=float(past[:,1].sum()) if past is not None else 0.
    old_uses=old_n/len(past) if past is not None else 0.
    old_total=float(past[:,3].sum()) if past is not None else 0.
    use_features=[n/len(g),last_n/len(last),old_uses, float((g[:,1]>0).mean()), float((last[:,1]>0).mean()),float(g[:,2].std()),age,max(age-29,0)]
    return dict(X=use_features,n=n,p=p,a=a,b=b,w=len(g),prior_n=old_n,prior_p=old_total,prior_use=old_uses,
        avail=int((g[:,1]>0).sum()),last_uses=last_n/len(last),last_share=float(last[:,2].mean()),
        active_share=float(g[g[:,1]>0,2].mean()) if n else 0.,age=age,pos=position)
def cov(y):
    out=[]
    for i in snap[y]:
        z=profile(i,y,14)
        if z is None or z[3]<3:continue
        a=bdays(i,y)
        if not np.isfinite(a) or not 19<=a<=44:continue
        p=z[0]; ytrue=target(i,y+1) if y<2025 else None
        if y<2025 and ytrue is None:continue
        out.append(dict(i=i,y=y,T=ytrue,**rates(z[2],a,p,profile(i,y-1,wk_max[y-1]))))
    return out
ds={y:cov(y) for y in [2020,2021,2022,2023,2024]}
future=cov(2026)
def pooled(rows):
    return {p:(sum(z['a'] for z in rows if z['pos']==p)/sum(z['n'] for z in rows if z['pos']==p),
               sum(z['b'] for z in rows if z['pos']==p)/sum(z['n'] for z in rows if z['pos']==p)) for p in P}
def calc(z,models,pools,predict_use=True,big=1,manual_absence=None):
    p=z['pos'];u=z['X'];n=z['n']
    a,b=pools[p]; ta=(z['a']+250*a)/(n+250); tb=(z['b']+650*b)/(n+650)
    proj=float(models[p].predict([u])[0]) if manual_absence is None else manual_absence
    proj=float(np.clip(proj,0,80)); return {'next_points':17*proj*(ta+big*tb),'next_snaps_per_game':proj,
       'tackle_pts_per_100':100*ta,'volatile_pts_per_100':100*tb}
def train(r):
    return {p:make_pipeline(StandardScaler(),Ridge(alpha=28)).fit([z['X'] for z in r if z['pos']==p],
             [z['T'][1]/17 for z in r if z['pos']==p]) for p in P}
def pair(y,x):
    a,b=np.triu_indices(len(x),1)
    yy=np.sign(np.round(y[a]-y[b],7)); xx=np.sign(np.round(x[a]-x[b],7))
    ok=yy!=0
    return float(np.mean(np.where(yy[ok]==xx[ok],1.,np.where(xx[ok]==0,.5,0.))))
def eval_pos(rows,p,model,mu,new_role=False):
    rows=[z for z in rows if z['pos']==p and (not new_role or z['avail']>=8 and z['prior_use']<=.30*65 and z['last_share']>=.45)]
    if len(rows)<5:return None
    actual=np.array([z['T'][0] for z in rows])
    cs=[calc(z,model,mu) for z in rows]
    t={'floor_analogue':np.array([.15*(1 if 24<=z['age']<=28 else .84 if 22<=z['age']<31 else .70) for z in rows]),
       'snap_only':np.array([z['last_share'] for z in rows]),'current_LOG_points_per_team_game':np.array([z['p']*17/z['w'] for z in rows]),
       'component_model':np.array([r['next_points'] for r in cs])}
    out={k:{'pair':round(pair(actual,v),4),'MAE':round(float(np.mean(abs(actual-v))),3) if k not in ('floor_analogue','snap_only') else None} for k,v in t.items()}
    a=np.array([z['T'][1]/17 for z in rows]);pred=np.array([r['next_snaps_per_game'] for r in cs])
    out['component_model']['snap_MAE']=round(float(np.mean(abs(a-pred))),3)
    out['snap_only']['snap_MAE']=round(float(np.mean(abs(a-np.array([z['last_uses'] for z in rows])))),3)
    # Paired observations clustered by player; one pre-cut origin per evaluation.
    delta=abs(actual-t['component_model'])-abs(actual-t['current_LOG_points_per_team_game'])
    rng=np.random.default_rng(112); boots=rng.choice(delta,size=(2500,len(delta)),replace=True).mean(axis=1)
    out['component_model']['MAE_delta_interval_vs_ppg']=list(map(float,np.quantile(boots,[.025,.975])))
    return {'count':len(rows),'metrics':out}
hold=[]
for Y in [2022,2023,2024]:
    fit=[z for k,r in ds.items() if k+1<Y for z in r]
    mo,po=train(fit),pooled(fit)
    hold.append({'origin':Y,'train_origins':list(range(2020,Y-1)),
        'all':{p:eval_pos(ds[Y],p,mo,po) for p in P},'newer_role':{p:eval_pos(ds[Y],p,mo,po,True) for p in P}})
fit=[z for v in ds.values() for z in v];models,pools=train(fit),pooled(fit)
ctr={x['id']:x for x in json.load(open(D/'ALL_POSITION_VALUE_REVIEW_DEC21.json'))['final_heavy_IDP_stress']['pilot']}
curW={i: x for i,x in cur.items() if x['pos'] in P and i in byid and byid[i]['key']==x['key']}
bridge={r['sleeper_id']:r for r in json.load(open(D/'ALL_PLAYER_INPUTS_W14_DEC21.json'))['football_inputs']}
scenario={}
for z in future:
    i=z['i']
    # Predict in the observed football role but compare internal quotes only at exact LOG eligibility.
    q=curW.get(i); x=bridge.get(i,{})
    if q and (z['pos']==q['pos'] or
        (x.get('role_receipt')=='explicit_Sleeper_LOG_eligibility_NFL_model_role_preserved' and
         x.get('NFL_model_position')==z['pos'] and x.get('LOG_position')==q['pos'] and x.get('key')==q['key'])):
        scenario[i]=(z,calc(z,models,pools))
def peer_quote(i,estimate):
    z,_=scenario[i]
    candidates=[]
    for a,(x,v) in scenario.items():
        base=curW[a]
        if a==i or base['pos']!=curW[i]['pos'] or x['avail']<8 or abs(x['age']-z['age'])>4 or base['raw'] is None or base['raw']<=.15 or base['anchor'] is not None:continue
        d=((abs(v['next_points']-estimate)/30)**2 + (abs(x['age']-z['age'])/3)**2)**.5
        candidates.append((d,a,int(base['fv']),v['next_points']))
    candidates.sort()
    near=candidates[:7]
    if len(near)<5:return None
    fv=np.array([r[2] for r in near]);w=np.array([1/(1+r[0]**2) for r in near]); vv=sorted(zip(fv,w));tw=sum(w)
    def quantile(q):return int(next(v for j,(v,_) in enumerate(vv) if sum(t for _,t in vv[:j+1])/tw>=q))
    return {'center':quantile(.5),'spread':[quantile(.25),quantile(.75)],
        'neighbors':[dict(i=i,player=curW[i]['key'],fv=f,forecast=round(p,2)) for _,i,f,p in near]}
def monotone_quote(i,estimate):
    z,_=scenario[i]
    peers=[]
    for a,(x,v) in scenario.items():
        q=curW[a]; gap=abs(x['age']-z['age'])
        if a==i or q['pos']!=curW[i]['pos'] or x['avail']<8 or gap>4 or q['raw'] is None or q['raw']<=.15 or q['anchor'] is not None:continue
        peers.append((v['next_points'],q['fv'],np.exp(-gap/3)))
    if len(peers)<12:return None
    xx,yy,ww=np.array(peers).T
    a,b=sorted(xx)[1],sorted(xx)[-2]
    if not a<=estimate<=b:return None
    m=IsotonicRegression(out_of_bounds='nan').fit(xx,np.log(yy),sample_weight=ww)
    return int(round(np.exp(m.predict([estimate])[0])))
def eligible(i):
    q=curW[i];z=scenario.get(i);status=cache.get(i,{})
    if q['anchor'] is not None:return 'owner_pin'
    if q['raw'] is not None and q['raw']>.15:return 'existing_measured_production_hold'
    if z is None:return 'unmatched_historical_role_or_exact_receipt'
    if status.get('active') is not True or status.get('status')!='Active' or status.get('injury_status'):return 'availability_unverified_or_flagged'
    z=z[0]
    if z['avail']<8 or z['last_share']<.45:return 'small_sample_or_unclear_recent_workload'
    return 'measured_football_scenario_only'
cases=[]
for i,q in sorted(curW.items()):
    if not (q['raw'] is None or q['raw']<=.15 or q['productionMultiplier']<=.15 or i in ('4118','11752')):continue
    e=eligible(i)
    row={'id':i,'key':q['key'],'pos':q['pos'],'live':q['fv'],'status':e,'existing_heavy_pilot':ctr.get(i,{}).get('shadow')}
    z0=scenario.get(i)
    if z0 is not None:
        z,v=z0
        row['W14']={k:z[k] for k in ('pos','avail','active_share','last_share','age','last_uses','prior_use')}
        row['forecast']=v
        row['ev_sensitivity']={s:calc(z,models,pools,big=big,manual_absence=v['next_snaps_per_game']*wl)['next_points'] for s,wl,big in [('lower_workload_and_big_plays',.75,.50),('central',1.,1.),('higher_workload',1.15,1.)]}
        if e=='measured_football_scenario_only' or i in ('4118','11752'):
            row['internal_pricing_peer_sensitivity']={s:peer_quote(i,v) for s,v in row['ev_sensitivity'].items()}
            row['monotone_internal_quote_diagnostic']={s:monotone_quote(i,v) for s,v in row['ev_sensitivity'].items()}
    cases.append(row)
# Concrete playing-time cases based on actual opportunity, separate from endogeneity of why a teammate missed.
i='11752'; z,_=scenario[i]
row=next(x for x in cases if x['id']==i)
trot=snap[2026][i]; baun=snap[2026]['6815']; ji=snap[2026]['12566']
both=[w for w in range(1,15) if baun.get(w,[None,None,0])[2]>0 and ji.get(w,[None,None,0])[2]>0]
one=[w for w in range(1,15) if w not in both and w in trot and w!=13]
row['role_context']={'both_competitors_played':[[w,trot[w][3]] for w in both],
 'at_least_one_competitor_absent_in_Trotter_appearances_ex_W13_concussion':[[w,trot[w][3]] for w in one]}
row['role_conditioned_pricing']={}
# Fraction of game controlled by Trotter in these two observed regimes, scaled by 65 average snaps per game.
for q in (.0,.25,.50,.75,1.0):
    share=(1-q)*np.mean([trot[w][3] for w in both])+q*np.mean([trot[w][3] for w in one])
    val=calc(z,models,pools,manual_absence=float(share*65))['next_points']
    row['role_conditioned_pricing'][str(q)]={'share':float(share),'points':val,'anchors':peer_quote(i,val),'monotone_diagnostic':monotone_quote(i,val)}
calibration={}
for pos in P:
    rows=[]
    for i,(z,v) in scenario.items():
        q=curW[i]
        if q['pos']!=pos or z['avail']<8 or q['raw'] is None or q['raw']<=.15 or q['anchor'] is not None:continue
        est=monotone_quote(i,v['next_points'])
        if est is not None:rows.append((q['fv'],est))
    a,b=np.array(rows).T
    calibration[pos]={'loo_n':len(a),'MAE_FV':float(np.mean(abs(a-b))),
       'median_abs_relative_error':float(np.median(abs(a-b)/a)),
       'within_20_percent':float(np.mean(abs(a-b)/a<=.20)),
       'rank_corr':float(spearmanr(a,b).statistic)}
def young_lb_durability(origins):
    # Athletes age 22–27, at least eight defensive games, recent share >=45%
    # at W14. Low prior use is defined before forecast outcomes. Keep first
    # admissible season per athlete in each cohort for pooled Wilson intervals.
    from math import sqrt
    cuts=((550,9),(650,10),(725,11))
    def summarize(rows):
        if not rows:return None
        out={'n':len(rows),'median_next_snaps':float(np.median([r['T'][1] for r in rows])),
          'next_snaps_quartiles':list(map(float,np.quantile([r['T'][1] for r in rows],[.25,.75]))),
          'median_next_points':float(np.median([r['T'][0] for r in rows])),
          'next_points_quartiles':list(map(float,np.quantile([r['T'][0] for r in rows],[.25,.75]))),'role_persistence':{}}
        for snaps,games in cuts:
            n=len(rows); k=sum(r['T'][1]>=snaps and r['T'][4]>=games for r in rows); p=k/n
            q=1.959963984540054; d=1+q*q/n
            center=(p+q*q/(2*n))/d; rad=q*sqrt(p*(1-p)/n+q*q/(4*n*n))/d
            out['role_persistence'][f'{snaps}_snaps_and_{games}_games']={
                'n':n,'hit':k,'fraction':p,'Wilson95':[max(0.,center-rad),min(1.,center+rad)]}
        return out
    out={}
    for label,select in [('newer_role',lambda x:x['prior_use']<=.30*65),
                         ('incumbent_role',lambda x:x['prior_use']>=.55*65)]:
        by={}
        for y in (2022,2023,2024):
            by[y]=[r for r in origins[y] if r['pos']=='LB' and 22<=r['age']<=27 and
              r['avail']>=8 and r['last_share']>=.45 and select(r)]
        unique={}
        for group in by.values():
            for r in group:unique.setdefault(r['i'],r)
        out[label]={'by_origin':{y:summarize(rows) for y,rows in by.items()},'pooled_first_origin_per_player':summarize(list(unique.values()))}
    return out

role_ledger={}
for name,weeks in [('both',both),('one_out_excluding_W13',one)]:
    rr=[raw[2026]['11752'][w] for w in weeks]
    share=np.array([trot[w][3] for w in weeks]); score=np.array([x[1] for x in rr]); rng=np.random.default_rng(81214)
    idx=rng.integers(len(weeks),size=(10000,len(weeks)))
    role_ledger[name]={'n':len(rr),'mean_LOG':float(np.mean(score)),
      'snap_count':sum(trot[w][2] for w in weeks),'sum_LOG':sum(x[1] for x in rr),
      'conditional_role_mean_sensitivity':list(map(float,np.quantile(np.mean(share[idx],axis=1),[.025,.975]))),
      'conditional_point_mean_sensitivity':list(map(float,np.quantile(np.mean(score[idx],axis=1),[.025,.975])))}

row['role_scoring_splits']=role_ledger
print(json.dumps({'status':'research_only_do_not_publish_prices','origins':{y:len(d) for y,d in ds.items()},'held_out':hold,'young_LB_volume_durability':young_lb_durability(ds),
 'current_exact_position_or_audited_bridge':len(scenario),'internal_quote_calibration_not_real_trade_validation':calibration,'cases':cases},indent=None,allow_nan=False))
