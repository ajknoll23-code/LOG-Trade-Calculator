"""Match fresh archived pure-player LOG deals against two fixed shadow price editions."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime,timedelta,timezone
from pathlib import Path
import hashlib,json,math

MODES=('published_fv','strict_shadow_138_fv','offense_only_shadow_48_fv')

def utc(s):
    z=datetime.fromisoformat(s)
    if z.tzinfo is None:raise ValueError('independent archive time needs a timezone')
    return z

def millis(s):
    if not isinstance(s,int):raise ValueError('source timestamp is missing')
    return datetime.fromtimestamp(s/1000,tz=timezone.utc)

def validate_freeze(blob,want_sha,archived,now):
    if hashlib.sha256(blob).hexdigest()!=want_sha:raise ValueError('frozen receipt SHA-256 mismatch')
    d=json.loads(blob)
    if d['status']!='no_deployment' or d['baseline']['mode']!='candidate_for_independent_archiving':
        raise ValueError('only the prospectively archived quote packet may be graded')
    taken=utc(d['baseline']['captured_at_utc'])
    if not taken<=archived<=now:raise ValueError('archive cannot predate the capture or be in the future')
    q={}
    for x in d['quote_data']:
        k=x['sleeper_id']
        if not k.isdigit() or k in q or not all(isinstance(x[m],int) and x[m]>0 for m in MODES):
            raise ValueError('must have unique exact IDs and finite positive integer FV')
        q[k]=x
    if len(q)!=d['baseline']['exact_unique_sleeper_id_count']:raise ValueError('missing priced asset rows')
    return q

def legs(t):
    if t.get('draft_picks') or t.get('waiver_budget'):return None,'nonplayer_asset_not_priced_in_this_packet'
    sides=t.get('roster_ids') or []
    a,d=t.get('adds') or {},t.get('drops') or {}
    if len(sides)!=2 or len(set(sides))!=2 or set(a)!=set(d) or set(a.values())!=set(sides) or set(d.values())!=set(sides) or any(d[i]==r for i,r in a.items()):
        return None,'unverified_two_party_custody'
    return [[k for k,v in a.items() if v==s] for s in sides],None

def score(rows,q,archived,captured):
    coverage=Counter(); metrics={m:Counter() for m in MODES[1:]}
    delta={m:[] for m in MODES[1:]}
    seen=set()
    for t in rows:
        if (t.get('type'),t.get('status'))!=('trade','complete'):continue
        tid=t.get('transaction_id')
        if not isinstance(tid,str) or not tid or tid in seen:continue
        seen.add(tid)
        try:start,done=millis(t.get('created')),millis(t.get('status_updated'))
        except (ValueError,TypeError,OverflowError,OSError):
            coverage['malformed_transaction_times']+=1;continue
        if done<start:
            coverage['malformed_transaction_times']+=1;continue
        if start<=archived:
            coverage['not_strictly_after_independent_archive']+=1;continue
        if start>captured+timedelta(days=8):
            coverage['price_edition_expired']+=1;continue
        scope,reason=legs(t)
        if scope is None:
            coverage[reason]+=1;continue
        if not all(k in q for side in scope for k in side):
            coverage['missing_exact_pre_submission_quote']+=1;continue
        coverage['matched']+=1
        def distance(m):
            a,b=[sum(q[i][m] for i in side) for side in scope]
            return abs(math.log(a/b))
        incumbent=distance(MODES[0])
        for m in MODES[1:]:
            diff=distance(m)-incumbent
            delta[m].append(diff)
            metrics[m]['closer' if diff< -1e-12 else 'wider' if diff>1e-12 else 'unchanged']+=1
    return dict(coverage),{m:{'n':len(b),'closer':metrics[m]['closer'],'wider':metrics[m]['wider'],
                              'unchanged':metrics[m]['unchanged'],'average_gap_delta':None if not b else sum(b)/len(b)} for m,b in delta.items()}

def main():
    a=ArgumentParser()
    for opt in ('receipt','transaction_folder','results'):a.add_argument(opt,type=Path)
    a.add_argument('--archive-sha256',required=True)
    a.add_argument('--independently-verified-archive-at',required=True)
    p=a.parse_args()
    archived=utc(p.independently_verified_archive_at)
    data=p.receipt.read_bytes();q=validate_freeze(data,p.archive_sha256,archived,datetime.now(timezone.utc))
    captured=utc(json.loads(data)['baseline']['captured_at_utc'])
    raw=[]
    for u in sorted(p.transaction_folder.glob('tx-*.json')):raw.extend(json.loads(u.read_text()))
    receipt,comparison=score(raw,q,archived,captured)
    result={'status':'research_only_no_quote_changes','scope':'Pure player trades with an exact, independently verified price snapshot before submission',
            'coverage':receipt,'relative_price_gap':comparison,'archive_sha256':p.archive_sha256,'independent_archive_at':archived.isoformat(),
            'warning':'Accepted trades are not necessarily equal and can reflect manager preferences; excludes pick and FAAB terms for which this packet has no price.'}
    with p.results.open('x') as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
