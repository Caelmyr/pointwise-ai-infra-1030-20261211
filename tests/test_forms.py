from support import ReviewCase, form, full


class TestForms(ReviewCase):
    def test_repeat_is_deduplicated(self):
        sample=form('a','east','x-rail')
        self.assertEqual(self.submit(sample),{'board':'station','recorded':1,'repeats':0})
        self.assertEqual(self.submit(sample),{'board':'station','recorded':0,'repeats':1})
        self.expect('forms counts',{'board':'station','clip':'a'},events=1,revisions={'east':1,'west':0})

    def test_older_revision_does_not_replace_head(self):
        high=form('a','east','y-bus',revision=2)
        low=form('a','east','x-rail')
        self.submit(high,low)
        result=self.use('forms status',board='station',clip='a')
        self.assertEqual(result['roles']['east']['revision'],2)
        self.assertEqual(result['roles']['east']['label'],'y-bus')
        self.assertIsNone(result['roles']['west'])

    def test_conflict_rolls_back_the_entire_batch(self):
        self.submit(form('a','east','x-rail'))
        with self.assertRaises(ValueError):
            self.submit(form('b','west','y-bus'),form('a','east','y-bus'))
        self.expect('forms counts',{'board':'station','clip':'b'},events=0)
        self.expect('forms queue',{'board':'station','role':'east'},submitted=['a'],outstanding=['b','c','d'])

    def test_unknown_label_and_clip_are_rejected(self):
        with self.assertRaises(KeyError):
            self.submit(form('a','east','x-rail','old'))
        with self.assertRaises(ValueError):
            self.submit(form('z','east','x-rail'))
        self.expect('forms queue',{'board':'station','role':'east'},submitted=[])

    def test_later_dictionary_revision_exposes_real_change(self):
        self.submit(form('b','west','y-bus','old'),form('b','west','y-bus',revision=2))
        params={'board':'station','clip':'b','role':'west','before':1,'after':2}
        self.expect('forms diff',params,changes={'dictionary':['old','current']},revisions=[1,2])
        result=self.use('forms history',board='station',clip='b')
        self.assertEqual([item['dictionary'] for item in result['history']['west']],['current','old'])

    def test_exposure_keeps_distinct_role_locale_counts(self):
        self.submit(*full(),form('c','east','x-rail'))
        self.expect('forms exposure',{'board':'station'},observed={'east':{'en':2,'zh':1},'west':{'en':1,'zh':1}})
        self.expect('forms unfinished',{'board':'station'},finished_pairs=2,pending=[
            {'clip':'c','locale':'en','missing':['west']},{'clip':'d','locale':'zh','missing':['east','west']},
        ])

    def test_contributor_time_is_counted_from_roster(self):
        self.submit(*full())
        output=self.use('forms contributors',board='station')
        self.assertEqual(output['roles']['east'],[{'reviewer':'mei','clips':2,'total_ms':600}])
        self.assertEqual(output['roles']['west'],[{'reviewer':'park','clips':2,'total_ms':600}])
