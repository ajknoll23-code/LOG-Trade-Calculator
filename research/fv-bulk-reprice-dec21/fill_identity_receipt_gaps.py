"""Research-only ID joins when the published crosswalk lacks an exact NFL pair."""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
import gzip,hashlib,json,re,unicodedata
import numpy as np,pandas as pd
from evaluate import shared_clocks
from exact import prep_schedule,team
from score_check import identity

def name(s):
    if not isinstance(s,str):return ''
    s=unicodedata.normalize('NFKD',s).lower().strip()
    s=re.sub(r"[^a-z0-9 ]","",s)
    return re.sub(r"(?:\s+(?:jr|sr|ii|iii|iv))+$","",' '.join(s.split()))

def one(x):
    return len(x)==1

FINGERPRINT={'DB':('defense_snaps','def_snp',{'idp_sack':'def_sacks','idp_int':'def_interceptions','idp_pass_def':'def_pass_defended','idp_qb_hit':'def_qb_hits','idp_tkl_ast':'def_tackle_assists','idp_tkl_solo':'def_tackles_solo'}),
             'DL':('defense_snaps','def_snp',{'idp_sack':'def_sacks','idp_int':'def_interceptions','idp_pass_def':'def_pass_defended','idp_qb_hit':'def_qb_hits','idp_tkl_ast':'def_tackle_assists','idp_tkl_solo':'def_tackles_solo'}),
             'WR':('offense_snaps','off_snp',{'rec':'receptions','rec_tgt':'targets','rec_yd':'receiving_yards','rec_td':'receiving_tds'}),
             'K':('st_snaps','st_snp',{'fgm':'fg_made','fga':'fg_att','xpm':'pat_made','xpa':'pat_att'})}
