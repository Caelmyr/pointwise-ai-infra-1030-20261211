from support import DICTIONARY, LEGACY, ReviewCase


class TestTaxonomy(ReviewCase):
    def test_registration_seal_is_order_independent(self):
        record=self.expect('dictionary register',DICTIONARY,created=False,labels=3)
        repeat=self.use('dictionary register',**{**DICTIONARY,'labels':list(reversed(DICTIONARY['labels']))})
        self.assertEqual(record,repeat)
        self.assertEqual(len(record['digest']),64)

    def test_same_code_can_have_new_meaning_in_another_version(self):
        a=self.use('dictionary term',dictionary='current',code='y-bus')
        b=self.use('dictionary term',dictionary='old',code='y-bus')
        self.assertEqual(a['family'],b['family'])
        self.assertEqual(a['bridge'],b['bridge'])
        self.assertEqual((a['meaning'],b['meaning']),('city bus','trolleybus'))

    def test_registration_refuses_in_place_edit(self):
        updated={**DICTIONARY,'language':'en'}
        with self.assertRaises(ValueError):
            self.use('dictionary register',**updated)
        header=self.expect('dictionary inspect',{'dictionary':'current'},language='multi')
        self.assertEqual(header['families'], {'vehicle':['x-rail','y-bus'],'background':['no-call']})

    def test_diff_reports_removed_added_and_repurposed_codes(self):
        delta=self.expect('dictionary diff',{'old':'old','new':'current'},retired=['rain'],added=['no-call','x-rail'],shared_bridge=True)
        self.assertEqual([item['code'] for item in delta['changed']],['y-bus'])
        self.assertEqual(delta['changed'][0]['current']['meaning'],'city bus')

    def test_project_retains_unknown_codes(self):
        result=self.expect('dictionary project',{'dictionary':'old','codes':['x-rail','rain','y-bus']},unknown=['x-rail'])
        self.assertEqual(result['known'],[{'label':'rain','family':'background'},{'label':'y-bus','family':'vehicle'}])
        self.assertEqual(result['bridge'],'mobility')

    def test_bridge_inventory_reports_sealed_versions(self):
        group=self.use('dictionary bridge',bridge='mobility')
        self.assertEqual([row['dictionary'] for row in group['dictionaries']],['current','old'])
        self.assertEqual(len({row['digest'] for row in group['dictionaries']}),2)
        self.expect('dictionary counts',{'dictionary':'old'},counts={'vehicle':1,'background':1},total_labels=2)

    def test_search_looks_in_meaning_with_casefolding(self):
        result=self.use('dictionary search',dictionary='old',phrase='TROLLEY')
        self.assertEqual(result['terms'],[LEGACY['labels'][0]])
        self.expect('dictionary search',{'dictionary':'current','phrase':'TROLLEY'},terms=[])
