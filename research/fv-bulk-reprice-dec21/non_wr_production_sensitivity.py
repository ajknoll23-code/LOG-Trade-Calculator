"""Adverse same-player production checks, not a release calibration."""
from argparse import ArgumentParser
from pathlib import Path
import gzip,json
import numpy as np
import pandas as pd
from evaluate import shared_clocks  # shared frozen model module path
from exact import prep_schedule,team
from score_check import identity

NON_WR=('RB','TE','DL','LB','DB','WR')
REFERENCE={'RB':11.19091,'TE':7.25,'DL':10.,'LB':11.04545,'DB':11.04545,'WR':11.19091}
CAP=.15

def trim_and_shrink(g,other,up,rep,td_factor=.5,stress=.10,variance_col='not_pass_TD_points'):
    p=g.points.to_numpy(dtype=float)-(1-td_factor if up else 0)*g[variance_col].to_numpy(dtype=float)
    pn=other.points.to_numpy(dtype=float)-(1-td_factor if up else 0)*other[variance_col].to_numpy(dtype=float)
    p=np.sort(p)
    p=p[:-2] if up else p[2:]
    prior_n=min(len(pn),4)
    scored=(p.sum()+pn.mean()*prior_n)/(len(p)+prior_n) if prior_n else p.mean()
    stressed=rep*(1+stress if up else 1-stress)
    candidate=float(np.clip(-.10+.75*scored/stressed,.15,1.55))
    return scored,candidate

def bootstrap(g,prior,up,rep,raw,n=3000,seed=21417,variance_col='not_pass_TD_points'):
    early=g[g.week.le(7)]
    late=g[g.week.gt(7)]
    if min(len(early),len(late))<2:return None
    rng=np.random.default_rng(seed)
    def points(x):
        return x.points.to_numpy(dtype=float)-(0.5 if up else 0)*x[variance_col].to_numpy(dtype=float)
    sample=np.concatenate([rng.choice(points(t),(n,len(t)),replace=True) for t in (early,late)],axis=1)
    sample.sort(axis=1)
    sample=sample[:,:-2] if up else sample[:,2:]
    prior_wt=min(len(prior),4)
    extra=float(points(prior).mean())*prior_wt if prior_wt else 0
    stressed=(sample.sum(axis=1)+extra)/(sample.shape[1]+prior_wt)
    z=np.clip(-.10+.75*stressed/(rep*(1.1 if up else .9)),.15,1.55)
    return float(np.mean((z-raw)*(1 if up else -1)>0))

def raw_ledger(data,y,limit,exact,scoring):
    schedule=prep_schedule(data/'games.csv',14)
    elig={k:v for k,v in exact.items()}
    rows=[]
    for w in range(1,limit+1):
        with gzip.open(data/'raw'/f'{y}-{w}.json.gz','rt') as h:records=json.load(h)
        for x in records:
            k=str(x.get('player_id') or '')
            if k not in elig or str(x.get('season'))!=str(y) or x.get('week')!=w or x.get('season_type')!='regular' or x.get('category')!='stat':
                continue
            t=team(x.get('team'));sch=schedule.get((y,w,t))
            if sch is None or sch[:2]!=(team(x.get('opponent')),x.get('date')):continue
            d=x.get('stats') or {}
            p=sum(d.get(k,0)*v for k,v in scoring.items())
            td=sum(d.get(k,0)*v for k,v in scoring.items() if k.endswith('_td') and k!='pass_td')
            # Keep solo and assisted tackles intact. Volatile credit is
            # whatever the exact LOG settings actually score for these plays.
            major=sum(d.get(k,0)*v for k,v in scoring.items() if k.startswith(('idp_','def_')) and
                any(tag in k for tag in ('sack','qb_hit','tkl_loss','int','pass_def','fum','_td','safety','blk','pd')))
            rows.append({'id':k,'week':w,'team':t,'game_id':sch[2],'points':p,
                         'not_pass_TD_points':td,'major_defense_play_credit':major})
    o=pd.DataFrame(rows).drop_duplicates()
    # Explicitly reject conflicting player-game receipts.
    return o[~o.duplicated(['id','week'],False)].copy()

