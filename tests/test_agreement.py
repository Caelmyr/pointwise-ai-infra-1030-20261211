from itertools import permutations
from concord.review import execute,open_review
from support import ReviewCase, form, full, seed


class TestAgreement(ReviewCase):
    def test_no_paired_rows_remains_unknown(self):
        self.submit(form('a','east','x-rail'))
        result=self.expect('report summary',{'board':'station'},roster=4,paired=0,agreement=None,kappa=None)
        self.assertEqual(result['missing_side'],['a','b','c','d'])
        self.assertEqual(result['left_counts'],{})
        self.assertEqual(result['duration_ms'],0)

    def test_distinct_reviewers_are_required_for_independent_pair(self):
        duplicate={**form('a','west','x-rail'),'by':'mei'}
        self.submit(form('a','east','x-rail'),duplicate)
        self.expect('report summary',{'board':'station'},paired=0,same_reviewer=['a'],missing_side=['b','c','d'])
        self.expect('report risk',{'board':'station'},missing_ms=2000,matched_ms=0,conflict_ms=0)

    def test_known_chance_and_kappa_are_exact(self):
        self.submit(*full(),form('c','east','x-rail'),form('c','west','y-bus'))
        data=self.expect('report summary',{'board':'station'},paired=3,same_labels=2,agreement='2/3',chance='4/9',kappa='2/5')
        self.assertEqual(data['matching_ms'],600)
        self.assertEqual(data['duration_ms'],1200)
        self.expect('report risk',{'board':'station'},all_ms=2000,missing_ms=800,conflict_ms=600,matched_ms=600)

    def test_perfect_unanimity_in_one_class_leaves_kappa_undefined(self):
        self.submit(form('a','east','x-rail'),form('a','west','x-rail'))
        self.expect('report summary',{'board':'station'},agreement='1',chance='1',kappa=None)
        self.expect('report matrix',{'board':'station'},by_locale={'en':[{'left':'x-rail','right':'x-rail','count':1}],'zh':[]})

    def test_resampling_uses_explicit_local_seed(self):
        self.submit(*full(),form('c','east','x-rail'),form('c','west','y-bus'))
        params={'board':'station','seed':13,'rounds':5}
        expected=self.expect('report resample',params,seed=13,observed_pairs=3)
        self.assertEqual(expected,self.use('report resample',**params))
        self.assertEqual(len(expected['replicates']),5)
        self.assertTrue(all(value in {'0','1/3','2/3','1'} for value in expected['replicates']))

    def test_revision_order_keeps_confusion_and_counts_invariant(self):
        arrivals=[form('a','east','y-bus'),form('a','east','x-rail',revision=2),form('a','west','x-rail')]
        baseline=None
        for order in permutations(arrivals):
            with open_review(':memory:') as conn:
                seed(conn)
                for event in order:
                    execute(conn,'forms','submit',{'board':'station','judgments':[event]})
                outcome=execute(conn,'report','summary',{'board':'station'})
                counts=execute(conn,'report','matrix',{'board':'station'})
                self.assertEqual(outcome['paired'],1)
                self.assertEqual(outcome['same_labels'],1)
                self.assertEqual(counts['confusions'],[{'left':'x-rail','right':'x-rail','count':1}])
                if baseline is None:
                    baseline=outcome,counts
                self.assertEqual((outcome,counts),baseline)

    def test_one_locale_report_shows_unmeasured_duration(self):
        self.submit(*full())
        self.expect('report summary',{'board':'station','locale':'zh'},paired=1,roster=2,duration_ms=400)
        result=self.use('report duration',board='station')
        self.assertEqual(result['language_durations']['zh'],{'complete':400,'missing':800,'duplicate_reviewer':0,'discordant':0})