def main():
    p=ArgumentParser()
    for k in ('public','cache','bundle','out'):p.add_argument(k,type=Path)
    a=p.parse_args()
    original=pd.read_csv(a.public/'identity.csv',dtype=str)
    linked=identity(a.public)
    used_sleeper=set(linked.sleeper_id);used_nfl=set(linked.gsis_id);used_pfr=set(linked.pfr_id)
    cache=json.loads(a.cache.read_text())['players']
    data=json.loads(a.bundle.read_text())
    w=int(data['through_completed_week']); assert w==14
    eligible=[r for r in data['excluded_with_reason'] if r['reason']=='missing_exact_Sleeper_to_NFL_identity']
    nfl=pd.read_csv(a.public/'players.csv',dtype=str).dropna(subset=['gsis_id','pfr_id','birth_date','display_name','latest_team'])
    nfl=nfl[~nfl.gsis_id.duplicated(False)&~nfl.pfr_id.duplicated(False)]
    nfl['clean_name']=nfl.display_name.map(name);nfl['club']=nfl.latest_team.map(team)
    sched=prep_schedule(a.public/'games.csv',w)
    stats=pd.read_csv(a.public/'unified/stats-2026.csv',low_memory=False)
    stats=stats[stats.season_type.eq('REG')&stats.week.le(w)].copy()
    stats['team']=stats.team.map(team)
    snaps=pd.read_csv(a.public/'snap-2026.csv',low_memory=False)
    snaps=snaps[snaps.game_type.eq('REG')&snaps.week.le(w)].copy()
    snaps['team']=snaps.team.map(team)
    raw={}
    for k in range(1,w+1):
        with gzip.open(a.public/'raw'/f'2026-{k}.json.gz','rt') as fp:d=json.load(fp)
        for z in d:
            if z.get('category')!='stat' or z.get('week')!=k or z.get('season_type')!='regular' or str(z.get('season'))!='2026':continue
            i=str(z.get('player_id'))
            c=team(z.get('team'));o=team(z.get('opponent'));g=sched.get((2026,k,c))
            if not g or (o,z.get('date'))!=g[:2]:continue
            if (i,k) in raw:raise ValueError('dup '+i+' '+str(k))
            raw[i,k]=(g[2],c,z.get('stats') or {})
    admitted=[]; held=[]
    for z in eligible:
        i=z['sleeper_id'];q=cache.get(i,{});pos=z['LOG_position']
        row={'sleeper_id':i,'key':z['key'],'LOG_position':pos}
        def park(msg):held.append(row|{'why':msg})
        if i in used_sleeper or str(q.get('player_id'))!=i or pos not in FINGERPRINT or not q.get('birth_date') or not q.get('team'):
            park('missing or incompatible metadata');continue
        proof=nfl[nfl.clean_name.eq(name(q.get('full_name')))&nfl.birth_date.eq(q['birth_date'])&nfl.club.eq(team(q['team']))]
        if not one(proof):
            park('name/DOB/team tuple is not a unique agreement');continue
        j=proof.iloc[0]; g,jj=j.gsis_id,j.pfr_id
        old=original[original.sleeper_id.eq(i)]
        if g in used_nfl or jj in used_pfr:
            park('identity collides with an existing confirmed link');continue
        if (old.gsis_id.dropna().ne(g).any() or old.pfr_id.dropna().ne(jj).any()
            or original.loc[original.gsis_id.eq(g),'sleeper_id'].dropna().ne(i).any()
            or original.loc[original.pfr_id.eq(jj),'sleeper_id'].dropna().ne(i).any()):
            park('conflicting known ID in the original crosswalk');continue
        scol,sk,actions=FINGERPRINT[pos];verified=[];actions_confirmed=0;participating=0
        for k in range(1,w+1):
            rr=raw.get((i,k))
            if not rr:continue
            gid,t,x=rr
            s=snaps[snaps.pfr_player_id.eq(jj)&snaps.game_id.eq(gid)&snaps.team.eq(t)&snaps.week.eq(k)]
            if not one(s):continue
            v=s.iloc[0]
            if not float(v[scol])>0:continue
            participating+=1
            stat=stats[stats.player_id.eq(g)&stats.game_id.eq(gid)&stats.team.eq(t)&stats.week.eq(k)]
            match=bool(sk in x and x[sk] is not None and abs(float(x[sk])-float(v[scol]))<.0001)
            matched_line=False
            if one(stat):
                a1=stat.iloc[0]
                for before,after in actions.items():
                    if after in a1 and before in x and pd.notna(a1[after]) and x[before] is not None and float(x[before])>0:
                        if abs(float(x[before])-float(a1[after]))<.0001:matched_line=True
            if match or matched_line:
                verified.append(k)
                if matched_line:actions_confirmed+=1
        if len(verified)<4 or actions_confirmed<3 or len(verified)<.65*participating:
            park(f'only {len(verified)} supported game fingerprints, {actions_confirmed} positive action matches');continue
        used_sleeper.add(i);used_nfl.add(g);used_pfr.add(jj)
        admitted.append(row|{'gsis_id':g,'pfr_id':jj,'evidence':'exact normalized full name + DOB + club; independent fixture/action records',
              'weeks':verified,'positive_action_match_games':actions_confirmed,'unit_games_both_sources':participating})
    a.out.mkdir(exist_ok=True,parents=True)
    # Write a new standalone overlay source, never edit the original crosswalk.
    replace={z['sleeper_id'] for z in admitted}
    remain=original[~original.sleeper_id.isin(replace)]
    add=pd.DataFrame(admitted)[['sleeper_id','gsis_id','pfr_id']] if admitted else remain.iloc[:0]
    pd.concat([remain,add],ignore_index=True).to_csv(a.out/'identity.csv',index=False)
    out={'status':'research_only_exact_identity_overlay_not_model_role_override','known_original_links':len(linked),'recovered':len(admitted),
         'kept_held':len(held),'category':dict(Counter(x['LOG_position'] for x in admitted)),
         'original_extant_link_hash':hashlib.sha256((a.public/'identity.csv').read_bytes()).hexdigest(),'admitted':admitted,'held':held}
    (a.out/'identity-proof.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
