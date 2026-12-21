"""Point-in-time thin-history RB/WR/TE development study; no public value writes."""
import argparse,csv,datetime as dt,gzip,json,math,re,hashlib
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from scipy.stats import spearmanr,rankdata

POSITIONS=('RB','WR','TE')
TEAM={'LA':'LAR','JAC':'JAX','WSH':'WAS','OAK':'LV','SD':'LAC','STL':'LAR'}
CUTOFF=14
YEARS=tuple(range(2018,2027))
# Prior season completed before checkpoint; 2022 descriptive validation;
# 2023→2024 and 2024→2025 are two untouched full next-season windows.
TRAIN=tuple(range(2018,2022))
VALID=2022
HOLD=(2023,2024)
FIELDS={'base':['draft_known','log_draft','age_known','age','prior_games','prior_pts_team','prior_snap_mean','current_week'],
        'volume':['explicit_recent_games','positive_n','snap_share_total','snap_recent','rush_active_game','targets_active_game'],
        'score':['ppg_all_team','ppg_recent_calendar','pp100_shrunk','eff_delta_shrunk'],
        'avail':['days_since','missed_total_game_receipts','data_coverage']}
MODES=('prior','volume','production','combined')
ALPHAS=(2,12,45,150)
def csvin(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def load(p):return json.loads(p.read_text())
def season_limit(y):return CUTOFF if y==2026 else 17 if y<=2020 else 18
def tm(t):return TEAM.get(t,t)
def same(xs):
    a={x for x in xs if x is not None and x!=''}
    return next(iter(a)) if len(a)==1 else None
def mean(xs):return sum(xs)/len(xs) if len(xs) else 0.
def score(st,w):return sum(st.get(k,0)*v for k,v in w.items())
def cut_source(directory,study):
    game={}; by_team=defaultdict(list)
    for row in csvin(directory/'games.csv'):
        y=int(row['season']); w=int(row['week'])
        if y not in YEARS or row['game_type']!='REG' or w>season_limit(y):continue
        if not row['home_score'] or not row['away_score']:
            # Officially abandoned and not replayed.
            if (y,w,tm(row['away_team']),tm(row['home_team']))==(2022,17,'BUF','CIN'):continue
            raise AssertionError('unplayed historical fixture '+row['game_id'])
        for a,b in [('away_team','home_team'),('home_team','away_team')]:
            t,o=tm(row[a]),tm(row[b]); k=(y,w,t); item=(o,row['gameday'],row['game_id'],row['pfr'])
            assert k not in game,k
            game[k]=item;by_team[y,t].append(w)
    # Unique, bidirectional exact links. Case fallback uses only the reviewed
    # W14 overlay, never overwriting a conflicting vendor link.
    sub=defaultdict(list); rev=defaultdict(set)
    for x in csvin(directory/'identity.csv'):
        i,p=x['sleeper_id'],x['pfr_id']
        if re.fullmatch(r'\d+',i or ''):
            sub[i].append(x)
            if p:rev[p].add(i)
    overlay=load(study/'W14_IDENTITY_OVERLAY_DEC21.json')
    for o in overlay['admitted']:
        i,p=o['sleeper_id'],o['pfr_id']
        if {row['pfr_id'] for row in sub[i] if row['pfr_id']}-{p} or rev[p]-{i}:continue
        sub[i].append({'pfr_id':p,'draft_year':None,'draft_ovr':None,'birthdate':None})
        rev[p].add(i)
    xwalk={}
    for i,ls in sub.items():
        p=same(x['pfr_id'] for x in ls)
        if p and rev[p]=={i}:
            xwalk[p]=(i,same(x['draft_year'] for x in ls),same(x['draft_ovr'] for x in ls),same(x['birthdate'] for x in ls))
    # PFR rows exact edition + both clubs, no accidental bye/DNP duplication.
    snaps={}; raw={}; incomplete={}; stats_receipts={}
    weights=load(study.parent/'player-role-v2/player_role_v2_b41c_league_scoring_snapshot.json')['scoring_settings']
    for y in YEARS:
        ss=defaultdict(dict); clubs=Counter(); snap_duplicates=Counter()
        for x in csvin(directory/f'snap-{y}.csv'):
            w=int(x['week'])
            if x['season']!=str(y) or x['game_type']!='REG' or w>season_limit(y):continue
            t=tm(x['team']); exp=game.get((y,w,t)); p=x['pfr_player_id']
            if exp is None or exp!=(tm(x['opponent']),exp[1],x['game_id'],x['pfr_game_id']):
                raise AssertionError('PFR fixture conflict '+str((y,w,t,x['game_id'])))
            clubs[w,t]+=1
            if not p or p not in xwalk:continue
            number=int(x['offense_snaps']); snap=float(x['offense_pct'])
            assert number>=0 and 0<=snap<=1
            val=(t,x['position'],number,snap)
            if w in ss[p] and ss[p][w]!=val:snap_duplicates[p]+=1
            ss[p][w]=val
        correct={(w,t) for a,w,t in game if a==y}
        assert set(clubs)==correct and min(clubs.values())>=30,(y,len(correct),len(clubs))
        snaps[y]={p:d for p,d in ss.items() if p not in snap_duplicates}
        pp=defaultdict(dict); duplicates=set(); clubs0=Counter(); stale=0
        for w in range(1,season_limit(y)+1):
            with gzip.open(directory/'raw'/f'{y}-{w}.json.gz','rt') as fh:
                for x in json.load(fh):
                    if (str(x.get('season')),x.get('week'),x.get('season_type'),x.get('category'))!=(str(y),w,'regular','stat'):continue
                    t=tm(x.get('team')); source=game.get((y,w,t)); i=str(x.get('player_id') or '')
                    st=x.get('stats') or {}; p=score(st,weights)
                    if not(source and (tm(x.get('opponent')),x.get('date'))==source[:2] and x.get('game_id')):
                        if abs(p)>.011 and re.fullmatch(r'\d+',i):duplicates.add(i)
                        stale+=1;continue
                    clubs0[w,t]+=1
                    if re.fullmatch(r'\d+',i) is None:continue
                    val=(t,p,float(st.get('rush_att',0)),float(st.get('rec_tgt',0)))
                    if w in pp[i] and pp[i][w]!=val:duplicates.add(i)
                    pp[i][w]=val
        assert set(clubs0)==correct and min(clubs0.values())>=16,(y,len(correct),len(clubs0),min(clubs0.values()))
        raw[y]={i:d for i,d in pp.items() if i not in duplicates}
        incomplete[y]=duplicates
        stats_receipts[y]={'teams':len(correct),'scoring_rows':sum(map(len,raw[y].values())),'snap_rows_all':sum(clubs.values()),
             'scoring_players_with_conflict_excluded':len(duplicates),'snap_players_with_conflict_excluded':len(snap_duplicates),
             'rejected_scope_or_fixture_rows':stale}
    return game,by_team,xwalk,snaps,raw,incomplete,stats_receipts

def features(y,pid,pos,at,src):
    game,teams,xwalk,snaps,raw,unsafe,_=src
    i,year,pick,dob=xwalk[pid]
    if i in unsafe[y] or i in unsafe.get(y-1,set()):return
    ss=snaps[y].get(pid,{})
    live=sorted((w,*row) for w,row in ss.items() if w<=at)
    if not live:return
    best=Counter(x[2] for x in live if x[3]>0)
    # Resolve position only as of the checkpoint, no current roster label.
    if not best or best.most_common(1)[0][0]!=pos or best[pos]<.70*sum(best.values()):return
    poslive=[v for v in live if v[2]==pos]; act=[v for v in poslive if v[3]>0]
    if not act or len(poslive)<4:return
    team=poslive[-1][1]
    teamweeks=[w for w in sorted(teams[y,team]) if w<=at]
    if not teamweeks:return
    hist=snaps.get(y-1,{}).get(pid,{})
    old=[v for v in hist.values() if v[1]==pos and v[2]>0]
    if len(old)>6:return # focused thin NFL-history cohort
    raw0=raw[y].get(i,{})
    rawprev=raw.get(y-1,{}).get(i,{})
    if any(raw0[w][0]!=t for w,t,p,n,s in live if w in raw0):return
    if any(rawprev[w][0]!=a[0] for w,a in hist.items() if w in rawprev):return
    # Prior window and current team scheduled denominator. No unobserved
    # snap row is used as zero efficiency. Zero team-game points in an exact
    # full official ledger are included separately from player snap absence.
    active=[(w,n,s,*raw0.get(w,(t,0.,0.,0.))[1:]) for w,t,p,n,s in act]
    recent=teamweeks[-4:]
    prev_pts=sum(r[1] for r in rawprev.values())
    points=sum(a[3] for a in active)
    raw_points=sum(r[1] for w,r in raw0.items() if w<=at)
    current_snaps=sum(a[1] for a in active)
    exp_prior={'RB':.25,'WR':.20,'TE':.14}[pos]
    # Predetermined 200-snap shrinkage, not retuned on held outcomes.
    eff=(points+200*exp_prior)/(current_snaps+200)
    team_appear=sum(w in ss and ss[w][0]==team for w in teamweeks)
    try:
        known=bool(year and pick and 1970<=int(year)<=y and 1<=int(pick)<=300)
        dp=math.log(int(pick)) if known else math.log(140)
    except (ValueError,TypeError):
        known=False;dp=math.log(140)
    try:
        ydate=dt.date.fromisoformat(max(d[1] for (sy,w,_),d in game.items() if sy==y and w==at)); d=dt.date.fromisoformat(dob)
        age=(ydate-d).days/365.2425
        assert 18<=age<=45
        age_known=1
    except (TypeError,ValueError,AssertionError):
        age=25.;age_known=0
    d={
      'id':i,'pfr':pid,'pos':pos,'year':y,'week':at,'team':team,'draft_known':int(known),'log_draft':dp,
      'age_known':age_known,'age':age,'prior_games':len(old),'prior_pts_team':prev_pts/(16 if y-1<=2020 else 17),
      'prior_snap_mean':mean([a[3] for a in old]),'current_week':at,
      'explicit_recent_games':sum(w in ss and ss[w][0]==team for w in recent),'positive_n':len(act),
      'snap_share_total':mean([a[4] for a in poslive]),'snap_recent':mean([ss[w][3] for w in recent if w in ss and ss[w][0]==team]),
      'rush_active_game':mean([a[4] for a in active]),'targets_active_game':mean([a[5] for a in active]),
      'ppg_all_team':raw_points/max(len(teamweeks),len(live)),
      'ppg_recent_calendar':sum(raw0[w][1] for w in recent if w in raw0 and raw0[w][0]==team)/len(recent),
      'pp100_shrunk':100*eff,'eff_delta_shrunk':100*(eff-exp_prior),
      'days_since':7*(at-act[-1][0]),'missed_total_game_receipts':max(0,len(teamweeks)-team_appear),
      'data_coverage':team_appear/len(teamweeks),'explicit_score_active_n':sum(a[0] in raw0 for a in active),
      'raw_active_ppg':points/len(active),'observed_unit_snaps':current_snaps,
      'season_observed_positive':len(act)
    }
    if y+1 in raw:
        if i in unsafe[y+1]:return
        r=raw[y+1].get(i,{})
        norm_games=16 if y+1<=2020 else 17 if y+1<2026 else 14
        d['future']=sum(v[1] for v in r.values())/norm_games
        d['future_receiver']=len(r)
    return d

def make_frame(src):
    _,_,xwalk,snaps,raw,unsafe,_=src
    rows=[]
    for y in YEARS[1:]:
        if y==2026:
            cut=(14,)
        else:
            cut=(6,10,14)
        for pid in sorted(snaps[y]):
            for w in cut:
                s=snaps[y][pid]; p=Counter(v[1] for k,v in s.items() if k<=w and v[2]>0)
                if not p:continue
                pos=p.most_common(1)[0][0]
                if pos not in POSITIONS:continue
                x=features(y,pid,pos,w,src)
                if x:rows.append(x)
    return rows

def columns(kind):
    k={'prior':['base'],'volume':['base','volume','avail'],'production':['base','score','avail'],
       'combined':['base','volume','score','avail']}[kind]
    return [v for i in k for v in FIELDS[i]]
def matrix(r,c):return [[x[k] for k in c] for x in r]
def rawfit(train,kind,alpha,scalemodel=True):
    c=columns(kind)
    model=make_pipeline(StandardScaler(),Ridge(alpha=alpha))
    y=np.array([x['future'] for x in train])
    # Model transformed nonnegative points; rare negative season outcomes
    # are floored for fitting only, not scored as zero.
    model.fit(matrix(train,c),np.log1p(np.clip(y,0,None)))
    return lambda r: np.maximum(0,np.expm1(model.predict(matrix(r,c))))
def acc(z,t):
    z=np.asarray(z); t=np.asarray(t)
    rho=spearmanr(z,t).statistic
    return {'MAE':float(np.abs(z-t).mean()),'RMSE':float(np.sqrt(np.mean((z-t)**2))),
            'rho':float(rho) if math.isfinite(rho) else None,'n':len(t)}
def ci(z,p,t,cluster,seed=8238,n=2000):
    d=np.abs(z-t)-np.abs(p-t)
    uni=sorted(set(cluster)); sums=[]; lengths=[]
    for k in uni:
        ix=np.array([c==k for c in cluster]);sums.append(d[ix].sum());lengths.append(ix.sum())
    rr=np.random.default_rng(seed).integers(0,len(uni),size=(n,len(uni)))
    d2=np.asarray(sums)[rr].sum(axis=1)/np.asarray(lengths)[rr].sum(axis=1)
    return [float(d.mean()),*map(float,np.quantile(d2,[.025,.975]))]
def test(rows):
    results={}; cur={}
    for pos in POSITIONS:
        r=[x for x in rows if x['pos']==pos]
        train=[x for x in r if x['year'] in TRAIN]
        val=[x for x in r if x['year']==VALID]
        assert len(train)>60 and len(val)>30
        # Dev year selects regularization, not model family; future tests
        # report all model families and do not select a winner after the fact.
        a={}
        for k in MODES:
            y=[x['future'] for x in val]
            a[k]=min(ALPHAS,key=lambda v:float(np.abs(rawfit(train,k,v)(val)-y).mean()))
        core=train+val
        fits={k:rawfit(core,k,a[k]) for k in MODES}
        def report(g,primary_cut=None):
            t=np.asarray([x['future'] for x in g])
            z={k:v(g) for k,v in fits.items()}
            z['last_season_only']=np.asarray([x['prior_pts_team'] for x in g])
            z['current_points_only']=np.asarray([x['ppg_all_team'] for x in g])
            o={k:acc(v,t) for k,v in z.items()}
            o['paired_combined_minus_prior']=ci(z['combined'],z['prior'],t,[x['id'] for x in g])
            o['paired_combined_minus_current']=ci(z['combined'],z['current_points_only'],t,[x['id'] for x in g])
            o['observed_following_season']=sum(x['future_receiver']>0 for x in g)
            if primary_cut is not None:
                e=[i for i,x in enumerate(g) if x['week']==primary_cut]
                h=[i for i,x in enumerate(g) if x['week']==primary_cut and x['future_receiver']>0]
                o['W14_only']={k:acc(v[e],t[e]) for k,v in z.items()} if e else None
                o['W14_only_explicit_outcome']={k:acc(v[h],t[h]) for k,v in z.items()} if h else None
            return o
        hold={str(k):report([x for x in r if x['year']==k],14) for k in (*HOLD,2025)}
        now=[x for x in r if x['year']==2026]
        z={k:v(now) for k,v in fits.items()}
        for j,x in enumerate(now):cur[x['id']]=x|{'next_year_points_per_team_game':{k:round(float(y[j]),4) for k,y in z.items()}}
        results[pos]={'sizes':{'train':len(train),'calibration':len(val),'W14_current':len(now)},
                     'frozen_ridge_alpha':a,'full_following_season':{str(k):hold[str(k)] for k in HOLD},
                     '2025_origin_to_partial_2026_sensitivity_not_complete_holdout':hold['2025']}
    return results,cur
def main():
    p=argparse.ArgumentParser()
    for f in ('sources','study','out'):p.add_argument(f,type=Path)
    a=p.parse_args();s=cut_source(a.sources.resolve(),a.study.resolve())
    a.out.mkdir(parents=True,exist_ok=True)
    rows=make_frame(s);z,now=test(rows)
    (a.out/'offense_holdout.json').write_text(json.dumps({'sources':s[-1],'folds':{'training_origin_years':TRAIN,'calibration_origin':VALID,'full_holdouts':HOLD},
      'eligibility':'RB/WR/TE, exact bidirectional identities, >=4 snaps-ledger appearances by checkpoint, some offensive snaps, <=6 prior active offensive games','results':z},indent=2,allow_nan=False)+'\n')
    (a.out/'current_low_history_football.json').write_text(json.dumps(now,indent=2,allow_nan=False)+'\n')
    print(len(rows),len(now))
if __name__=='__main__':main()
