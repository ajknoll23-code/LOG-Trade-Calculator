"""Complete LOG role pricing and unit snap census. Review-only, no role-to-price mapping."""
import argparse,csv,hashlib,json,re
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean,median
FROZEN_CUT=14
POS=('QB','RB','WR','TE','DL','LB','DB','K')
LABELS=('Elite','Every-Down','Starter','Rotational','Understudy','Depth','Speculative')
LOW={'Rotational','Understudy','Depth','Speculative'}
UNIT={**dict.fromkeys(('QB','RB','WR','TE'),'offense'),**dict.fromkeys(('DL','LB','DB'),'defense'),'K':'st'}
NORMAL={'LA':'LAR','JAC':'JAX','WSH':'WAS','SD':'LAC','OAK':'LV'}
def tm(t):return NORMAL.get(t,t)
def table(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))
def load(p):return json.loads(p.read_text())
def digest(data):return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def unique(a):
    z=set(a)
    return next(iter(z)) if len(z)==1 else None
def official(sources,y,cut):
    schedule={}
    for r in table(sources/'games.csv'):
        if r['season']!=str(y) or r['game_type']!='REG' or int(r['week'])>cut or not r['home_score'] or not r['away_score']:continue
        assert r['game_id'] not in schedule
        schedule[r['game_id']]=(int(r['week']),r['pfr'],frozenset((tm(r['home_team']),tm(r['away_team']))))
    assert schedule and {x[0] for x in schedule.values()}==set(range(1,cut+1))
    ledger=defaultdict(dict);team_games=defaultdict(set); receipts=[]
    for r in table(sources/('snaps.csv' if y==2026 else 'snaps25.csv')):
        if r['season']!=str(y) or r['game_type']!='REG' or int(r['week'])>cut:continue
        g=r['game_id']; w=int(r['week']);team=tm(r['team']);opp=tm(r['opponent']); p=r['pfr_player_id']
        assert p and g in schedule and schedule[g]==(w,r['pfr_game_id'],frozenset((team,opp))) and team!=opp,r
        rec=tuple((int(r[u+'_snaps']),float(r[u+'_pct'])) for u in ('offense','defense','st'))
        assert all(0<=n and 0<=p<=1 and (n!=0 or p==0) for n,p in rec)
        assert w not in ledger[p],(y,p,w)
        ledger[p][w]=(team,*rec)
        team_games[g].add(team)
        receipts.append((p,w,g,team,*rec))
    assert set(team_games)==set(schedule) and all(team_games[g]==schedule[g][2] for g in schedule)
    return dict(ledger),dict(game_count=len(schedule),player_game_count=len(receipts),checksum=digest(sorted(receipts)))
def crosswalk(sources,d,bundle):
    upstream=table(sources/'identity.csv')
    f={k:defaultdict(set) for k in ('g','p','rev_g','rev_p')}
    for row in upstream:
        i,g,p=(row[k] for k in ('sleeper_id','gsis_id','pfr_id'))
        if not re.fullmatch(r'\d+',i):continue
        if g:f['g'][i].add(g);f['rev_g'][g].add(i)
        if p:f['p'][i].add(p);f['rev_p'][p].add(i)
    overlays=load(d/'W14_IDENTITY_OVERLAY_DEC21.json')
    conflicts=set()
    for r in overlays['admitted']:
        i,g,p=(r[k] for k in ('sleeper_id','gsis_id','pfr_id'))
        assert len(r['weeks'])>=4 and r['positive_action_match_games']>=3
        if (f['g'][i]-{g} or f['p'][i]-{p} or f['rev_g'][g]-{i} or f['rev_p'][p]-{i}):
            conflicts.add(i);continue
        f['g'][i].add(g);f['p'][i].add(p);f['rev_g'][g].add(i);f['rev_p'][p].add(i)
    indexed={r['sleeper_id']:r['gsis_id'] for k in ('football_inputs','other_verified_actuals_no_forecast','kicker_actuals') for r in bundle[k]}
    frozen_holds={r['sleeper_id'] for r in overlays['held']}
    for i in set(f['g']) & set(f['p']):
        g,p=unique(f['g'][i]),unique(f['p'][i])
        if not(g and p and f['rev_g'][g]=={i} and f['rev_p'][p]=={i}) or i in conflicts|frozen_holds:continue
        if i in indexed and indexed[i]!=g:continue
        yield i,(g,p)
