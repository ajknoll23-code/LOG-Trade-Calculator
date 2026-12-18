"""Read-only helper for studies that explicitly opt in to the new 2026 scorer."""
import json
from pathlib import Path
from log_2026_scoring_shadow import score_player,assert_settings
def load(p):return json.loads(Path(p).read_text())
def source_inputs(all_ids,snaps=None):
    settings=load('inputs/log-league.json')['scoring_settings'];assert_settings(settings)
    points={}; augmented=dict(snaps) if snaps else {}
    for w in range(1,15):
        data=load(f'inputs/sleeper-week/{w}.json')
        for k in all_ids&data.keys():
            record=data[k]
            points[w,k]=float(score_player(record,settings))
            if (w,k) in augmented:continue
            row={}
            for side,prefix in [('offense','off'),('defense','def')]:
                n=record.get(prefix+'_snp');total=record.get('tm_'+prefix+'_snp')
                if isinstance(n,(int,float)) and isinstance(total,(int,float)) and 0<=n<=total and 1<=total<=150:
                    row[side+'_pct']=n/total;row[side+'_snaps']=n
            if row:augmented[w,k]=row
    return points,augmented
