from hashlib import sha256
from support import BOARD, EXP, ReviewCase, form, full


class TestExports(ReviewCase):
    def test_canonical_artifact_and_preview_paging(self):
        package=self.publication()
        self.assertEqual(package['label_counts'],{'x-rail':1,'y-bus':1})
        self.assertEqual(package['granularity'],'leaf')
        self.assertEqual(package['label_identity'],
                         {'schema':'leaf','dictionary':'current','digest':package['label_identity']['digest']})
        first=self.expect('export preview',{'export':'run01','limit':1},next='a')
        second=self.expect('export preview',{'export':'run01','limit':1,'after':'a'},next=None)
        self.assertEqual([row['clip'] for row in first['entries']+second['entries']],['a','b'])
        self.assertEqual(first['sha256'],second['sha256'])

    def test_existing_snapshot_does_not_follow_new_review_revision(self):
        older=self.publication()
        self.submit(form('b','west','x-rail',revision=2))
        after=self.expect('export create',EXP,status='existing',included=2)
        self.assertEqual(after['sha256'],older['sha256'])
        newer=self.expect('export create',{'board':'station','export':'run02'},included=1)
        self.assertNotEqual(newer['sha256'],older['sha256'])
        self.expect('export diff',{'left':'run01','right':'run02'},removed=['b'],added=[],changed=[])

    def test_partial_package_has_unresolved_ids_and_no_synthetic_rows(self):
        self.submit(form('a','east','x-rail'),form('a','west','x-rail'))
        package=self.expect('export create',EXP,included=1,unresolved=['b','c','d'])
        reasons={entry['clip']:entry['reason'] for entry in package['exclusions']}
        self.assertEqual(reasons,{'b':'missing_side','c':'missing_side','d':'missing_side'})
        self.expect('export locate',{'export':'run01','clip':'c'},included=False,unresolved=True,reason='missing_side')
        view=self.expect('export unresolved',{'export':'run01','limit':2},pending=['b','c'],remaining=1,next='c')
        self.assertEqual([entry['reason'] for entry in view['exclusions']],['missing_side','missing_side'])

    def test_export_identifier_cannot_rebind_board_or_granularity(self):
        self.publication()
        self.use('board freeze',**{**BOARD,'board':'other'})
        with self.assertRaises(ValueError):
            self.use('export create',board='other',export='run01')
        with self.assertRaises(ValueError):
            self.use('export create',board='station',export='run01',granularity='family')
        self.expect('export info',{'export':'run01'},board='station',granularity='leaf')
        self.expect('export list',{'board':'other'},exports=[])

    def test_locale_export_preserves_parent_digest(self):
        package=self.publication()
        view=self.expect('export locale',{'export':'run01','locale':'en'},rows=1,parent_sha256=package['sha256'])
        self.assertEqual(sha256(view['csv'].encode()).hexdigest(),view['sha256'])
        self.assertIn('a,r-a,en,x-rail,200\n',view['csv'])
        self.assertNotIn('y-bus',view['csv'])

    def test_artifact_verification_measures_payload(self):
        package=self.publication()
        self.expect('export verify',{'export':'run01'},matches_expected=True,matches_record=True,sha256=package['sha256'])
        self.expect('export verify',{'export':'run01','expected':'invalid'},matches_expected=False,matches_record=True)
        self.expect('export duration',{'export':'run01'},ms=600,totals={'x-rail':{'clips':1,'length_ms':200},'y-bus':{'clips':1,'length_ms':400}})

    def test_empty_package_is_a_real_header_without_data_rows(self):
        self.expect('export create',EXP,included=0,unresolved=['a','b','c','d'])
        result=self.expect('export locale',{'export':'run01','locale':'zh'},rows=0)
        self.assertEqual(result['csv'],'clip,locator,locale,label,length_ms\n')
        self.expect('export locale-totals',{'export':'run01'},by_locale={},unresolved=4)

    def test_leaf_default_drops_a_pair_whose_codes_come_from_different_dictionaries(self):
        self.submit(form('a','east','x-rail'),form('a','west','x-rail'),
                    form('b','east','y-bus'),form('b','west','y-bus','old'))
        leaf=self.expect('export create',EXP,included=1,unresolved=['b','c','d'])
        b_entry=next(entry for entry in leaf['exclusions'] if entry['clip']=='b')
        self.assertEqual(b_entry['reason'],'leaf_dictionary_mismatch')
        self.assertEqual(b_entry['right_dictionary'],'old')
        self.assertEqual(leaf['label_identity']['dictionary'],'current')

    def test_family_granularity_keeps_both_supported_clips_with_family_labels(self):
        self.submit(form('a','east','x-rail'),form('a','west','x-rail'),
                    form('b','east','y-bus'),form('b','west','y-bus','old'))
        family=self.expect('export create',{'board':'station','export':'fam','granularity':'family'},
                           included=2,schema='family',dictionary='mobility',unresolved=['c','d'])
        self.assertEqual(family['granularity'],'family')
        self.assertEqual(family['label_identity']['schema'],'family')
        self.assertEqual(family['label_identity']['bridge'],'mobility')
        self.assertEqual(family['label_identity']['dictionaries'],['current','old'])
        preview=self.use('export preview',export='fam')
        self.assertEqual({row['label'] for row in preview['entries']},{'vehicle'})
        self.assertEqual({row['clip'] for row in preview['entries']},{'a','b'})
        reasons={entry['clip']:entry['reason'] for entry in family['exclusions']}
        self.assertEqual(reasons,{'c':'missing_side','d':'missing_side'})

    def test_family_disagreement_is_excluded_with_a_distinct_reason(self):
        self.submit(form('a','east','x-rail'),form('a','west','no-call'))
        family=self.expect('export create',{'board':'station','export':'fam','granularity':'family'},included=0)
        entry=family['exclusions'][0]
        self.assertEqual(entry['clip'],'a')
        self.assertEqual(entry['reason'],'different_family')
        self.assertEqual((entry['left_family'],entry['right_family']),('vehicle','background'))

    def test_family_without_shared_bridge_is_uncomparable(self):
        alien={'dictionary':'elsewhere','bridge':'transit','language':'multi','labels':[
            {'code':'y-bus','family':'vehicle','meaning':'tram'}]}
        self.use('dictionary register',**alien)
        self.submit(form('a','east','x-rail'),{**form('a','west','y-bus'),'dictionary':'elsewhere'})
        family=self.expect('export create',{'board':'station','export':'fam','granularity':'family'},included=0)
        self.assertEqual(family['exclusions'][0]['reason'],'no_common_bridge')

    def test_same_export_name_is_idempotent_for_the_same_granularity(self):
        self.submit(*full())
        first=self.use('export create',**EXP)
        second=self.use('export create',**EXP)
        self.assertEqual(second['status'],'existing')
        self.assertEqual(second['sha256'],first['sha256'])
        with self.assertRaises(ValueError):
            self.use('export create',board='station',export='run01',granularity='family')
