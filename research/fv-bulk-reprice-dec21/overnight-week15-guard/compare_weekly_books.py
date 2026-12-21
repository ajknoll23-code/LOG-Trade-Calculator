"""Attribute the closed-week comparison without treating unchanged fixed cases as fresh estimates."""
import argparse,csv,json,re
from collections import defaultdict,Counter
from pathlib import Path
def read(p):return json.loads(p.read_text())
def scoped(a):
 if a.get('status')!='review_only_not_a_release':raise ValueError('expected a review-only numeric book')
 sight=re.fullmatch(r'completed_week_(\d+)_only',a.get('ascertainment',''))
 if not sight:raise ValueError('invalid week receipt')
 rows={(r['key'],r['id'],r['pos']):r for r in a['rows']}
 if len(rows)!=len(a['rows']):raise ValueError('duplicate review identity')
 return int(sight[1]),rows
def compare(old,new):
 w,prior=scoped(old);v,after=scoped(new)
 if w!=14 or v<=w or old['baseline_main']!=new['baseline_main'] or set(prior)!=set(after):
  raise ValueError('weekly comparison must keep the pinned W14 exact quote universe')
 result=[];groups=defaultdict(Counter)
 for k,a in prior.items():
  b=after[k]
  if a['baseline']!=b['baseline']:raise ValueError('changed valuation date or live price')
  o,n=a['proposal'],b['proposal'];aa,bb=a['unbalanced'],b['unbalanced']
  if min(o,n,aa,bb)<=0:raise ValueError('invalid price candidate')
  changed=o!=n; g=groups[k[2]]
  g['players']+=1;g['same_scenario_quote']+=not changed
  g['scenario_moved_more_up']+=n>o;g['scenario_moved_more_down']+=n<o
  g['W14_moves']+=o!=a['baseline'];g['new_week_moves']+=n!=a['baseline']
  if b['reason'].startswith(('documented','individual')):
   why='same_frozen_named_policy_target_not_reestimated' if not changed else 'named_case_target_changed_check_source'
  elif b['reason']=='named_case_missing_completed_inputs':why='named_case_held_missing_new_receipt'
  elif changed and aa==bb:why='position_budget_reallocation_not_new_player_signal'
  elif changed:why='closed_week_football_input_or_eligibility_changed_before_budget'
  elif aa!=bb:why='football_input_changed_but_published_review_coordinate_did_not'
  else:why='unchanged_native_review_point'
  g[why]+=1
  result.append(dict(key=k[0],sleeper_id=k[1],pos=k[2],current=a['baseline'],week14_candidate=o,
                     sampled_later_week=v,later_candidate=n,change=n-o,source_receipt=why,week14_reason=a['reason'],
                     later_reason=b['reason'],week14_unbalanced=aa,later_unbalanced=bb))
 return {'review_only_not_a_release':True,'old_week':w,'new_week':v,'baseline_main':old['baseline_main'],
         'groups':{k:dict(v) for k,v in groups.items()},'rows':result}
def main():
 p=argparse.ArgumentParser()
 for x in ('week14','latest','json_out','csv_out'):p.add_argument(x,type=Path)
 a=p.parse_args()
 if a.json_out.exists() or a.csv_out.exists() or a.csv_out.resolve()==a.json_out.resolve():p.error('use separate fresh review paths')
 z=compare(read(a.week14),read(a.latest))
 a.json_out.write_text(json.dumps(z,indent=2)+'\n')
 with a.csv_out.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=z['rows'][0].keys(),lineterminator='\n');w.writeheader();w.writerows(z['rows'])
if __name__=='__main__':main()