def windows(rows,unit,cut):
    seq=[(w,team,n,p) for w,(team,*z) in sorted(rows.items()) for n,p in [z[('offense','defense','st').index(unit)]]]
    active=[x for x in seq if x[2]>0]
    r=seq[-3:]
    v3=mean(x[3] for x in r) if r else None
    v6=seq[-6:]
    heavy=sum(x[3]>=.80 for x in v6)
    if not seq: s='no_verified_2026_game_row'
    elif not active: s='verified_rows_no_snaps_on_this_unit'
    elif len(r)<3: s='under_three_observed_games'
    elif cut-seq[-1][0]>2: s='last_observed_game_more_than_two_weeks_ago'
    elif len(v6)>=4 and heavy>=4 and v3>=.80:s='sustained_high_participation'
    elif v3>=.80:s='recent_high_not_yet_sustained'
    elif v3>=.45:s='shared_participation'
    else:s='limited_participation'
    if seq and unit=='st':s='special_teams_only_not_offense_or_defense'
    return seq,active,r,v3,heavy,s
def pct(v):return round(v*100,2) if v is not None else None
def replay_participation(ledger, linked, pos_by_id, last_week):
    """No future roster labels: test only the next observed, same-team row.
    This cannot estimate missed-game risk or prove dynasty pricing.
    """
    result={}
    for pos in POS:
        if pos=='K':continue
        ix=('offense','defense','st').index(UNIT[pos])
        e=[]; who=set()
        for i,(_,pid) in linked.items():
            if pos_by_id.get(i)!=pos:continue
            seq=sorted(ledger.get(pid,{}).items())
            for j,(week,cur) in enumerate(seq):
                if week<9 or week>last_week or j<4:continue
                past=[(w,a) for w,a in seq[:j] if a[0]==cur[0]]
                if len(past)<4 or week-past[-1][0]>2:continue
                use=[x[ix+1][1] for _,x in past]
                ans=cur[ix+1][1]; pred=[use[-1],mean(use[-3:]),mean(use)]
                e.append(tuple(abs(z-ans) for z in pred))
                who.add(i)
        if e:result[pos]={'n_player_games':len(e),'n_players':len(who),
           'MAE_percentage_points':dict(zip(('last_observed','last3_observed','season_to_date'),[round(100*mean(z),3) for z in zip(*e)]))}
    return result
def file_sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def require_week_receipt(sources,cut,preflight):
    if (not preflight or preflight.get('consistent_closed_week') is not True or
        (preflight.get('season'),preflight.get('week'))!=(2026,cut) or
        preflight.get('official_results_present')!=preflight.get('scheduled_games') or
        any(preflight.get(k) for k in ('missing_official_result','completed_club_games_missing_scoring_coverage',
          'completed_club_games_missing_PFR_coverage','conflict_count'))):
        raise ValueError('all completed games need exact preflight coverage before building usage')
    hashes=preflight.get('source_sha256',{})
    for k,n in [('games','games.csv'),('snaps','snaps.csv')]:
        if file_sha(sources/n)!=hashes.get(k):raise ValueError('preflight and census source files differ: '+k)
