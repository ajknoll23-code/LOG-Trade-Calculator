#!/usr/bin/env python3
"""Role-label-free QB research. No write to calculator inputs or published quotes."""
import argparse, csv, hashlib, io, json, math, statistics as st, subprocess
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import product
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = 'https://github.com/nflverse/nflverse-data/releases/download/'
AM = {'LA':'LAR','STL':'LAR','SD':'LAC','OAK':'LV','WSH':'WAS','JAC':'JAX'}
NUM = {'passing_yards':.04,'passing_tds':4.,'passing_interceptions':-2.,'passing_2pt_conversions':2.,
       'carries':.2,'rushing_yards':.1,'rushing_tds':6.,'rushing_2pt_conversions':2.,
       'receptions':.5,'receiving_yards':.1,'receiving_tds':6.,'receiving_2pt_conversions':2.,
       'fumbles_lost_total':-2.,'special_teams_tds':6.,'fumble_recovery_tds':6.,
       'def_tackles_solo':1.5,'def_tackle_assists':.75,'def_tackles_for_loss':2.,'def_fumbles_forced':3.,
       'def_sacks':3.,'def_qb_hits':2.,'def_interceptions':6.,'def_pass_defended':3.,'def_tds':6.,
       'def_safeties':3.,'fumble_recovery_opp':4.,'def_punt_blocks':6.,'def_pat_blocks':6.,'def_fg_blocks':6.}
def club(x):return AM.get(x,x)
def n(x,k):return float(x.get(k) or 0)
def ppg(rows):return st.fmean(v[2] for v in rows) if rows else None
def high(rows):return [v for v in rows if v[1]>=.55]
def sha(blob):return hashlib.sha256(blob).hexdigest()
def csvload(data):return list(csv.DictReader(io.StringIO(data.decode('utf8'))))
def get(url):return subprocess.check_output(['curl','--retry','2','-fsSL','--max-time','90',url])
def points(x,td=1.):
    a=sum(n(x,k)*v*(td if k in ('passing_tds','rushing_tds') else 1.) for k,v in NUM.items())
    for k,low,hi in [('passing_yards',300,400),('rushing_yards',100,200),('receiving_yards',100,200)]:
        a+=3 if n(x,k)>=hi else 2 if n(x,k)>=low else 0
    return a+2*(n(x,'def_sacks')>=2)+2*(n(x,'def_pass_defended')>=3)+2*(n(x,'def_tackles_solo')+n(x,'def_tackle_assists')>=10)
def source_board(year,games,key,blobs):
    ss,ps=blobs
    cut=14 if year==2026 else 18
    sched={r['game_id']:r for r in games if int(r['season'])==year and r['game_type']=='REG' and int(r['week'])<=cut
           and r['home_score'] and r['away_score']}
    assert sched
    teams={k:{club(v['home_team']),club(v['away_team'])} for k,v in sched.items()}
    team_weeks=defaultdict(set)
    for g,r in sched.items():
        for t in teams[g]:team_weeks[t].add(int(r['week']))
    sr=[r for r in csvload(ss) if r['season_type']=='REG' and int(r['week'])<=cut]
    assert {r['game_id'] for r in sr}==set(sched)
    for r in sr:assert club(r['team']) in teams[r['game_id']] and r['week']==sched[r['game_id']]['week']
    qb={(r['game_id'],club(r['team']),r['player_id']):r for r in sr if r['position']=='QB'}
    assert len(qb)==sum(r['position']=='QB' for r in sr)
    ssrows=[r for r in csvload(ps) if r['game_type']=='REG' and int(r['week'])<=cut]
    s_teams=defaultdict(set)
    for r in ssrows:
        g=r['game_id']; t=club(r['team'])
        assert g in teams and t in teams[g] and r['week']==sched[g]['week']
        s_teams[g].add(t)
    assert dict(s_teams)==teams
    use=defaultdict(list); missing=set(); nmiss=0; seen=set(); direct=defaultdict(list)
    for r in ssrows:
        s=key.get(r['pfr_player_id'])
        if not s:continue
        g=r['game_id']; t=club(r['team']); sk=(g,t,s)
        if r['position']!='QB' and sk not in qb:continue
        pct=float(r['offense_pct'])
        if pct==0:continue
        assert sk not in seen;seen.add(sk)
        if sk not in qb:
            if pct>=.55:nmiss+=1;missing.add(s)
            continue
        x=qb[sk]
        row=(int(x['week']),pct,points(x),t,points(x,.5),n(x,'attempts')+n(x,'sacks_suffered'))
        use[s].append(row);direct[s].append((row,x))
    report={'games':len(sched),'snap_gaps_with_55pct':nmiss,'scores_sha256':sha(ss),'snap_sha256':sha(ps)}
    totals=defaultdict(float)
    for x in qb.values():totals[x['player_id']]+=points(x)
    return dict(use),dict(direct),dict(team_weeks),report,missing,dict(totals)
