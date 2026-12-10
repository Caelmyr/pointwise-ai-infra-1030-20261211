from pathlib import Path
from tempfile import TemporaryDirectory
from concord.review import execute,open_review
from support import BOARD, EXP, PROFILE, ReviewCase, full, seed


class TestPickup(ReviewCase):
    def test_ticket_download_returns_exact_frozen_artifact(self):
        receipt=self.ticket()
        body={'client':'desk','ticket':receipt['ticket']}
        file=self.expect('pickup download',body,rows=2,schema='leaf',dictionary='current')
        self.assertIn('a,r-a,en,x-rail,200\n',file['csv'])
        self.assertIn('b,r-b,zh,y-bus,400\n',file['csv'])
        self.expect('pickup verify',body,integrity=True,currently_downloadable=True)

    def test_same_request_reopens_existing_ticket(self):
        receipt=self.ticket()
        found=self.expect('pickup collect',{'client':'desk','export':'run01','request':'one'},status='existing')
        self.assertEqual(found['ticket'],receipt['ticket'])
        self.assertEqual(found['sha256'],receipt['sha256'])
        trail=self.use('pickup history',client='desk')['tickets']
        self.assertEqual(len(trail),1)

    def test_other_board_and_client_cannot_reuse_ticket(self):
        receipt=self.ticket()
        with self.assertRaises(KeyError):
            self.use('pickup download',client='stranger',ticket=receipt['ticket'])
        self.use('board freeze',**{**BOARD,'board':'other'})
        self.use('export create',board='other',export='outside')
        with self.assertRaises(ValueError):
            self.use('pickup collect',client='desk',export='outside',request='new')
        self.expect('pickup active',{'client':'desk'},downloads=[{'export':'run01','valid_tickets':1}])

    def test_collect_requires_schema_and_dictionary_to_match_profile(self):
        self.publication()
        self.use('export create',board='station',export='fam',granularity='family')
        self.use('client update',**PROFILE)
        # leaf/current profile cannot claim a family/mobility package
        with self.assertRaisesRegex(ValueError,'client configuration'):
            self.use('pickup collect',client='desk',export='fam',request='family-run')
        # family/mobility profile cannot claim the leaf package
        self.use('client update',**{**PROFILE,'version':2,'expected':1,'schema':'family','dictionary':'mobility'})
        with self.assertRaisesRegex(ValueError,'client configuration'):
            self.use('pickup collect',client='desk',export='run01',request='leaf-run')
        claim=self.expect('pickup collect',{'client':'desk','export':'fam','request':'family-run'},
                          status='collected',profile_version=2)
        self.assertEqual(claim['export'],'fam')

    def test_revocation_blocks_download_and_repeated_grant(self):
        receipt=self.ticket()
        query={'client':'desk','ticket':receipt['ticket']}
        self.expect('pickup revoke',query,changed=True,revoked=True)
        self.expect('pickup revoke',query,changed=False,revoked=True)
        with self.assertRaises(KeyError):
            self.use('pickup download',**query)
        with self.assertRaises(KeyError):
            self.use('pickup collect',client='desk',export='run01',request='one')
        self.expect('pickup request',{'client':'desk','request':'one'},revoked=True,ticket=receipt['ticket'])

    def test_download_recovers_after_profile_change_and_reopen(self):
        root=self.enterContext(TemporaryDirectory())
        db=Path(root)/'review.sqlite'
        with open_review(db) as conn:
            seed(conn)
            execute(conn,'forms','submit',{'board':'station','judgments':full()})
            execute(conn,'export','create',EXP)
            execute(conn,'client','update',PROFILE)
            ticket=execute(conn,'pickup','collect',{'client':'desk','export':'run01','request':'old'})
            execute(conn,'client','update',{**PROFILE,'version':2,'expected':1,'schema':'family','dictionary':'mobility'})
        with open_review(db) as conn:
            received=execute(conn,'pickup','download',{'client':'desk','ticket':ticket['ticket']})
            check=execute(conn,'pickup','check',{'client':'desk','ticket':ticket['ticket']})
        self.assertEqual(received['schema'],'leaf')
        self.assertEqual(received['receipt']['sha256'],ticket['sha256'])
        self.assertEqual(check['active_profile'],2)
        self.assertFalse(check['same_profile'])

    def test_request_cannot_be_rebound_to_another_export(self):
        self.ticket()
        self.use('export create',board='station',export='again')
        with self.assertRaises(ValueError):
            self.use('pickup collect',client='desk',export='again',request='one')
        log=self.expect('pickup audit',{'export':'run01'},issued=1,digest_conflicts=[])
        self.assertEqual(log['accounts']['desk'],{'active':1,'revoked':0,'versions':[1]})

    def test_safe_bookkeeping_holds_when_revoking_other_request(self):
        one=self.ticket()
        two=self.use('pickup collect',client='desk',export='run01',request='two')
        self.assertNotEqual(one['ticket'],two['ticket'])
        self.use('pickup revoke',client='desk',ticket=two['ticket'])
        entries=self.use('pickup board-history',client='desk',board='station')['receipts']
        self.assertEqual([record['request'] for record in entries],['one','two'])
        self.assertEqual([record['revoked'] for record in entries],[False,True])
