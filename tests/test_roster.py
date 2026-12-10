from support import BOARD, ReviewCase


class TestRoster(ReviewCase):
    def test_roster_population_is_independent_of_recorded_forms(self):
        observed=self.expect('board summary',{'board':'station'},population=4,by_locale={'en':2,'zh':2},duration_ms={'en':800,'zh':1200})
        self.assertEqual(observed['roles'],['east','west'])
        self.assertEqual(observed['dictionary'],'current')
        self.assertEqual(len(observed['seal']),64)

    def test_duplicate_roles_and_duplicate_clip_codes_fail(self):
        with self.assertRaises(ValueError):
            self.use('board freeze',**{**BOARD,'board':'copy','roles':['east','east']})
        with self.assertRaises(ValueError):
            self.use('board freeze',**{**BOARD,'board':'copy','clips':[BOARD['clips'][0]]*2})
        with self.assertRaises(KeyError):
            self.use('board summary',board='copy')

    def test_fixed_board_rejects_reassigned_audio(self):
        changed={**BOARD['clips'][0],'locator':'alternate'}
        with self.assertRaises(ValueError):
            self.use('board freeze',**{**BOARD,'clips':[changed,*BOARD['clips'][1:]]})
        one=self.expect('board jobs',{'board':'station','role':'east','limit':1},next='a')
        self.assertEqual(one['jobs'][0]['locator'],'r-a')

    def test_queue_combines_language_and_stable_forward_bookmark(self):
        params={'board':'station','role':'west','locale':'en','limit':1}
        first=self.expect('board jobs',params,next='a')
        second=self.expect('board jobs',{**params,'after':first['next']},next=None)
        self.assertEqual([row['clip'] for row in first['jobs']+second['jobs']],['a','c'])

    def test_roster_diff_can_identify_same_key_changed_audio(self):
        changed={**BOARD['clips'][1],'locator':'dubbed'}
        self.use('board freeze',**{**BOARD,'board':'take2','clips':[BOARD['clips'][0],changed]})
        delta=self.expect('board diff',{'old':'station','new':'take2'},removed=['c','d'],added=[])
        self.assertEqual(delta['changed'][0]['clip'],'b')
        self.assertEqual(delta['changed'][0]['new']['locator'],'dubbed')
        self.assertNotEqual(delta['from'],delta['to'])

    def test_time_filter_can_find_empty_support(self):
        self.expect('board window',{'board':'station','locale':'en','minimum_ms':400,'maximum_ms':600},matched=['c'],duration_ms=600)
        self.expect('board locale',{'board':'station','locale':'it'},population=0,duration_ms=0,shortest_ms=None,longest_ms=None)

    def test_duplicate_locator_is_inspectable_without_collapsing_clips(self):
        changed={**BOARD['clips'][1],'locator':'r-a'}
        self.use('board freeze',**{**BOARD,'board':'take2','clips':[BOARD['clips'][0],changed]})
        self.expect('board locators',{'board':'take2'},locators=1,reused=[{'locator':'r-a','clips':['a','b']}])
        self.expect('board summary',{'board':'take2'},population=2)
