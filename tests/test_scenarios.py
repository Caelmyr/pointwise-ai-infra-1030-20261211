import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from concord.review import execute, open_review

SAMPLES=Path(__file__).resolve().parent.parent/'samples'


def load(name):
    return json.loads((SAMPLES/name).read_text(encoding='utf-8'))


def build(db, receipt_file):
    with open_review(db) as conn:
        execute(conn,'dictionary','register',load('current.json'))
        execute(conn,'dictionary','register',load('old.json'))
        execute(conn,'board','freeze',load('station.json'))
        execute(conn,'forms','submit',load(receipt_file))
    return db


class SampleReviewCase(TestCase):
    def setUp(self):
        self.root=self.enterContext(TemporaryDirectory())
        self.full_db=Path(self.root)/'full.sqlite'
        self.mixed_db=Path(self.root)/'mixed.sqlite'
        build(self.full_db,'full.json')
        build(self.mixed_db,'mixed.json')

    def test_two_databases_share_the_frozen_roster_but_split_at_leaf_layer(self):
        with open_review(self.full_db) as full, open_review(self.mixed_db) as mixed:
            full_report=execute(full,'report','summary',{'board':'station'})
            mixed_report=execute(mixed,'report','summary',{'board':'station'})
            self.assertEqual(full_report['seal'],mixed_report['seal'])
            self.assertEqual((full_report['roster'],full_report['independent_pairs']),(4,2))
            # full: both pairs are leaf comparable and identical
            self.assertEqual((full_report['layers']['leaf']['comparable'],
                              full_report['layers']['leaf']['same'],
                              full_report['layers']['leaf']['agreement']),(2,2,'1'))
            # mixed: clip b keeps the same display code but uses another dictionary
            leaf=mixed_report['layers']['leaf']
            family=mixed_report['layers']['family']
            self.assertEqual((leaf['comparable'],leaf['same'],leaf['agreement']),(1,1,'1'))
            self.assertEqual((family['comparable'],family['same'],family['agreement']),(2,2,'1'))
            detail=execute(mixed,'report','exclusions',{'board':'station'})
            self.assertEqual(detail['layers']['leaf']['uncomparable'],['b'])
            self.assertEqual(detail['layers']['family']['uncomparable'],[])
            self.assertEqual({row['clip'] for row in detail['missing_side']},{'c','d'})

    def test_default_leaf_and_family_packages_cover_different_clip_ranges(self):
        with open_review(self.mixed_db) as conn:
            leaf=execute(conn,'export','create',{'board':'station','export':'leaf-run'})
            family=execute(conn,'export','create',
                           {'board':'station','export':'family-run','granularity':'family'})
            self.assertEqual(leaf['granularity'],'leaf')
            leaf_preview=execute(conn,'export','preview',{'export':'leaf-run'})
            self.assertEqual([entry['clip'] for entry in leaf_preview['entries']],['a'])
            reason=next(entry for entry in leaf['exclusions'] if entry['clip']=='b')
            self.assertEqual(reason['reason'],'leaf_dictionary_mismatch')
            self.assertEqual(family['granularity'],'family')
            preview=execute(conn,'export','preview',{'export':'family-run'})
            self.assertEqual([entry['clip'] for entry in preview['entries']],['a','b'])
            self.assertEqual({entry['label'] for entry in preview['entries']},{'vehicle'})
            self.assertEqual(family['label_identity']['bridge'],'mobility')
            self.assertEqual(family['label_identity']['dictionaries'],['current','old'])
            # Re-creating keeps the frozen package
            again=execute(conn,'export','create',{'board':'station','export':'leaf-run'})
            self.assertEqual(again['status'],'existing')
            self.assertEqual(again['sha256'],leaf['sha256'])

    def test_replacing_only_one_side_with_current_receipt_restores_leaf_comparison(self):
        with open_review(self.mixed_db) as conn:
            execute(conn,'export','create',
                    {'board':'station','export':'family-run','granularity':'family'})
            before=execute(conn,'report','summary',{'board':'station'})
            self.assertEqual(before['layers']['leaf']['comparable'],1)
            # west re-submits clip b against the current dictionary (new revision)
            execute(conn,'forms','submit',{'board':'station','judgments':[
                {'clip':'b','role':'west','label':'y-bus','dictionary':'current','revision':2,'by':'park'}]})
            after=execute(conn,'report','summary',{'board':'station'})
            self.assertEqual((after['layers']['leaf']['comparable'],
                              after['layers']['leaf']['same']),(2,2))
            self.assertEqual(after['layers']['family']['comparable'],2)
            detail=execute(conn,'report','exclusions',{'board':'station'})
            self.assertEqual(detail['layers']['leaf']['uncomparable'],[])
            rerun=execute(conn,'export','create',{'board':'station','export':'leaf-rerun'})
            self.assertEqual(rerun['included'],2)
        # and stays untouched after the database is reopened
        with open_review(self.mixed_db) as conn:
            frozen=execute(conn,'export','create',
                           {'board':'station','export':'family-run','granularity':'family'})
            self.assertEqual(frozen['status'],'existing')
            self.assertEqual(frozen['included'],2)