def census(root,sources,shadow,captured,d,bundle=None,cut=FROZEN_CUT,preflight=None):
    if preflight is not None or cut!=FROZEN_CUT:
        require_week_receipt(sources,cut,preflight)
    if cut!=FROZEN_CUT and bundle is None:raise ValueError('explicit later-week football input bundle is required')
    b=bundle if bundle is not None else load(d/'ALL_PLAYER_INPUTS_W14_DEC21.json')
    if (b.get('season'),b.get('through_completed_week'))!=(2026,cut):
        raise ValueError('football input bundle vintage mismatch')
    if cut!=FROZEN_CUT:
        sh=b.get('input_content_hashes',{})
        for k,n in [('games.csv','games.csv'),('snap-2026.csv','snaps.csv')]:
            if sh.get(k)!=file_sha(sources/n):raise ValueError('football input bundle and census source files differ: '+k)
        if b.get('quote_identity_revision')!=captured.get('pinned_git_source'):
            raise ValueError('later-week input and captured quote revisions differ')
    q={r['id']:r for r in captured['verified_player_quotes']}
    assert len(q)==b['exact_quotes']==captured['exact_unique_sleeper_id_count']
    assert len(shadow['fullBoard'])==b['runtime_quotes']==captured['runtime_quote_count']
    if cut==FROZEN_CUT:
        assert len(q)==653 and len(shadow['fullBoard'])==661
    cross=dict(crosswalk(sources,d,b))
    this,published=official(sources,2026,cut)
    if preflight is not None and published['game_count']!=preflight.get('cumulative_completed_regular_games'):
        raise ValueError('official cumulative fixture count conflicts with preflight')
    past,receipt25=official(sources,2025,18)
    m={r['sleeper_id']:r for r in b['football_inputs']}
    actual={r['sleeper_id']:r for r in b['other_verified_actuals_no_forecast']}
    kicker={r['sleeper_id']:r for r in b['kicker_actuals']}
    no_input={r['sleeper_id']:r['reason'] for r in b['excluded_with_reason']}
    measured={r['key']:r for r in shadow['proposals']['measured_only_keep_legacy_holds']['moves']}
    full={r['key']:r for r in shadow['proposals']['full_ablation_floor_not_recommended']['moves']}
    rows=[]
    for x in sorted(shadow['fullBoard'],key=lambda x:(POS.index(x['pos']),-x['fv'],x['key'])):
        k,i,p,raw=x['key'],x['id'],x['pos'],x['raw']; unit=UNIT[p]
        if not(i in q and q[i]['key']==k and q[i]['pos']==p and q[i]['fv']==x['fv']):
            verified=None;reason='quote_identity_not_exact'
        else:
            verified=cross.get(i);reason='exact_crosswalk_verified' if verified else 'NFL_identity_missing_or_conflicting'
        pid=(verified or ('',''))[1]
        seq,active,recent,v3,high6,usage=windows(this.get(pid,{}),unit,cut)
        ppg=recent_ppg=prior_ppg=ppa=None
        pp_source='no_matched_LOG_points_summary'
        if i in m and pid and active and m[i]['active_games']['completed_weeks_to_date']==len(active):
            k0=m[i]; pp=k0['points_per_active_game']
            ppg,recent_ppg,prior_ppg=pp['completed_weeks_to_date'],pp['recent'],pp['prior_season'] if k0['active_games']['prior_season'] else None
            assert abs(mean(r[3] for r in active)-k0['offensive_or_defensive_snap_share']['completed_weeks_to_date'])<.0001
            ppa=round(100*ppg*len(active)/sum(r[2] for r in active),2)
            pp_source=f'frozen_W{cut}_LOG_points_same_active_unit_games'
        elif i in actual and pid and len(active)==actual[i]['active_games_for_this_unit']:
            ppg=actual[i]['LOG_PPG_all_actions_in_these_games']
            pp_source='actual_only_all_actions_no_efficiency_estimate'
        elif i in kicker and pid and len(active)==kicker[i]['active_games']:
            ppg=kicker[i]['current_LOG_PPG_active']
            pp_source='actual_kicking_only_not_points_per_ST_snap'
        if not seq: usage=reason if not pid else usage
        if x['anchor'] is not None: dependency='owner_pinned'
        elif k in measured and p=='RB':dependency='active_Elite_RB_age_premium'
        elif k in measured:dependency='active_Elite_production_floor'
        elif k in full:dependency='active_legacy_role_fallback'
        elif x['runtimeOnly'] and (raw is None or raw<=.15):dependency='runtime_floor_ignores_labels'
        elif x['roleOnlySpread']>0:dependency='label_could_change_price_not_active_at_current_tag'
        else:dependency='label_invariant_in_test'
        prev_active=windows(past.get(pid,{}),unit,18)[1]
        row=dict(sleeper_id=i,key=k,pos=p,live_role=x['role'],position_unit=unit,old_FV=x['fv'],raw_production=raw,used_production=x['productionMultiplier'],
          serialized_role_origin='runtime_depth_or_speculative' if x['runtimeOnly'] else 'curated',
          pricing_dependency=dependency,role_only_max_spread=x['roleOnlySpread'],
          **{'FV_if_'+label.lower().replace('-','_'):x['ifOnlyRoleChanges'][label] for label in LABELS},
          observed_unit_usage=usage,participation_receipt=reason,n_2026_observed_game_rows=len(seq) if pid else None,
          n_2026_games_with_unit_snaps=len(active) if pid else None,sum_observed_unit_snaps=sum(r[2] for r in active) if seq else None,
          mean_pct_observed_including_zero=pct(mean(r[3] for r in seq) if seq else None),
          mean_pct_active_games=pct(mean(r[3] for r in active) if active else None),
          recent3_observed_pct=pct(v3),recent3_active_pct=pct(mean(r[3] for r in active[-3:]) if active else None),
          latest_observed_week=seq[-1][0] if seq else None,latest_observed_team=seq[-1][1] if seq else None,
          observed_last6_at_least_80pct=high6 if seq else None,
          n_2025_games_with_unit_snaps=len(prev_active) if pid else None,
          mean_2025_pct_active=pct(mean(r[3] for r in prev_active) if prev_active else None),
          weeks_observed_pct=' '.join(f'W{w}:{100*r:.0f}%' for w,team,n,r in seq),
          pts_per_active_game=ppg,recent_pts_per_active_game=recent_ppg,prior_pts_per_active_game=prior_ppg,
          LOG_pts_per_100_active_unit_snaps=ppa,points_receipt=pp_source,
          earlier_input_hold=no_input.get(i),label_usage_conflict=(p!='K' and (usage=='sustained_high_participation' and x['role'] in LOW or
             usage=='limited_participation' and x['role'] in {'Every-Down','Elite'})))
        rows.append(row)
    assert len(rows)==len({r['key'] for r in rows})==captured['runtime_quote_count']
    pstats={}
    for p in POS:
        group=[r for r in rows if r['pos']==p]
        fit=[r for r in group if r['LOG_pts_per_100_active_unit_snaps'] is not None and r['n_2026_games_with_unit_snaps']>=8]
        for r in group:
            r['same_position_efficiency_rank_min8']=1+sum(q['LOG_pts_per_100_active_unit_snaps']>r['LOG_pts_per_100_active_unit_snaps'] for q in fit) if r in fit else None
            r['same_position_efficiency_sample_min8']=len(fit) if r in fit else None
        pstats[p]={'quotes':len(group),'game_record':sum(bool(r['n_2026_observed_game_rows']) for r in group),
           'positive_unit':sum(bool(r['n_2026_games_with_unit_snaps']) for r in group),'tag_priced_now':sum(r['pricing_dependency'].startswith('active_') for r in group),
           'label_usage_conflicts':sum(r['label_usage_conflict'] for r in group)}
    cov={'season':2026,'cut':cut,'source_game_receipts':{'2026':published,'2025':receipt25},
         'identity_verified':sum(r['participation_receipt']=='exact_crosswalk_verified' for r in rows),'by_position':pstats,
         'usage':dict(Counter(r['observed_unit_usage'] for r in rows)),
         'pricing_dependency':dict(Counter(r['pricing_dependency'] for r in rows)),
         'positive_unit_but_no_production_input':sum(bool(r['n_2026_games_with_unit_snaps']) and r['raw_production'] is None for r in rows),
         'next_observed_game_walk_forward':{str(y):replay_participation(s,cross,{i:r['pos'] for i,r in q.items()},n) for y,s,n in ((2025,past,18),(2026,this,cut))}}
    return rows,cov
def main():
    p=argparse.ArgumentParser()
    for k in ('root','sources','shadow','quotes','out','receipt'):p.add_argument(k,type=Path)
    p.add_argument('--week',type=int,choices=range(14,19),default=FROZEN_CUT)
    p.add_argument('--football-bundle',type=Path)
    p.add_argument('--preflight',type=Path)
    a=p.parse_args();rows,z=census(a.root,a.sources,load(a.shadow),load(a.quotes),Path(__file__).resolve().parent,
      load(a.football_bundle) if a.football_bundle else None,a.week,load(a.preflight) if a.preflight else None)
    with a.out.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n');w.writeheader();w.writerows(rows)
    a.receipt.write_text(json.dumps(z,indent=2,allow_nan=False)+'\n')
    print(json.dumps(z,indent=2))
if __name__=='__main__':main()
