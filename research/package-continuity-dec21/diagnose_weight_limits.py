"""Identify which archived choices each structural haircut cap cannot express."""
import collections,json,math,sys
from pathlib import Path
root=Path(sys.argv[1]); out=Path(sys.argv[2])
folder=root/'research/package-adjustment-v6'
votes=json.loads((folder/'prospective_exact_1800_frozen_v1.json').read_text())['ballots']
catalog={x['id']:x for x in json.loads((folder/'package_vote_challenges_v6_prospective_v1.json').read_text())['challenges']}
caps=[.10,.15,.20,.25,.35,.40,.45,.50]
elig={};choices=collections.Counter();cells=collections.defaultdict(lambda:[0,0,0,0])
for v in votes:
    c=catalog[v['challenge_id']]
    goal=c['target']['fv']
    pieces=[x['fv'] for x in c['package']]
    assert len(pieces)==3
    raw=sum(pieces)
    required=1-goal/raw
    assert -1<required<1
    w=v['frozen_ballot_weight']; y=v['package_preferred']
    choices['total']+=w;choices['target']+=w*(not y)
    for k in caps:
        x=elig.setdefault(k,collections.Counter())
        if required>k:
            x['raw_package_still_ahead_even_at_cap']+=w
            x['votes_for_singleton_in_that_subset']+=w*(not y)
    c=cells[v['research_cell']]
    c[0]+=w;c[1]+=w*(not y);c[2]+=w*required;c[3]+=w*int(math.cbrt(sum(x**3 for x in pieces))>=goal)
output={
 'purpose':'Descriptive structural limits of a haircut-only rule against spent 1v3 votes. No vote treated as truth.',
 'raw':len(votes),'weighted':choices['total'],'weighted_singleton':choices['target'],
 'structural_limits':{str(k):dict(c) for k,c in elig.items()},
 'cells':{k:{'weighted_votes':v[0],'weighted_singleton_share':v[1]/v[0],'mean_haircut_for_parity':v[2]/v[0],'cubic_model_package_favored_share':v[3]/v[0]} for k,v in cells.items()}
}
out.write_text(json.dumps(output,indent=2)+'\n')
