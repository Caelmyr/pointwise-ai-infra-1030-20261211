from hashlib import sha256
from support import BOARD, EXP, ReviewCase, form, full


class TestExports(ReviewCase):
    def test_canonical_artifact_and_preview_paging(self):
        package=self.publication()
        self.assertEqual(package['label_counts'],{'x-rail':1,'y-bus':1})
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
        self.expect('export create',EXP,included=1,unresolved=['b','c','d'])
        self.expect('export locate',{'export':'run01','clip':'c'},included=False,unresolved=True)
        self.expect('export unresolved',{'export':'run01','limit':2},pending=['b','c'],remaining=1,next='c')

    def test_export_identifier_cannot_rebind_board(self):
        self.publication()
        self.use('board freeze',**{**BOARD,'board':'other'})
        with self.assertRaises(ValueError):
            self.use('export create',board='other',export='run01')
        self.expect('export info',{'export':'run01'},board='station')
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
