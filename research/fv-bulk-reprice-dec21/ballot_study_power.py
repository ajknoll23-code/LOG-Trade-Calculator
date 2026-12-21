"""Transparent planning for a prospective, private, blinded LOG price-order pilot."""
from argparse import ArgumentParser
from pathlib import Path
import json
from scipy.stats import binom

def planning(n,alpha=.05):
    cut=next(k for k in range(n+1) if binom.sf(k-1,n,.5)<=alpha)
    return {'eligible_pairs':n,'one_sided_alpha_context':alpha,'minimum_independent_pair_wins':cut,
            'actual_null_tail_for_threshold':float(binom.sf(cut-1,n,.5)),
            'power_if_ties_count_against_candidate':{
                str(p):float(binom.sf(cut-1,n,p)) for p in (.55,.60,.65,.70,.75)
            }}
def main():
    p=ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args()
    r={'status':'study_plan_no_data_collected','optimistic_independent_pair_calculation_not_evidence':
       [planning(n) for n in (50,60,69,80)],'caveat':'Repeated voters and positional trends can make realized power lower. Treat ties/no decision as not a candidate win and require paired/voter-cluster interval in real ballots.'}
    a.output.write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps(r,indent=2))
if __name__=='__main__':main()
