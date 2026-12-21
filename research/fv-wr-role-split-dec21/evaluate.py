#!/usr/bin/env python3
"""Receiver workload stress: role labels and external markets are not predictors."""
import argparse,csv,io,json,statistics as st,subprocess,hashlib
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random
from datetime import datetime, timezone

URL='https://github.com/nflverse/nflverse-data/releases/download/'
ALIASES={'LA':'LAR','STL':'LAR','SD':'LAC','OAK':'LV','WSH':'WAS','JAC':'JAX'}
FOCUS={'justin jefferson':'6794','nico collins':'7569','michael pittman':'6819'}
def team(t):return ALIASES.get(t,t)
def n(r,k):return float(r.get(k) or 0)
def get(url):return subprocess.check_output(['curl','--retry','2','-fsSL','--max-time','90',url])
def load(b):return list(csv.DictReader(io.StringIO(b.decode('utf8'))))
def digest(b):return hashlib.sha256(b).hexdigest()
LOG={'passing_yards':.04,'passing_tds':4.,'passing_interceptions':-2.,'passing_2pt_conversions':2.,
       'carries':.2,'rushing_yards':.1,'rushing_tds':6.,'rushing_2pt_conversions':2.,
       'receptions':.5,'receiving_yards':.1,'receiving_tds':6.,'receiving_2pt_conversions':2.,
       'fumbles_lost_total':-2.,'special_teams_tds':6.,'fumble_recovery_tds':6.,
       'def_tackles_solo':1.5,'def_tackle_assists':.75,'def_tackles_for_loss':2.,'def_fumbles_forced':3.,
       'def_sacks':3.,'def_qb_hits':2.,'def_interceptions':6.,'def_pass_defended':3.,'def_tds':6.,
       'def_safeties':3.,'fumble_recovery_opp':4.,'def_punt_blocks':6.,'def_pat_blocks':6.,'def_fg_blocks':6.}
def pts(r):
    a=sum(n(r,k)*v for k,v in LOG.items())
    rn=6*n(r,'receiving_tds')+ (3 if n(r,'receiving_yards')>=200 else 2 if n(r,'receiving_yards')>=100 else 0)
    a+=rn-6*n(r,'receiving_tds')
    for k,low,hi in [('passing_yards',300,400),('rushing_yards',100,200)]:
        a+=3 if n(r,k)>=hi else 2 if n(r,k)>=low else 0
    a+=2*(n(r,'def_sacks')>=2)+2*(n(r,'def_pass_defended')>=3)+2*(n(r,'def_tackles_solo')+n(r,'def_tackle_assists')>=10)
    return a,a-rn
def get_season(y,calendar,xw):
    cut=14 if y==2026 else 18
    fixtures={g['game_id']:g for g in calendar if g['season']==str(y) and g['game_type']=='REG'
              and int(g['week'])<=cut and g['home_score'] and g['away_score']}
    expected={k:{team(r['home_team']),team(r['away_team'])} for k,r in fixtures.items()}
    weeks=defaultdict(list)
    for k,teams in expected.items():
        for t in teams:weeks[t].append(int(fixtures[k]['week']))
    bb=get(URL+f'stats_player/stats_player_week_{y}.csv')
    ss=get(URL+f'snap_counts/snap_counts_{y}.csv')
    own={}; target=Counter(); rawtot=Counter(); prolific=Counter(); passers=defaultdict(list)
    for r in load(bb):
        if r['season_type']!='REG' or int(r['week'])>cut:continue
        g,t,p=r['game_id'],team(r['team']),r['player_id']
        assert t in expected[g] and r['week']==fixtures[g]['week']
        key=g,t,p
        assert key not in own
        own[key]=r
        target[g,t]+=n(r,'targets')
        if n(r,'attempts')>0:passers[g,t].append((n(r,'attempts'),p,r['player_display_name']))
        if r['position']=='WR':
            f,m=pts(r);rawtot[p]+=f
            for fn,v in (('t',n(r,'targets')),('p',f),('m',m)):prolific[fn]+=v
    assert {k[0] for k in own}==set(fixtures) and set(target)=={(k,t) for k,v in expected.items() for t in v}
    board=defaultdict(list); both=defaultdict(set); gaps=set(); seen=set()
    for r in load(ss):
        if r['game_type']!='REG' or int(r['week'])>cut:continue
        g,t=r['game_id'],team(r['team'])
        assert t in expected[g] and r['week']==fixtures[g]['week']
        both[g].add(t)
        p=xw.get(r['pfr_player_id'])
        if not p:continue
        v=own.get((g,t,p)); count=int(r['offense_snaps'])
        if not count or (r['position']!='WR' and (not v or v['position']!='WR')):continue
        no_stat=v is None
        if no_stat and (int(r['offense_snaps'])>=30 or float(r['offense_pct'])>=.5):gaps.add(p)
        # Preserve exact, verified participation separately from reported stats. An absent low-snap stat row
        # is only treated as zero scored/targeted action in the full coverage archive, not no game.
        v=v or {}; ident=(g,p)
        assert ident not in seen; seen.add(ident)
        z,m=pts(v)
        dom=max(passers[g,t],default=(0,'',''))
        qb=dom[2] if dom[0]>=.70*sum(v[0] for v in passers[g,t]) and dom[0] else None
        board[p].append({'dominant_passer_70pct_attempts':qb,'week':int(r['week']),'team':t,'snapN':count,'snapShare':float(r['offense_pct']),
            'targets':n(v,'targets'),'teamT':target[g,t],'p':z,'muted':m,'observed_stat_row':not no_stat})
    assert dict(both)==expected
    res=dict(board)
    for p in res:res[p].sort(key=lambda v:v['week'])
    return {'game_count':len(fixtures),'board':res,'weeks':dict(weeks),'gap':gaps,'summary':prolific,
            'totals':rawtot,'source_sha256':{'snaps':digest(ss),'stats':digest(bb)}}
