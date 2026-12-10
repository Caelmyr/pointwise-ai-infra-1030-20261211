from itertools import permutations
from concord.review import execute,open_review
from concord.agreement.contracts import FAMILY, LEAF
from support import ReviewCase, form, full, seed


class TestAgreement(ReviewCase):
    def test_no_paired_rows_remains_unknown(self):
        self.submit(form('a','east','x-rail'))
        result=self.expect('report summary',{'board':'station'},roster=4,paired=0,agreement=None,kappa=None)
        self.assertEqual(result['missing_side'],['a','b','c','d'])
        self.assertEqual(result['left_counts'],{})
        self.assertEqual(result['duration_ms'],0)
        for layer in (LEAF,FAMILY):
            block=result['layers'][layer]
            self.assertEqual(block['comparable'],0)
            self.assertEqual(block['same'],0)
            self.assertIsNone(block['agreement'])
            self.assertIsNone(block['kappa'])

    def test_distinct_reviewers_are_required_for_independent_pair(self):
        duplicate={**form('a','west','x-rail'),'by':'mei'}
        self.submit(form('a','east','x-rail'),duplicate)
        self.expect('report summary',{'board':'station'},paired=0,same_reviewer=['a'],missing_side=['b','c','d'])
        self.expect('report risk',{'board':'station'},missing_ms=2000,matched_ms=0,conflict_ms=0)
        detail=self.use('report exclusions',board='station')
        self.assertEqual(detail['same_reviewer'],[{'clip':'a','locale':'en','reason':'same_reviewer'}])
        self.assertEqual(detail['missing_side'][0]['missing'],['east','west'])
        self.assertEqual(detail['missing_side'][0]['clip'],'b')

    def test_known_chance_and_kappa_are_exact(self):
        self.submit(*full(),form('c','east','x-rail'),form('c','west','y-bus'))
        data=self.expect('report summary',{'board':'station'},paired=3,same_labels=2,agreement='2/3',chance='4/9',kappa='2/5')
        leaf=data['layers']['leaf']
        self.assertEqual((leaf['comparable'],leaf['same'],leaf['agreement']),(3,2,'2/3'))
        self.assertEqual(data['matching_ms'],600)
        self.assertEqual(data['duration_ms'],1200)
        self.expect('report risk',{'board':'station'},all_ms=2000,missing_ms=800,conflict_ms=600,matched_ms=600)

    def test_perfect_unanimity_in_one_class_leaves_kappa_undefined(self):
        self.submit(form('a','east','x-rail'),form('a','west','x-rail'))
        self.expect('report summary',{'board':'station'},agreement='1',chance='1',kappa=None)
        matrix=self.use('report matrix',board='station')
        self.assertEqual(matrix['layers']['leaf']['confusions'],[{'left':'x-rail','right':'x-rail','count':1}])
        self.assertEqual(matrix['layers']['family']['confusions'],[{'left':'vehicle','right':'vehicle','count':1}])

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
                self.assertEqual(counts['layers']['leaf']['confusions'],
                                 [{'left':'x-rail','right':'x-rail','count':1}])
                if baseline is None:
                    baseline=outcome,counts
                self.assertEqual((outcome,counts),baseline)

    def test_one_locale_report_shows_unmeasured_duration(self):
        self.submit(*full())
        self.expect('report summary',{'board':'station','locale':'zh'},paired=1,roster=2,duration_ms=400)
        result=self.use('report duration',board='station')
        self.assertEqual(result['language_durations']['zh'],{'complete':400,'missing':800,'duplicate_reviewer':0,'discordant':0})

    def test_same_code_from_another_dictionary_is_not_a_leaf_match(self):
        # mixed.json semantics: west marks b with old y-bus (trolleybus) while
        # east uses current y-bus (city bus). Same display code, two meanings.
        self.submit(*full()[:2],form('b','east','y-bus'),form('b','west','y-bus','old'))
        report=self.use('report summary',board='station')
        leaf,family=report['layers']['leaf'],report['layers']['family']
        self.assertEqual((leaf['comparable'],leaf['same'],leaf['agreement']),(1,1,'1'))
        self.assertEqual((family['comparable'],family['same'],family['agreement']),(2,2,'1'))
        detail=self.use('report exclusions',board='station')
        leaf_out=detail['layers']['leaf']
        self.assertEqual(leaf_out['uncomparable'],['b'])
        self.assertEqual(leaf_out['unsupported'][0]['reason'],'leaf_dictionary_mismatch')
        self.assertEqual(leaf_out['unsupported'][0]['right_dictionary'],'old')
        # Shared bridge means the family layer supports b and it agrees.
        self.assertEqual(detail['layers']['family']['uncomparable'],[])
        self.assertEqual(detail['layers']['family']['disagreements'],[])

    def test_family_layer_records_a_comparable_disagreement(self):
        # east hears a vehicle (x-rail family vehicle), west hears background.
        self.submit(form('a','east','x-rail'),form('a','west','no-call'))
        report=self.use('report summary',board='station')
        leaf,family=report['layers']['leaf'],report['layers']['family']
        self.assertEqual((leaf['comparable'],leaf['same']),(1,0))
        self.assertEqual((family['comparable'],family['same']),(1,0))
        self.assertEqual(family['agreement'],'0')
        detail=self.use('report exclusions',board='station')
        self.assertEqual(detail['layers']['leaf']['disagreements'],['a'])
        self.assertEqual(detail['layers']['family']['disagreements'],['a'])
        disputes=self.use('report disputes',board='station',layer='family')
        self.assertEqual(disputes['layer'],'family')
        self.assertEqual([row['clip'] for row in disputes['disputes']],['a'])

    def test_without_common_bridge_the_family_layer_is_uncomparable(self):
        alien={'dictionary':'elsewhere','bridge':'transit','language':'multi','labels':[
            {'code':'y-bus','family':'vehicle','meaning':'tram'}]}
        self.use('dictionary register',**alien)
        self.submit(form('a','east','x-rail'),{**form('a','west','y-bus'),'dictionary':'elsewhere'})
        report=self.use('report summary',board='station')
        leaf,family=report['layers']['leaf'],report['layers']['family']
        self.assertEqual(leaf['comparable'],0)
        self.assertEqual(family['comparable'],0)
        self.assertIsNone(family['agreement'])
        detail=self.use('report exclusions',board='station')
        row=detail['layers']['family']['unsupported'][0]
        self.assertEqual(row['reason'],'no_common_bridge')
        self.assertEqual((row['left_bridge'],row['right_bridge']),('mobility','transit'))

    def test_resample_family_layer_counts_only_supported_pairs(self):
        self.submit(*full()[:2],form('b','east','y-bus'),form('b','west','y-bus','old'))
        result=self.use('report resample',board='station',layer='family',seed=4,rounds=3)
        self.assertEqual(result['layer'],'family')
        self.assertEqual(result['observed_pairs'],2)
        self.assertEqual(set(result['replicates']),{'1'})
