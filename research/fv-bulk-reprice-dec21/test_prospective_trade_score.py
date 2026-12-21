import hashlib,json,unittest
from datetime import datetime,timedelta,timezone
from prospective_trade_score import validate_freeze,score
UTC=timezone.utc
AT=datetime(2026,12,21,4,56,6,tzinfo=UTC)
epoch=lambda t:int(t.timestamp()*1000)
QUOTES={'1':{'published_fv':100,'strict_shadow_138_fv':125,'offense_only_shadow_48_fv':100},
        '2':{'published_fv':200,'strict_shadow_138_fv':180,'offense_only_shadow_48_fv':200}}
def t(k,when=AT+timedelta(hours=1),**over):
    return {'type':'trade','status':'complete','transaction_id':k,'roster_ids':[1,2],'adds':{'1':1,'2':2},
            'drops':{'1':2,'2':1},'draft_picks':[], 'waiver_budget':[],
            'created':epoch(when),'status_updated':epoch(when+timedelta(seconds=4))}|over
class Proof(unittest.TestCase):
    def test_archive_time_and_terms_are_hard_exclusions(self):
        data=[t('same',AT),t('older',AT-timedelta(seconds=1)),
              t('stale',AT+timedelta(days=8)),t('add_unknown',adds={'1':1,'9':2},drops={'1':2,'9':1}),
              t('pick',draft_picks=[{'round':1}]),t('broken',drops={'1':1,'2':1}),
              t('accepted'),t('accepted'),t('bad',status_updated=t('x')['created']-1000)]
        coverage,r=score(data,QUOTES,AT,AT-timedelta(minutes=4))
        self.assertEqual(coverage,{'not_strictly_after_independent_archive':2,'price_edition_expired':1,
                  'missing_exact_pre_submission_quote':1,'nonplayer_asset_not_priced_in_this_packet':1,
                  'unverified_two_party_custody':1,'matched':1,'malformed_transaction_times':1})
        self.assertEqual(r['strict_shadow_138_fv']['closer'],1)
        self.assertEqual(r['offense_only_shadow_48_fv']['unchanged'],1)
    def test_frozen_archive_requires_right_hash_mode_and_time(self):
        j={'status':'no_deployment','baseline':{'mode':'candidate_for_independent_archiving',
            'exact_unique_sleeper_id_count':len(QUOTES),'captured_at_utc':(AT-timedelta(seconds=8)).isoformat()},
            'quote_data':[{'sleeper_id':i,**r} for i,r in QUOTES.items()]}
        blob=json.dumps(j).encode()
        sha=hashlib.sha256(blob).hexdigest()
        self.assertEqual(len(validate_freeze(blob,sha,AT,AT+timedelta(hours=1))),2)
        for date in (AT-timedelta(seconds=10),AT+timedelta(hours=2)):
            with self.assertRaises(ValueError):validate_freeze(blob,sha,date,AT+timedelta(hours=1))
        with self.assertRaises(ValueError):validate_freeze(blob+b' ',sha,AT,AT+timedelta(hours=1))
        j['baseline']['mode']='labeled_replay_not_pre_trade_evidence'
        b=json.dumps(j).encode()
        with self.assertRaises(ValueError):validate_freeze(b,hashlib.sha256(b).hexdigest(),AT,AT+timedelta(hours=1))
if __name__=='__main__':unittest.main()