class ExclusionEdgeCase(TestCase):
    def setUp(self):
        self.conn=self.enterContext(open_review(':memory:'))
        execute(self.conn,'dictionary','register',load('current.json'))
        execute(self.conn,'dictionary','register',load('old.json'))
        execute(self.conn,'board','freeze',load('station.json'))

    def report(self, judgments):
        execute(self.conn,'forms','submit',{'board':'station','judgments':judgments})
        return (execute(self.conn,'report','summary',{'board':'station'}),
                execute(self.conn,'report','exclusions',{'board':'station'}))

    def test_missing_one_side_is_distinct_from_same_reviewer(self):
        summary,detail=self.report([
            {'clip':'a','role':'east','label':'x-rail','dictionary':'current','revision':1,'by':'mei'},
            {'clip':'b','role':'east','label':'y-bus','dictionary':'current','revision':1,'by':'mei'},
            {'clip':'b','role':'west','label':'y-bus','dictionary':'current','revision':1,'by':'mei'},
        ])
        self.assertEqual(summary['independent_pairs'],0)
        self.assertEqual(summary['missing_side'],['a','c','d'])
        self.assertEqual(summary['same_reviewer'],['b'])
        missing=next(row for row in detail['missing_side'] if row['clip']=='a')
        self.assertEqual(missing['missing'],['west'])
        self.assertEqual(detail['same_reviewer'],[{'clip':'b','locale':'zh','reason':'same_reviewer'}])
        for layer in ('leaf','family'):
            self.assertIsNone(summary['layers'][layer]['agreement'])

    def test_no_compatible_ancestor_namespace_is_uncomparable(self):
        alien={'dictionary':'elsewhere','bridge':'transit','language':'multi','labels':[
            {'code':'z-tram','family':'railcar','meaning':'tram'}]}
        execute(self.conn,'dictionary','register',alien)
        summary,detail=self.report([
            {'clip':'a','role':'east','label':'x-rail','dictionary':'current','revision':1,'by':'mei'},
            {'clip':'a','role':'west','label':'z-tram','dictionary':'elsewhere','revision':1,'by':'park'},
        ])
        self.assertEqual(summary['layers']['leaf']['comparable'],0)
        family=summary['layers']['family']
        self.assertEqual((family['comparable'],family['agreement']),(0,None))
        row=detail['layers']['family']['unsupported'][0]
        self.assertEqual(row['reason'],'no_common_bridge')
        self.assertEqual(row['clip'],'a')
        # A family export records the same exclusion and produces no rows
        package=execute(self.conn,'export','create',
                        {'board':'station','export':'fam','granularity':'family'})
        self.assertEqual(package['included'],0)
        self.assertEqual(package['exclusions'][0]['reason'],'no_common_bridge')


class VersionBoundary(TestCase):
    def test_issued_credentials_survive_a_customer_configuration_change(self):
        root=self.enterContext(TemporaryDirectory())
        db=Path(root)/'boundary.sqlite'
        with open_review(db) as conn:
            execute(conn,'dictionary','register',load('current.json'))
            execute(conn,'dictionary','register',load('old.json'))
            execute(conn,'board','freeze',load('station.json'))
            execute(conn,'forms','submit',load('full.json'))
            leaf=execute(conn,'export','create',{'board':'station','export':'leaf-run'})
            family=execute(conn,'export','create',
                           {'board':'station','export':'family-run','granularity':'family'})
            execute(conn,'client','update',load('desk.json'))
            first=execute(conn,'pickup','collect',
                          {'client':'desk','export':'leaf-run','request':'first'})
            original=execute(conn,'pickup','download',
                             {'client':'desk','ticket':first['ticket']})
            self.assertEqual(original['receipt']['sha256'],leaf['sha256'])
            original_bytes=original['csv']
        # Customer moves to family/mobility; the board authorization stays 'station'.
        with open_review(db) as conn:
            execute(conn,'client','update',
                    {'client':'desk','version':2,'expected':1,'schema':'family',
                     'dictionary':'mobility','boards':['station']})
            # No new credential may be issued for the old leaf package.
            with self.assertRaisesRegex(ValueError,'client configuration'):
                execute(conn,'pickup','collect',
                        {'client':'desk','export':'leaf-run','request':'second'})
            # The matching family package is claimable again.
            second=execute(conn,'pickup','collect',
                           {'client':'desk','export':'family-run','request':'family'})
            self.assertEqual(second['profile_version'],2)
        # Reopen the database: old, unrevoked credential still returns the bytes.
        with open_review(db) as conn:
            redownload=execute(conn,'pickup','download',
                               {'client':'desk','ticket':first['ticket']})
            self.assertEqual(redownload['csv'],original_bytes)
            self.assertEqual(redownload['schema'],'leaf')
            self.assertEqual(redownload['receipt']['sha256'],leaf['sha256'])
            history=execute(conn,'pickup','history',{'client':'desk'})
            requests={entry['request']:entry for entry in history['tickets']}
            self.assertEqual(set(requests),{'first','family'})
            self.assertEqual(requests['first']['export'],'leaf-run')
            self.assertEqual(requests['family']['export'],'family-run')
            board_view=execute(conn,'pickup','board-history',
                               {'client':'desk','board':'station'})
            self.assertEqual([row['request'] for row in board_view['receipts']],
                             ['first','family'])
            # the never-granted 'second' request left no trace
            self.assertNotIn('second',requests)
            self.assertEqual(family['sha256'],
                             execute(conn,'export','info',{'export':'family-run'})['sha256'])
