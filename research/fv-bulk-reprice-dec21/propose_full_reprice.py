"""Review-only closed-week pricing shadow; never modifies application inputs or live quotes."""
import argparse,csv,json,math,re
from collections import Counter,defaultdict
from pathlib import Path

POS=('QB','RB','WR','TE','DL','LB','DB','K')
FOCUS={'6794':4239,'6819':2228,'8676':2082,'12492':2565}
ROOM={'QB','LB','K'}
MIN_EFFECT=100
CAP=.12
BROAD='matched_forecast_bounded_test_only'
TROTTER='11752'
SIMPSON='10935'
MCFADDEN='8396'
def load(p):return json.loads(p.read_text())
def metrics(row):
    f=row['next_two_season_LOG_point_forecasts_not_prices']
    return {k:v[0]+.65*v[1] for k,v in f.items()}
def validate_closed_bundle(b,preflight,week,quote_source):
    if (b.get('season'),b.get('through_completed_week'))!=(2026,week):
        raise ValueError('wrong completed input week')
    if week==14 and preflight is None:return
    if (not preflight or preflight.get('consistent_closed_week') is not True or
        (preflight.get('season'),preflight.get('week'))!=(2026,week) or
        preflight.get('official_results_present')!=preflight.get('scheduled_games') or
        not isinstance(preflight.get('scheduled_games'),int) or preflight['scheduled_games']<=0 or
        any(preflight.get(k) for k in ('missing_official_result','completed_club_games_missing_scoring_coverage',
          'completed_club_games_missing_PFR_coverage','conflict_count'))):
        raise ValueError('whole-week coverage not verified')
    if b.get('quote_identity_revision')!=quote_source:
        raise ValueError('compare the same exact quote source')
    for k,z in (('games.csv','games'),('snap-2026.csv','snaps')):
        v=b.get('input_content_hashes',{}).get(k)
        if not isinstance(v,str) or not re.fullmatch(r'[0-9a-f]{64}',v) or v!=preflight.get('source_sha256',{}).get(z):
            raise ValueError('football input and closed-week source mismatch: '+k)