def rec(rows):
    sums={k:sum(v[k] for v in rows) for k in ('targets','p','muted','teamT','snapN')}
    ng=len(rows)
    return {'n':ng,**sums,'snap_fraction':st.fmean(x['snapShare'] for x in rows),
            'ppg':sums['p']/ng,'targets_game':sums['targets']/ng,
            'target_share':sums['targets']/sums['teamT'],
            'targets_per_100_offense_snaps':100*sums['targets']/sums['snapN'],
            'points_per_target':sums['p']/max(1,sums['targets']),
            'points_without_receiving_TD_or_yard_bonus_per_target':sums['muted']/max(1,sums['targets'])}
def safe(old,now):
    return len(old)>=8 and len(now)>=6 and len({x['team'] for x in old})==1 and len({x['team'] for x in now})==1
def mixed(old,now,o,c,base,nh,weight=.65,healthy=False,metric='p',neutral=None,active_now=None):
    # o/c are team games elapsed for the scoped season, not fantasy games ended up playing.
    a,b=rec(old),rec(now)
    avail=1. if healthy else (1-weight)*min(1,a['n']/o)+weight*min(1,(b['n'] if active_now is None else active_now)/c)
    mean=lambda aa,bb:(1-weight)*aa+weight*bb
    shares=mean(a['target_share'],b['target_share'])
    team_t=mean(a['teamT']/a['n'],b['teamT']/b['n']) if neutral is None else neutral
    # Weighted observed opportunity mix, then bring weighted per-target scoring toward target-cohort mean
    seconds=mean(a['targets'],b['targets'])
    rate=(mean(a[metric],b[metric])+25*base)/(seconds+25)
    return {'ppg_given_active':team_t*shares*rate,'availability':avail,'team_targets_given_active':team_t,
            'target_share':shares,'points_per_target_shrunk':rate,'season_points_expected':nh*avail*team_t*shares*rate}
def lex(rows):
    # Same fixed thresholds every origin. Statistical tests do not choose a rank/price rule.
    q=list(rows)
    return {m:{'pp':round(100*comparisons(q,m)[0]/comparisons(q,m)[1],3),'good':comparisons(q,m)[0],
               'pairs':comparisons(q,m)[1],'mae':round(st.fmean(abs(x[m]-x['actual']) for x in q),3)}
            for m in ('prior','current_active_scaled','factorized')}
def sign(a,b):return (a>b)-(a<b)
def comparisons(rows,k):
    z=[]
    for i,a in enumerate(rows):
        for b in rows[i+1:]:
            c=sign(a['actual'],b['actual'])
            if c:
                y=sign(a[k],b[k]);z.append(float(c==y)+.5*float(y==0))
    return sum(z),len(z)