def main():
    p=ArgumentParser()
    for k in ('data','board','scoring','positions_review','base_raw','out'):p.add_argument(k,type=Path)
    p.add_argument('--runtime-floor-only',action='store_true')
    p.add_argument('--heavy-defensive-stress',action='store_true')
    a=p.parse_args()
    bundle=json.loads(a.board.read_text()); assert bundle['through_completed_week']==14
    eligible={r['sleeper_id']:r for r in bundle['football_inputs'] if r['LOG_position'] in NON_WR}
    drifts=json.loads(a.positions_review.read_text())['position']
    cases=[r for pos,x in drifts.items() if pos in NON_WR for r in x['cases']]
    base={r['id']:r for r in json.loads(a.base_raw.read_text()) if r['id'] is not None}
    raw_floor_count={}
    if a.runtime_floor_only:
        from collections import Counter
        low={i:r for i,r in base.items() if r['runtimeOnly'] and r['anchor'] is None and r['productionMultiplier']==.15}
        raw_floor_count=dict(Counter(r['pos'] for r in low.values()))
        cases=[dict(id=i,key=f['key'],pos=f['LOG_position'],NFL_model_position=f['NFL_model_position'],
                    direction='higher',market_status='exact ID and official scoring proof; market is not a condition')
               for i,f in eligible.items() if i in low and f['active_games']['completed_weeks_to_date']>=8
                 and f['offensive_or_defensive_snap_share']['recent']>=.45 and f['weeks_since_verified_game']<=2]
    else:
        cases=[x for x in cases if x['pos']!='WR']
    scoring=json.loads(a.scoring.read_text())['scoring_settings']
    ids=identity(a.data).set_index('sleeper_id')
    narrow={c['id']:ids.loc[c['id'],'pfr_id'] for c in cases if c['id'] in ids.index}
    snap={}
    raw={}
    for y,w in ((2025,18),(2026,14)):
        raw[y]=raw_ledger(a.data,y,w,narrow,scoring)
        t=pd.read_csv(a.data/f'snap-{y}.csv',low_memory=False,dtype={'pfr_player_id':str})
        t=t[t.game_type.eq('REG')&t.week.le(w)].copy()
        t['team']=t.team.replace({k:team(k) for k in t.team.unique()})
        snap[y]=t
    res=[]
    for c in cases:
        key=c['id'];pos=c['pos'];up=c['direction']=='higher'
        if key not in eligible or key not in narrow or key not in base:continue
        prim=base[key]
        if prim['anchor'] is not None or prim['pos']!=pos or prim['key']!=c['key']:continue
        # An exact runtime floor is not evidence of low production. Include
        # it solely as a comparison if we can independently prove the real
        # scoring and unit-snap history below. Never infer a production value
        # from being listed as a starter or from the fantasy position alone.
        measured_baseline=prim['raw']
        absent_raw=measured_baseline is None
        if absent_raw and prim['runtimeOnly'] and prim['productionMultiplier']==.15:
            measured_baseline=.15
        if not measured_baseline or measured_baseline<.15:continue
        # Measure playing time using the correct unit (not the NFL label
        # on an explicitly verified LOG EDGE), and require exact scores.
        units='offense_snaps' if pos in ('RB','TE') else 'defense_snaps'
        def pool(y):
            s=snap[y][snap[y].pfr_player_id.eq(narrow[key])&snap[y][units].gt(0)]
            if not len(s):return s.iloc[:0].assign(points=[],not_pass_TD_points=[],major_defense_play_credit=[])
            gg=s[['week','team','game_id',units]].merge(raw[y][raw[y].id.eq(key)],validate='one_to_one',on=['week','team','game_id'])
            return gg if len(gg)==len(s) else gg.iloc[:0]
        recent=pool(2026);old=pool(2025)
        if len(recent)<8 or recent.week.gt(10).sum()<3:continue
        rep=REFERENCE[pos];up=bool(up)
        discount='major_defense_play_credit' if a.heavy_defensive_stress and pos in ('DL','LB','DB') else 'not_pass_TD_points'
        values={}
        for name,adjust in [('adverse10',.10),('adverse20',.20)]:
            ppg,z=trim_and_shrink(recent,old,up,rep,stress=adjust,variance_col=discount)
            values[name]={'shadow_ppg':round(ppg,4),'raw_target':round(z,7),
                          'direction_holds':bool((z-measured_baseline)*(1 if up else -1)>0)}
        score=bootstrap(recent,old,up,rep,measured_baseline,variance_col=discount)
        candidate=values['adverse10']['raw_target']
        new=measured_baseline+float(np.clip((candidate-measured_baseline)/3,-CAP*measured_baseline,CAP*measured_baseline))
        quote=int(round((new/measured_baseline)*prim['fv']))
        better=all(x['direction_holds'] for x in values.values()) and score is not None and score>=.95 and abs(new/measured_baseline-1)>=.05
        res.append({'id':key,'player':c['key'],'LOG_pos':pos,'NFL_model_pos':c['NFL_model_position'],'quote':prim['fv'],
          'has_missing_original_production_input':absent_raw,'raw_baseline':measured_baseline,'raw_began_at_floor':measured_baseline==.15,'direction':c['direction'],'external_context':c['market_status'],'n2026':len(recent),'n2025':len(old),
          'verified_ppg':round(float(recent.points.mean()),4),'prior_ppg':round(float(old.points.mean()),4) if len(old) else None,
          'estimated_if_production_only_at_most_15pct':quote,'raw_input_shadow':round(new,7),
          'retained_after_adverse_checks':better,'bootstrap_signed_fraction':score,'stress':values})
    res.sort(key=lambda x:(x['LOG_pos'],not x['retained_after_adverse_checks'],-abs(x['estimated_if_production_only_at_most_15pct']-x['quote'])))
    a.out.write_text(json.dumps({'status':'directional_review_not_prices','positions':NON_WR,'heavy_defensive_stress':a.heavy_defensive_stress,
      'why_not_QB':'Previously deployed public position replacement constants did not supply a QB input; leave QB on separate scoring and starting-role assessment.',
      'reference_from_older_release':REFERENCE,'floor_diagnostic':a.runtime_floor_only,
       'canonical_runtime_floor_rows_all_positions':raw_floor_count,'screened_cases_count':len(cases),'cases':res},indent=2,allow_nan=False)+'\n')
    for pos in NON_WR:
        a0=[r for r in res if r['LOG_pos']==pos and r['retained_after_adverse_checks']]
        print(pos,len(a0),[(r['player'],r['direction'],r['quote'],r['estimated_if_production_only_at_most_15pct']) for r in a0[:10]])
if __name__=='__main__':main()
