import unittest
from collections import defaultdict
from relief_role_return import episodes
class Returns(unittest.TestCase):
 def setUp(self):
  self.weeks=[1,2,3,5,6,7,8,9,10,11] # calendar has one club bye
  self.times=[(w,'G'+str(w)) for w in self.weeks]
  self.book={}
  self.ident=defaultdict(dict)
  st=[1,.91,.95,.96,.97,0,0,.76,.91,.80]
  bk=[.2,.28,.25,.17,.15,.87,.94,.32,.23,.17]
  for i,(w,k) in enumerate(self.times):
   self.book['PHI',k]={'s':(st[i],'LB','Starter'),'b':(bk[i],'LB','Relief')}
   for p in 'sb':self.ident[p][w]={'PHI'}
 def run_episodes(self):
  return episodes(2025,'PHI',self.times,self.book,self.ident)
 def test_bye_is_not_fake_zero_or_club_game(self):
  x,n=self.run_episodes();self.assertEqual(n,1);self.assertEqual(len(x),1)
  self.assertEqual((x[0]['start'],x[0]['return'],x[0]['outcome_weeks']),(7,9,[9,10,11]))
  self.assertAlmostEqual(x[0]['returned_mean'],.24)
 def test_same_club_audit_rejects_ambiguous_return(self):
  self.ident['b'][10]={'PHI','NE'}
  x,n=self.run_episodes();self.assertEqual(n,1);self.assertEqual(x,[])
 def test_not_returned_remains_open_never_zero(self):
  for _,k in self.times[-3:]:self.book['PHI',k]['s']=(0.,'LB','Starter')
  self.assertEqual(self.run_episodes(),([],1))
 def test_missing_backup_outcome_kept_marked(self):
  del self.book['PHI','G10']['b']
  x,n=self.run_episodes();self.assertEqual(n,1);self.assertEqual(len(x),1)
  self.assertFalse(x[0]['all_three_observed'])
  self.assertAlmostEqual(x[0]['returned_mean'],(.32+0+.17)/3)
  self.assertAlmostEqual(x[0]['returned_mean_positive'],(.32+.17)/2)
if __name__=='__main__':unittest.main()
