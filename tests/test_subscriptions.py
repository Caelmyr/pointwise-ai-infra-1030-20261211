from support import BOARD, PROFILE, ReviewCase


class TestSubscriptions(ReviewCase):
    def test_initial_profile_keeps_compiled_schema(self):
        first=self.expect('client update',PROFILE,status='updated',active_version=1,schema='leaf')
        prior=self.expect('client update',PROFILE,status='existing',active_version=1)
        self.assertEqual(first['boards'],prior['boards'])
        result=self.use('client configured',client='desk')
        self.assertEqual(result['bridge'],'mobility')
        self.assertEqual(len(result['document_digest']),64)

    def test_switch_profile_requires_live_compare_and_swap(self):
        self.use('client update',**PROFILE)
        alternate={**PROFILE,'version':2,'schema':'family','dictionary':'mobility'}
        with self.assertRaises(ValueError):
            self.use('client update',**alternate)
        current=self.expect('client update',{**alternate,'expected':1},active_version=2,schema='family')
        first=self.use('client info',client='desk')['previous'][0]
        self.assertEqual(first,PROFILE)
        self.assertEqual(current['dictionary'],'mobility')

    def test_profile_cannot_redefine_same_version(self):
        self.use('client update',**PROFILE)
        with self.assertRaises(ValueError):
            self.use('client update',**{**PROFILE,'dictionary':'old'})
        self.expect('client info',{'client':'desk'},current=PROFILE,previous=[])

    def test_second_profile_keeps_history_per_authorized_board(self):
        self.use('client update',**PROFILE)
        self.use('board freeze',**{**BOARD,'board':'other'})
        self.use('client update',**{**PROFILE,'version':2,'expected':1,'boards':['other']})
        self.expect('client history',{'client':'desk','board':'station'},subscribed_now=False,versions=[1])
        self.expect('client impact',{'client':'desk','left':1,'right':2},lost=['station'],gained=['other'],dictionary_changed=False)
        self.expect('client audience',{'board':'station'},subscribers=[])

    def test_peer_listing_requires_shared_board_and_same_schema(self):
        self.use('client update',**PROFILE)
        self.use('client update',**{**PROFILE,'client':'peer'})
        self.use('client update',**{**PROFILE,'client':'legacy','dictionary':'old'})
        self.expect('client peers',{'client':'desk'},peers=[{'client':'peer','overlap':['station'],'version':1}])
        self.expect('client support',{'client':'legacy'},boards=[{'board':'station','declared_dictionary':'current','supports_default':False}])

    def test_missing_dictionary_or_board_refuses_profile(self):
        with self.assertRaises(KeyError):
            self.use('client update',**{**PROFILE,'dictionary':'missing'})
        with self.assertRaises(KeyError):
            self.use('client update',**{**PROFILE,'boards':['absent']})
        with self.assertRaises(KeyError):
            self.use('client info',client='desk')

    def test_same_leaf_version_form_is_distinct_from_family_profile(self):
        self.use('client update',**{**PROFILE,'schema':'family','dictionary':'mobility'})
        self.expect('client configured',{'client':'desk'},bridge='mobility',document_digest=None)
        self.expect('client support',{'client':'desk'},boards=[{'board':'station','declared_dictionary':'current','supports_default':True}])