def calculate(root,d,quotes,native,bundle=None,preflight=None,week=14):
    qdoc=load(quotes); base={x['key']:x for x in load(native)}
    q={x['id']:x for x in qdoc['verified_player_quotes']}
    b=load(d/'ALL_PLAYER_INPUTS_W14_DEC21.json') if bundle is None else bundle
    validate_closed_bundle(b,preflight,week,qdoc['pinned_git_source'])
    fixtures=load(d/'ALL_POSITION_VALUE_REVIEW_DEC21.json')
    f={r['sleeper_id']:r for r in b['football_inputs']}
    actual={r['sleeper_id'] for k in ('other_verified_actuals_no_forecast','kicker_actuals') for r in b[k]}
    excluded={r['sleeper_id']:r.get('reason','insufficient verified inputs') for r in b['excluded_with_reason']}
    assert len(base)==qdoc['runtime_quote_count'] and len(q)==b['exact_quotes']
    assert len(f)==b['model_input_rows'] and not set(f)&actual
    cache=load(root/'data/players_cache.json')['players']
    site=(root/'index.html').read_text()
    published=json.loads(re.search(r'const TRADE_FV_EVIDENCE_V1 = Object.freeze\((\{[^\n]+\})\);',site)[1])
    pilot={x['id']:x for x in fixtures['final_heavy_IDP_stress']['pilot']}
    wider={x['id']:x for x in fixtures['tested_35_pct_cap']}
    top={}
    for p in POS:
        v=sorted((x['fv'] for x in base.values() if x['pos']==p),reverse=True)
        top[p]=v[11] if len(v)>11 else 0
    for id in set(f)|actual|set(FOCUS)|set(pilot):
        assert id in q and base[q[id]['key']]['id']==id
    for id,r in f.items():
        assert (q[id]['key'],q[id]['pos'])==(r['key'],r['LOG_position'])
    comp=[q[x]['fv'] for x in (SIMPSON,MCFADDEN)]
    comp_ok=all(q[x]['pos']=='LB' and f.get(x,{}).get('LOG_position')=='LB' and base[q[x]['key']]['raw'] for x in (SIMPSON,MCFADDEN))
    if week==14:assert comp_ok
    # Smaller current-role comp, no premium before durability is known.
    trot=min(comp)
    rows=[]
    for k,r in sorted(base.items(),key=lambda t:(POS.index(t[1]['pos']),-t[1]['fv'],t[0])):
        id,pos,v=r['id'],r['pos'],r['fv']; old=v
        m=f.get(id); c=cache.get(id,{})
        exact=id in q and q[id]['key']==k and q[id]['pos']==pos and q[id]['fv']==v
        origin=published.get(k)
        updated=bool(origin and origin[0]==id and origin[3]!='w6')
        alt=None; low=None; high=None
        if not exact: why='identity_not_safe'
        elif r['anchor'] is not None: why='owner_pin_unchanged'
        elif week>14 and (id in FOCUS or id in pilot) and (not m or (id==TROTTER and not comp_ok)):
            why='named_case_missing_completed_inputs'
        elif id==TROTTER:
            assert r['raw'] is None and r['runtimeOnly'] and v==pilot[id]['old'] and m
            v=trot;low=1394;high=comp[1];alt=wider[id]['shadow'];why='documented_floor_gap_role_comp'
        elif id in FOCUS:
            assert r['raw'] is not None
            v=FOCUS[id]; why='individual_offense_review_market_and_model'
        elif id in pilot:
            assert r['raw'] is None and r['runtimeOnly'] and v==pilot[id]['old'] and m
            v=pilot[id]['shadow'];alt=wider[id]['shadow'];why='documented_floor_gap_conservative'
        elif not m:
            why='actual_only_no_dynasty_forecast' if id in actual else 'data_hold'
        elif pos in ROOM:
            why='no_validated_broad_position_shift'
        elif r['raw'] is None or r['productionMultiplier']<=.15:
            why='unvalidated_fallback_kept'
        elif updated:
            why='recently_reviewed_production_do_not_count_twice'
        elif c.get('active') is not True or c.get('status')!='Active' or c.get('injury_status'):
            why='availability_hold'
        elif m['active_games']['prior_season']<6 or m['active_games']['completed_weeks_to_date']<8 or m['weeks_since_verified_game']>2:
            why='short_history_or_recent_absence'
        elif m['role_receipt']!='exact_LOG_position_matches_NFL_model':
            why='cross_role_not_ready_for_price'
        elif pos=='DB' and v>=top[pos]:
            why='top_DB_recent_holdout_guard'
        else:
            z=metrics(m); fixed=z['fixed']
            a=(z['weekly']/fixed,z['two_stage']/fixed) if fixed>0 else (1,1)
            # Require both estimates to agree. Use smaller ratio displacement,
            # with a square root to shrink the result and 12% outer bound.
            ratio=min(a) if min(a)>1 else max(a) if max(a)<1 else 1
            delta=min(CAP,max(-CAP,math.sqrt(max(.01,ratio))-1))
            p=round(old*(1+delta))
            alt=round(old*(1+min(CAP,max(-CAP,math.sqrt(max(.01,sum(a)/2))-1))))
            if abs(p-old)>=max(MIN_EFFECT,.05*old): v=p;why='matched_forecast_bounded_test_only'
            else: why='models_split_or_move_too_small'
        rows.append(dict(id=id,key=k,pos=pos,baseline=old,proposal=v,delta=v-old,reason=why,
                         alternative=alt,unbalanced=v,review_low=low,review_high=high,input_exclusion=excluded.get(id)))
    # A pure production refresh can push nearly every player up against
    # unchanged picks. Keep the broad arm budget-neutral by position; the
    # separately investigated cases still have their explicit net effects.
    # Scale only the larger side down. Remove immaterial rows on that side
    # and reallocate, without raising any original move or changing sign.
    for pos in POS:
        m=[r for r in rows if r['pos']==pos and r['reason']==BROAD]
        up=[r for r in m if r['delta']>0]; down=[r for r in m if r['delta']<0]
        sums=[sum(abs(r['delta']) for r in t) for t in (up,down)]
        if sums[0]==sums[1]:continue
        more,less=(up,down) if sums[0]>sums[1] else (down,up)
        limit=min(sums); considered=more.copy()
        # Keep enough original capacity to balance; prefer the largest
        # original adjustments if spreading thinly would create noise.
        considered.sort(key=lambda r:(-abs(r['delta']),r['key']))
        if limit>=MIN_EFFECT:
            take=min(len(considered),limit//MIN_EFFECT)
            while take>0 and sum(abs(r['delta']) for r in considered[:take])>=limit:
                w=considered[:take]; denom=sum(abs(r['delta']) for r in w)
                n=[limit*abs(r['delta'])//denom for r in w]
                if min(n)>=MIN_EFFECT:break
                take-=1
            else:
                take=0
            if take:
                spare=limit-sum(n)
                order=sorted(range(take),key=lambda i:(-((limit*abs(w[i]['delta']))%denom),w[i]['key']))
                for i in order[:spare]:n[i]+=1
                allocation={r['key']:a for r,a in zip(w,n)}
            else: allocation={}
        else: allocation={}
        for r in more+([] if allocation else less):
            old=r['delta']; a=allocation.get(r['key'],0)
            r['delta']=a if old>0 else -a
            r['proposal']=r['baseline']+r['delta']
            assert abs(r['delta'])<=abs(old)
            if not a:r['reason']='net_budget_held_in_broad_shadow'
        assert sum(r['delta'] for r in m)==0
    assert len(rows)==len(base) and len({r['key'] for r in rows})==len(rows)
    assert all(r['proposal']>0 and (r['id'] in q or r['delta']==0) for r in rows)
    groups=defaultdict(Counter)
    for r in rows:
        g=groups[r['pos']];g['reviewed']+=1;g['changed']+=bool(r['delta'])
        g['up']+=r['delta']>0;g['down']+=r['delta']<0;g['net_change']+=r['delta']
        if r['delta']:g[r['reason']]+=1
    comps=[]
    for id in (TROTTER,SIMPSON,MCFADDEN,'12566','13482'):
        if id not in f:continue
        x=f[id];comps.append(dict(name=x['key'],id=id,quote=q[id]['fv'],age=x['age_years_at_checkpoint'],
           active=x['active_games'],ppg=x['points_per_active_game'],def_snap=x['defensive_snap_share'],forecast=metrics(x)))
    return dict(status='review_only_not_a_release',baseline_main=qdoc['pinned_git_source'],ascertainment=f'completed_week_{week}_only',
        method=f'Prior-year vs W{week} two-model discounted football forecasts, magnitude shrunk and capped for broad arm. Individual WR source and independently verified IDP missing-input arms shown separately. Proposal tested against live quote and package mechanics; not proven accepted prices.',
        trotter_comps=comps,groups=dict(groups),reason_counts=dict(Counter(r['reason'] for r in rows)),rows=rows)
def main():
    p=argparse.ArgumentParser()
    for key in ('root','quotes','native','out','csv'):p.add_argument(key,type=Path)
    p.add_argument('--week',type=int,choices=range(14,19),default=14)
    p.add_argument('--bundle',type=Path)
    p.add_argument('--preflight',type=Path)
    a=p.parse_args()
    if a.week!=14 and (not a.bundle or not a.preflight):p.error('a later week requires the explicit bundle and closed-week proof')
    if a.out.exists() or a.csv.exists() or a.out.resolve()==a.csv.resolve():
        p.error('write only to two new review paths')
    z=calculate(a.root,Path(__file__).parent,a.quotes,a.native,
       load(a.bundle) if a.bundle else None,load(a.preflight) if a.preflight else None,a.week)
    a.out.write_text(json.dumps(z,indent=2,allow_nan=False)+'\n')
    with a.csv.open('w',newline='') as fh:
        w=csv.DictWriter(fh,fieldnames=z['rows'][0],lineterminator='\n');w.writeheader();w.writerows(z['rows'])
    print(json.dumps(z['groups'],indent=2))
if __name__=='__main__':main()