def history(packs):
    out={}
    for y in range(2021,2025):
        h,a,b=(packs[z] for z in (y-1,y,y+1)); rows=[]
        hcut=[(v['p'],v['targets']) for r in a['board'].values() for v in r if v['week']<=14]
        center=sum(v[0] for v in hcut)/sum(v[1] for v in hcut)
        for p,whole in a['board'].items():
            nw=[r for r in whole if r['week']<=14]; pw=h['board'].get(p,[])
            if not safe(pw,nw) or p in h['gap']|a['gap']|b['gap'] or max(x['week'] for x in nw)<12:continue
            o=len(h['weeks'][pw[-1]['team']]); c=sum(w<=14 for w in a['weeks'][nw[-1]['team']])
            z=mixed(pw,nw,o,c,center,17)
            rows.append({'prior':17*min(1,len(pw)/o)*rec(pw)['ppg'],
                         'current_active_scaled':17*min(1,len(nw)/c)*rec(nw)['ppg'],
                         'factorized':z['season_points_expected'],'actual':round(b['totals'].get(p,0.),8)})
        assert len(rows)>=30
        out[y]={'called':len(rows),**lex(rows)}
    return out
def sensitivity(cases,packs,base,market):
    metric=('p','muted')
    f={}
    for name,v in cases.items():
        now=v['current_rows']; prev=v['prior_rows']; recs={}
        for variant in ('actual_times','shared_calendar_without_W13','own_top_game_removed','both_healthy_neutral_team',
                        'healthy_neutral_without_W13','healthy_neutral_two_year_prior','healthy_at_2025_role_and_efficiency'):
            now1=[r for r in now if r['week']!=13] if 'without_W13' in variant else now
            if variant=='own_top_game_removed':now1=list(now);now1.remove(max(now1,key=lambda x:x['p']))
            recs[variant]={}
            two=v['prior2_rows']+prev if 'two_year' in variant else prev
            for met in metric:
                q=mixed(two,now1,17 if two is prev else 34,v['clubW14'],base[met],17,active_now=len(now),
                        weight=0. if 'at_2025' in variant else .65,healthy='healthy' in variant,
                        metric=met,neutral=32 if 'neutral' in variant or 'at_2025' in variant else None)
                if 'healthy_neutral_two_year_prior'==variant:
                    q=mixed(two,now1,34,v['clubW14'],base[met],17,weight=.45,healthy=True,metric=met,neutral=32)
                recs[variant][met]=q
        if name=='michael pittman':
            pre=rec([r for r in now if r['week']<=4])
            post=rec([r for r in now if r['week']>=12])
            old_game_snaps=rec(prev)['snapN']/len(prev)
            f['pittman_pre_post']={'pre_W4_end':pre,'post_W12_start':post,
                                   'same_target_density_and_yield_at_2025_offensive_snaps_per_game':
                                     {'baseline_player_snaps_per_game':old_game_snaps,
                                      'using_pre_IR_density_and_yield_PPG':old_game_snaps*pre['p']/pre['snapN'],
                                      'using_post_IR_density_and_yield_PPG':old_game_snaps*post['p']/post['snapN']}}
        f[name]=recs
    f['jefferson_passer_context']={}
    for person,snap in cases.items():
        now=snap['current_rows']
        seen={r['dominant_passer_70pct_attempts'] for r in now}
        h={}
        for p in sorted(seen,key=lambda x:x or ''):
            z=[r for r in now if r['dominant_passer_70pct_attempts']==p]
            if not z:continue
            h[p or 'no_one_passer_at_70pct']={'weeks':[r['week'] for r in z],**rec(z),
                'omit_W13':rec([r for r in z if r['week']!=13]) if any(r['week']!=13 for r in z) else None}
        f['jefferson_passer_context'][person]=h
    return f