def features(prior,cur,prior_team_weeks,current_team_weeks,cut):
    old=high(prior); now=high(r for r in cur if r[0]<=cut)
    if len(now)<8 or len(old)<6:return None
    if cut-max(r[0] for r in now)>2:return None
    oo=st.fmean(r[2] for r in old); nn=st.fmean(r[2] for r in now)
    if len({r[3] for r in now})!=1:return None
    team=now[0][3]; dn=len(set(current_team_weeks[team])&set(range(1,cut+1)))
    prior_teams={r[3] for r in old}
    # Prior splits across clubs complicate the opportunity denominator.
    if len(prior_teams)!=1:return None
    old_games=len(prior_team_weeks[next(iter(prior_teams))])
    assert old_games in (16,17)
    a=min(1.,len(old)/old_games); b=min(1.,len(now)/dn)
    volume=(.3*a+.7*b)*17
    fixed=17*a*oo
    refresh=(.3*oo+.7*nn)*volume
    flat=nn*b*17
    trim=(.3*oo+.7*st.fmean(sorted(r[2] for r in now)[:-2]))*volume
    td=(.3*st.fmean(r[4] for r in old)+.7*st.fmean(r[4] for r in now))*volume
    fixed_td=17*a*st.fmean(r[4] for r in old)
    return {'n_prior':len(old),'n_current':len(now),'prior_ppg':oo,'current_ppg':nn,'forecast_prior':fixed,
            'forecast_current':flat,'forecast_blend':refresh,'forecast_trim2':trim,'forecast_half_td':td,
            'forecast_prior_half_td':fixed_td,'current_share':b,'prior_share':a,'team':team}
def cmp(p,q):return (p>q)-(p<q)
def evals(rows):
    r={}
    for field in ('forecast_prior','forecast_current','forecast_blend','forecast_trim2','forecast_half_td'):
        x=[]; s=0; n=0
        for j,a in enumerate(rows):
            x.append(abs(a[field]-a['actual']))
            for b in rows[j+1:]:
                y=cmp(a['actual'],b['actual'])
                if not y:continue
                z=cmp(a[field],b[field]);s+=1. if y==z else .5 if not z else 0.;n+=1
        r[field]={'mae':round(st.fmean(x),3),'pairs':n,'right':s,'pair_order_pct':round(100*s/n,3)}
    r['n_qbs']=len(rows)
    return r
def compare_ladder(cases, market, all_quote):
    # Preserve the price ladder. Report provider ordering only, not raw scale conversion.
    match={str(x['player']['sleeperId']):(x['positionRank'],x['value'])
           for x in market if x['player']['position']=='QB' and x['player'].get('sleeperId')}
    order=sorted((x for x in all_quote.values() if x['pos']=='QB'),key=lambda x:-x['fv'])
    for v in cases:
        if v['id'] in match:
            p,val=match[v['id']];v['fantasycalc_qb_rank']=p;v['fantasycalc_units']=val
        v['incumbent_exact_qb_rank']=next(i for i,a in enumerate(order,1) if a['id']==v['id'])
    return len(match)
