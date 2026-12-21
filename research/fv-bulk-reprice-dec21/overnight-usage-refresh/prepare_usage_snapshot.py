"""Build candidate display-only snapshot bytes only from a completed verified week."""
import argparse,csv,hashlib,io,json,re
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path
from datetime import datetime,timezone

POSITIONS={'QB','RB','WR','TE','DL','LB','DB','K'}
TABLE_KIND='observed_usage_display_only'
def micro(s):
    return int((Decimal(s)*100).quantize(Decimal('1'),rounding=ROUND_HALF_UP)) if s else None
def seq(s):
    if not re.fullmatch(r'W\d{1,2}:\d{1,3}%([ ]W\d{1,2}:\d{1,3}%)*',s):raise ValueError('missing game-level percentage receipt')
    return [int(x.split(':')[0][1:]) for x in s.split()]
def encode(bl):
    return (json.dumps(bl,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n').encode()
def build(census,source_revision,preflight,summary,asof):
    if not re.fullmatch(r'[0-9a-f]{40}',source_revision):raise ValueError('exact reviewed census revision is required')
    if preflight.get('consistent_closed_week') is not True:
        raise ValueError('not a completed verified week; keep prior active snapshot')
    year=preflight.get('season'); week=preflight.get('week')
    if type(year) is not int or not 2024<=year<=2050 or type(week) is not int or not 1<=week<=18:raise ValueError('invalid snapshot vintage')
    if (preflight.get('official_results_present')!=preflight.get('scheduled_games')
        or preflight.get('missing_official_result')
        or preflight.get('completed_club_games_missing_scoring_coverage')
        or preflight.get('completed_club_games_missing_PFR_coverage')
        or preflight.get('conflict_count')!=0):
        raise ValueError('week closure proof has a conflict')
    if (summary.get('season'),summary.get('cut'))!=(year,week) or summary.get('source_game_receipts',{}).get(str(year),{}).get('game_count')!=preflight.get('cumulative_completed_regular_games'):
        raise ValueError('census and preflight must use the same completed data window')
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z',asof):raise ValueError('strict UTC as-of required')
    instant=datetime.strptime(asof,'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    if instant.year not in (year,year+1):raise ValueError('as-of conflicts with NFL season')
    rows=[]
    for p in csv.DictReader(io.StringIO(census.decode('utf-8'))):
        seen_key,played_key=f'n_{year}_observed_game_rows',f'n_{year}_games_with_unit_snaps'
        if p['participation_receipt']!='exact_crosswalk_verified' or not int(p[seen_key] or 0):continue
        # Existing census schema names the pinned season in some columns;
        # its own season/cut receipt is independently checked above.
        i,sp=p['sleeper_id'],p['pos']
        if not re.fullmatch(r'[1-9]\d{0,11}',i) or sp not in POSITIONS:raise ValueError('invalid player identity')
        played=int(p[played_key]); observed=int(p[seen_key])
        last=int(p['latest_observed_week']); w=seq(p['weeks_observed_pct'])
        if not (0<=played<=observed<=last<=week) or len(w)!=observed or w[-1]!=last or w!=sorted(set(w)):
            raise ValueError('incomplete or future-dated observations')
        high=int(p['observed_unit_usage']=='sustained_high_participation')
        if high and (played<4 or last<week-2 or sp=='K'):raise ValueError('invalid full-time descriptive cue')
        pct,recent=micro(p['mean_pct_active_games']),micro(p['recent3_active_pct'])
        if (played>0 and not(all(type(v) is int and 0<v<=10000 for v in (pct,recent)))) or (played==0 and (pct is not None or recent is not None)):
            raise ValueError('invalid snap unit geometry')
        if high and recent<8000:raise ValueError('full-time usage requires at least 80% in recent active games')
        points=micro(p['pts_per_active_game'])
        if points is not None and not (played>0 and -2000<=points<=15000):
            raise ValueError('impossible LOG scoring display')
        reason=p['points_receipt']
        kind='unavailable' if points is None else 'all_actions' if reason=='actual_only_all_actions_no_efficiency_estimate' else 'league_scored'
        rows.append((i,sp,played,observed,pct,recent,high,last,points,kind))
    expected=sum(x['game_record'] for x in summary['by_position'].values())
    if len(rows)!=expected or len({p[0] for p in rows})!=expected:raise ValueError('no duplicate or dropped exact player rows allowed')
    ptr=f'trade_observed_usage_v2_{year}_w{week}.json'
    data=encode({'schema_version':2,'season':year,'through_week':week,'purpose':TABLE_KIND,
       'source_revision':source_revision,'rows':sorted(rows)})
    meta={'manifest_schema_version':1,'season':year,'through_week':week,'purpose':TABLE_KIND,'file':ptr,
          'sha256':hashlib.sha256(data).hexdigest(),'row_count':len(rows),'source_revision':source_revision,
          'census_sha256':hashlib.sha256(census).hexdigest(),'closed_week_as_of_utc':asof}
    return ptr,data,encode(meta)
def main():
    p=argparse.ArgumentParser()
    for k in ('census','preflight','summary','out'):p.add_argument(k,type=Path)
    p.add_argument('--source-revision',required=True)
    p.add_argument('--as-of',required=True)
    a=p.parse_args()
    f,b,m=build(a.census.read_bytes(),a.source_revision,json.loads(a.preflight.read_text()),json.loads(a.summary.read_text()),a.as_of)
    # Only create a candidate directory after all checks; never overwrite a snapshot.
    a.out.mkdir(parents=True,exist_ok=False)
    for name,v in [(f,b),('trade_observed_usage_manifest.json',m)]:
        with (a.out/name).open('xb') as h:h.write(v)
if __name__=='__main__':main()