def compare(a,b):
    # Calendar-week block resampling preserves shared weekly game conditions.
    # Missing active rows are excluded from conditional per-game denominators, not set to zero.
    ar={v['week']:v for v in a}; br={v['week']:v for v in b}
    rnd=Random(672397826)
    out={}
    for metr in ('p','muted','targets'):
        d=[]
        for i in range(4096):
            got=[rnd.randrange(1,15) for _ in range(14)]
            x=[ar[w][metr] for w in got if w in ar]; y=[br[w][metr] for w in got if w in br]
            if not x or not y:continue
            d.append(st.fmean(x)-st.fmean(y))
        d.sort()
        out[metr]={'mean_a_minus_b':st.fmean(v[metr] for v in a)-st.fmean(v[metr] for v in b),
                   'fraction_positive':sum(x>0 for x in d)/len(d),
                   'season_resample_interval_95':[d[int(.025*len(d))],d[int(.975*len(d))]],'n_draws':len(d)}
    return out
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('review',type=Path);ap.add_argument('sources',type=Path);ap.add_argument('quotes',type=Path)
    a=ap.parse_args(); r=a.review/'research/fv-bulk-reprice-dec21'
    b=json.loads((r/'ALL_PLAYER_INPUTS_W14_DEC21.json').read_text())
    assert b['through_completed_week']==14
    fq=json.loads(a.quotes.read_text())
    assert fq['pinned_git_source']=='621384bc79e47c7fae27e2c8269ca8b3b54c2541'
    q={x['id']:x for x in fq['verified_player_quotes']}
    identity=load((a.sources/'identity.csv').read_bytes()); pairs=defaultdict(set)
    for x in identity:
        if x['pfr_id'] and x['gsis_id']:pairs[x['pfr_id']].add(x['gsis_id'])
    m={k:next(iter(v)) for k,v in pairs.items() if len(v)==1}
    rev=Counter(m.values()); m={k:v for k,v in m.items() if rev[v]==1}
    calendar=load((a.sources/'games.csv').read_bytes())
    years=list(range(2020,2027))
    with ThreadPoolExecutor(max_workers=7) as x:
        packs=dict(zip(years,x.map(lambda y:get_season(y,calendar,m),years)))
    market=json.loads(get('https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=0.5'))
    mk={str(x['player']['sleeperId']):x['positionRank'] for x in market if x['player']['position']=='WR' and x['player'].get('sleeperId')}
    official={}
    hist=json.loads((a.review/'research/model-history/outcomes/2026.json').read_text())
    for w,o in hist['weeks'].items():
        if int(w)<=14:
            for x in o['players']:
                if x['sleeper_id'] in FOCUS.values():official[x['sleeper_id'],int(w)]=x['fantasy_points']
    bundle={r['key']:r for r in b['football_inputs']}
    cases={}
    for key,sid in FOCUS.items():
        d=bundle[key];pid=d['gsis_id']
        assert d['sleeper_id']==sid and q[sid]['key']==key and q[sid]['pos']=='WR'
        a0=packs[2026]['board'][pid]; pp=packs[2025]['board'][pid]; p2=packs[2024]['board'][pid]
        p3=packs[2023]['board'][pid]
        assert all(z['observed_stat_row'] for z in a0)
        assert len(a0)==d['active_games']['completed_weeks_to_date'] and len(a0)==sum(k[0]==sid for k in official)
        assert all(abs(official[sid,z['week']]-z['p'])<=.01 for z in a0)
        assert abs(rec(a0)['ppg']-d['points_per_active_game']['completed_weeks_to_date'])<.0001
        cl=len(packs[2026]['weeks'][a0[-1]['team']])
        cases[key]={'id':sid,'live_FV':q[sid]['fv'],'FantasyCalc_same_format_WR_rank':mk[sid],
           'recent_w12_14':rec([z for z in a0 if z['week']>=12]),'clubW14':cl,
           'W14samp':rec(a0),'2025samp':rec(pp),'2024samp':rec(p2),'2023samp':rec(p3),'current_rows':a0,'prior_rows':pp,'prior2_rows':p2}
    f={k:packs[2026]['summary'][k]/packs[2026]['summary']['t'] for k in ('p','muted')}
    result={'scope':'research_only_full_W14_cutoff','current_exact_ranks':len(mk),'market_captured_utc':datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'source':{y:{k:packs[y][k] for k in ('game_count','source_sha256')} for y in years},
            'horizon_test':history(packs),'current':cases,'variants':sensitivity(cases,packs,f,mk),
            'jefferson_minus_nico_conditional_week_bootstrap':compare(cases['justin jefferson']['current_rows'],cases['nico collins']['current_rows'])}
    for c in cases.values():
        for k in ('current_rows','prior_rows','prior2_rows'):del c[k]
    print(json.dumps(result,indent=2,allow_nan=False))
if __name__=='__main__':main()