def adjust(f):
    # This is a prospective explicit ceiling, not dollars calibrated out of sample.
    # 0.70/0.30 spans are set before the historical replay; do not pick after testing.
    # Act only on like-signed prior-vs-new comparisons in the base, trimmed and TD stress.
    ratios=[f['forecast_blend']/f['forecast_prior'],
            f['forecast_trim2']/f['forecast_prior'],
            f['forecast_half_td']/f['forecast_prior_half_td']]
    sign=[cmp(a,1.) for a in ratios]
    if sign[0]==0 or len(set(sign))!=1:return 0.,ratios
    q=min(ratios) if sign[0]>0 else max(ratios)
    return min(.12,max(-.12,math.sqrt(q)-1)),ratios
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('review',type=Path);ap.add_argument('sources',type=Path);ap.add_argument('quotes',type=Path)
    a=ap.parse_args(); r=a.review/'research/fv-bulk-reprice-dec21'
    b=json.loads((r/'ALL_PLAYER_INPUTS_W14_DEC21.json').read_text())
    assert b['through_completed_week']==14
    fq=json.loads(a.quotes.read_text())
    assert fq['pinned_git_source']=='621384bc79e47c7fae27e2c8269ca8b3b54c2541'
    q={x['id']:x for x in fq['verified_player_quotes']}
    i=csvload((a.sources/'identity.csv').read_bytes());m={}
    for x in i:
        p,g=x['pfr_id'],x['gsis_id']
        if not p or not g:continue
        m.setdefault(p,set()).add(g)
    m={k:next(iter(v)) for k,v in m.items() if len(v)==1}
    rev=Counter(m.values());m={k:v for k,v in m.items() if rev[v]==1}
    g=csvload((a.sources/'games.csv').read_bytes())
    years=list(range(2020,2027))
    def get_year(y):
        return y,source_board(y,g,m,(get(BASE+f'stats_player/stats_player_week_{y}.csv'),get(BASE+f'snap_counts/snap_counts_{y}.csv')))
    with ThreadPoolExecutor(max_workers=7) as x:
        data=dict(x.map(get_year,years))
    reports={y:d[3] for y,d in data.items()}
    history={}
    for y in range(2021,2025):
        old,cur,tar=data[y-1][0],data[y][0],data[y+1][5]
        skip=set().union(*(data[z][4] for z in (y-1,y,y+1)))
        c=[]
        for pid,now in cur.items():
            if pid in skip:continue
            f=features(old.get(pid,()),now,data[y-1][2],data[y][2],14)
            if f is None:continue
            f['actual']=tar.get(pid,0.)
            c.append(f)
        assert len(c)>=15
        history[y]=evals(c)
    align=[(v['forecast_prior'],v['forecast_blend']) for v in history.values()]
    def delta(draw):
        return 100*sum(b['right']-a['right'] for a,b in draw)/sum(a['pairs'] for a,b in draw)
    z=sorted(delta(sequence) for sequence in product(align,repeat=len(align)))
    variability={'pooled_pair_order_delta_pp':round(delta(align),3),
                 'season_cluster_95_sensitivity_pp':[round(z[int(.025*len(z))],3),round(z[int(.975*len(z))],3)],
                 'unique_seasons':len(align),'meaning':'Exhaustive 4-season block resample; dependence across recurring QBs remains.'}
    current={row['key']:row for row in b['football_inputs'] if row['LOG_position']=='QB'}
    outcome=json.loads((a.review/'research/model-history/outcomes/2026.json').read_text())
    official={(row['sleeper_id'],int(w)):row['fantasy_points'] for w,v in outcome['weeks'].items() if int(w)<=14
              for row in v['players'] if row['model_positions']==['QB']}
    cases=[]
    for key in ('bryce young','tyler shough','cj stroud','sam darnold','cam ward','bo nix','jared goff','brock purdy','baker mayfield','caleb williams'):
        p=current[key];pid=p['gsis_id']; sid=p['sleeper_id'];qq=q[sid]
        assert key==qq['key'] and qq['pos']=='QB'
        fs=data[2026][1][pid]
        paired=[(w,v,official[(sid,w)]) for (w,snap,v,*rest),_ in fs if (sid,w) in official]
        assert len(paired)==len(fs), (key,len(paired),len(fs))
        score={'n_scored_games':len(paired),'n_exact_to_cent':sum(abs(v-x)<.010000001 for w,v,x in paired),
             'max_abs_delta':round(max(abs(v-x) for w,v,x in paired),3),
             'point_differences':[(w,round(v-x,4)) for w,v,x in paired if abs(v-x)>.010000001]}
        old=data[2025][0].get(pid,())
        cur=[(w,snap,official.get((sid,w),p0),t,rh+(official.get((sid,w),p0)-p0),dk)
             for (w,snap,p0,t,rh,dk),row in fs]
        assert pid not in data[2025][4]|data[2026][4]
        f=features(old,sorted(cur),data[2025][2],data[2026][2],14)
        if f is None:continue
        adj,rat=adjust(f)
        cases.append({'key':key,'id':sid,'same_size_FV':qq['fv'],'owner_pinned':qq['anchor'] is not None,'data_match':score,
                      'as_of_W14_frozen_PPG':p['points_per_active_game']['completed_weeks_to_date'],
                      'as_of_W14_snap_pct':p['offensive_or_defensive_snap_share']['completed_weeks_to_date'],
                      'as_of_W14_dropback_share':p['share_team_dropbacks']['completed_weeks_to_date'],
                      **f,'opportunity_ratio_sensitivity':[round(a,6) for a in rat],'shadow_shift_fraction':adj,
                      'formula_shadow_not_production':round(qq['fv']*(1+adj)) if qq['anchor'] is None else qq['fv']})
    raw_m=get('https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=0.5')
    captured=datetime.now(timezone.utc).isoformat(timespec='seconds')
    nn=compare_ladder(cases,json.loads(raw_m),q)
    res={'research_only':True,'partial_W15_excluded':True,'published_baseline':fq['pinned_git_source'],
         'rules':{'min_prior_season_majority_games':6,'min_current_through_W14':8,'latest_current_max_week_gap':2,'majority_threshold':.55,
                  'same_current_team_required':True,'prior_current_weight':[.3,.7]},
         'inputs':reports,'W14_to_Yplus1_fully_observed_football_only':history,'observed_sampling_robustness':variability,
         'live_market_captured_utc':captured,'live_market_QBs':nn,'live_market_sha256':sha(raw_m),'cases':cases}
    print(json.dumps(res,indent=2,allow_nan=False))
if __name__=='__main__':main()
