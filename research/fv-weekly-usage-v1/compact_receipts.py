"""Small publishable result summaries; original JSON outputs can be regenerated."""
import argparse
from pathlib import Path
import hashlib
import json
import pandas as pd

def hashes(paths):
    return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}

def frame(rows):
    return pd.DataFrame(rows)

def records(frame):
    return json.loads(frame.round(9).to_json(orient='records',double_precision=9))

def main():
    cli=argparse.ArgumentParser();cli.add_argument('--folder',type=Path,default=Path('.'))
    a=cli.parse_args();r=a.folder
    read=lambda name:json.loads((r/name).read_text())
    proxy=read('multi-receipt.json')
    exact=read('exact2-receipt.json')
    cad=read('cadence2-receipt.json')
    health=read('health-receipt.json')
    struc=read('structure2-receipt.json')
    elite=pd.json_normalize(read('elite2-receipt.json'))
    exposure=frame(read('exposure-receipt.json'))
    gate=pd.json_normalize(read('gate-receipt.json'))
    result={}
    for label,rec in [('proxy_primary',proxy['validation']),('same_predictions_exact_labels',exact['proxy_forecasts_exact_scoring']),
                      ('exact_retrain',exact['exact_retrain'])]:
        x=frame(rec)
        sel=x[x.test.eq('main')&x.scope.eq('all')].copy()
        result[label]={
            'n':int(sel.rows.sum()),
            'aggregate':records(sel.groupby('pos').mean(numeric_only=True).drop(columns='year').reset_index()),
            'with_alternates':records(x.groupby(['pos','test','scope']).mean(numeric_only=True).drop(columns='year').reset_index()),
        }
        sel.to_csv(r/f'{label}-by-season.csv',index=False,float_format='%.8f')
    c=frame(cad['season_means'])
    result['cadence']={'aggregate':records(c.groupby('policy').mean(numeric_only=True).drop(columns='year').reset_index()),
                       'by_year':records(c.groupby(['year','policy']).mean(numeric_only=True).reset_index()),
                       'n_week4_fixed':cad['unique_week4_origin_players'],'missing_carried':cad['carry_count']}
    z=frame(struc['cells'])
    result['ablation']={'mean':records(z.groupby(['pos','group']).mean(numeric_only=True).drop(columns='year').reset_index()),
                       'interval_note':'Only three neighboring-origin pairs; descriptive, not independent population precision.',
                       'block_interval':struc['interval_diagnostic_origin_pair_blocks']}
    result['elite_head']=records(elite.groupby(['pos','target']).mean(numeric_only=True).drop(columns=['year','week']).reset_index())
    result['role_exposure']=records(exposure.groupby(['pos','cohort']).mean(numeric_only=True).drop(columns=['year','week']).reset_index())
    result['health']=records(frame(health['results']).groupby(['pos','cohort']).mean(numeric_only=True).drop(columns=['year','week']).reset_index())
    result['rank_gate']=records(gate[gate.week.gt(6)].groupby('pos').agg({'n':'sum','flagged':'sum','correct_flag_sign':'sum',
        'weekly.rho':'mean','two_stage.rho':'mean','persistent_gate.rho':'mean'}).reset_index())
    result['inputs']={'first_pass':proxy['source_sha256'],'exact_raw_uncompressed':exact['hashes_of_uncompressed_files'],
                      'health_inputs':health['hashes'],'exact_coverage':exact['coverage'],'exact_source_comparison':exact['score_aligned_counts'],
                      'proxy_panel_rejected':exact['proxy_forecasts_bad_id_rows_excluded'],
                      'exact_cohort_rejected':exact['exact_row_cohorts_removed_known_conflicts'],
                      'full_receipts':hashes([r/f for f in ('multi-receipt.json','exact2-receipt.json','cadence2-receipt.json','health-receipt.json',
                                             'structure2-receipt.json','elite2-receipt.json','exposure-receipt.json','gate-receipt.json')])}
    (r/'two-year-summary.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
