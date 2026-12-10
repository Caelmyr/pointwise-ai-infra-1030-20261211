import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from concord.__main__ import main
from concord.transport import run_request
from concord.workload import benchmark, fuzz
from support import BOARD, DICTIONARY, EXP, LEGACY, PROFILE, ReviewCase, form, full


class TestReviewWorkflow(ReviewCase):
    def test_partial_report_and_export_refer_to_same_frozen_board(self):
        self.submit(*full())
        overview = self.use('report summary', board='station')
        package = self.use('export create', **EXP)
        unresolved = self.use('export unresolved', export='run01')
        output = self.use('export preview', export='run01')
        self.assertEqual(overview['roster'], 4)
        self.assertEqual(overview['paired'], 2)
        self.assertEqual(overview['same_labels'], package['included'])
        self.assertEqual(package['sha256'], output['sha256'])
        self.assertEqual({'a', 'b'}, {entry['clip'] for entry in output['entries']})
        self.assertEqual({'c', 'd'}, set(overview['missing_side']))
        self.assertEqual('run01', unresolved['export'])

    def test_old_download_remains_frozen_after_independent_revisions(self):
        first = self.ticket()
        prior = self.use('pickup download', client='desk', ticket=first['ticket'])
        self.submit(form('b', 'west', 'x-rail', revision=2))
        report = self.use('report summary', board='station')
        other = self.use('export create', board='station', export='later')
        latest = self.use('pickup download', client='desk', ticket=first['ticket'])
        self.assertEqual(report['paired'], 2)
        self.assertEqual(report['same_labels'], 1)
        self.assertEqual(other['included'], 1)
        self.assertNotEqual(first['sha256'], other['sha256'])
        self.assertEqual(latest['csv'], prior['csv'])
        self.assertEqual(latest['receipt'], prior['receipt'])

    def test_board_selection_is_independent_of_receipt_revision_collision(self):
        alternate = {**BOARD, 'board':'training'}
        self.use('board freeze', **alternate)
        self.submit(*full())
        a = form('a', 'east', 'y-bus')
        b = form('a', 'west', 'x-rail')
        self.use('forms submit', board='training', judgments=[a, b])
        upstream = self.use('report summary', board='station')
        selected = self.use('report summary', board='training')
        self.assertEqual((upstream['paired'], upstream['same_labels']), (2, 2))
        self.assertEqual((selected['paired'], selected['same_labels']), (1, 0))
        second_export = self.use('export create', board='training', export='alternate')
        self.assertEqual(second_export['included'], 0)
        self.use('client update', **PROFILE)
        with self.assertRaisesRegex(ValueError, 'outside the board'):
            self.use('pickup collect', client='desk', request='alternate', export='alternate')
        records = self.use('pickup history', client='desk')
        self.assertEqual(records['tickets'], [])

    def test_sealed_export_identity_and_claim_survive_a_second_client(self):
        first = self.ticket()
        self.use('client update', **{**PROFILE, 'client':'west-desk'})
        second = self.use('pickup collect', client='west-desk', export='run01', request='one')
        self.assertEqual(second['sha256'], first['sha256'])
        self.assertNotEqual(second['ticket'], first['ticket'])
        self.use('pickup revoke', client='west-desk', ticket=second['ticket'])
        report = self.use('pickup audit', export='run01')
        self.assertEqual(report['issued'], 2)
        self.assertEqual(report['accounts']['west-desk']['revoked'], 1)
        self.assertEqual(report['accounts']['desk']['active'], 1)
        self.assertEqual(report['digest_conflicts'], [])

    def test_paged_preview_combines_to_same_order_as_download(self):
        ticket = self.ticket()
        first = self.use('export preview', export='run01', limit=1)
        second = self.use('export preview', export='run01', limit=1, after=first['next'])
        empty = self.use('export preview', export='run01', limit=1, after='z')
        download = self.use('pickup download', client='desk', ticket=ticket['ticket'])
        preview = self.use('export preview', export='run01')
        self.assertEqual(first['entries'] + second['entries'], preview['entries'])
        self.assertIsNone(second['next'])
        self.assertEqual(empty['entries'], [])
        self.assertEqual(download['rows'], len(preview['entries']))
        self.assertEqual(download['receipt']['sha256'], preview['sha256'])


class TestGateway(TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.file = Path(temp) / 'concord.sqlite'

    def post(self, route, data):
        status, result = run_request(self.file, 'POST', '/review/' + route, data)
        self.assertEqual(status, 200)
        return result

    def command(self, group, action, payload):
        out = io.StringIO()
        error = io.StringIO()
        document = io.StringIO(json.dumps(payload))
        with redirect_stdout(out), redirect_stderr(error), patch('sys.stdin', document):
            status = main(['--db', str(self.file), group, action])
        return status, json.loads((out if status == 0 else error).getvalue())

    def test_local_routes_discover_action_groups_interleaved_with_health(self):
        status, result = run_request(self.file, 'GET', '/healthz')
        self.assertEqual((status, result), (200, {'ready':True}))
        status, result = run_request(self.file, 'GET', '/routes')
        self.assertEqual(status, 200)
        self.assertEqual(set(result['commands']), {'dictionary','board','forms','report','export','client','pickup'})
        self.assertIn('collect', result['commands']['pickup'])
        self.assertEqual(run_request(self.file, 'GET', '/review/report/summary')[0], 404)
        self.assertEqual(run_request(self.file, 'POST', '/review/report/no-such-action', {})[0], 404)

    def test_cli_http_and_fresh_connections_share_committed_rows(self):
        status, example = self.command('dictionary', 'register', DICTIONARY)
        self.assertEqual(status, 0)
        registry = self.post('dictionary/inspect', {'dictionary':'current'})
        self.assertEqual(registry['dictionary'], example['dictionary'])
        self.post('dictionary/register', LEGACY)
        self.post('board/freeze', BOARD)
        status, _ = self.command('forms', 'submit', {'board':'station','judgments':full()})
        self.assertEqual(status, 0)
        status, result = self.command('report', 'summary', {'board':'station'})
        self.assertEqual(status, 0)
        self.assertEqual(result, self.post('report/summary', {'board':'station'}))
        self.assertEqual(result['same_labels'], 2)
        self.assertEqual(result['paired'], 2)

    def test_cli_reports_rejected_revision_without_partial_commit(self):
        self.post('dictionary/register', DICTIONARY)
        self.post('board/freeze', BOARD)
        original = form('a','east','x-rail')
        self.post('forms/submit', {'board':'station', 'judgments':[original]})
        batch = [form('b','east','y-bus'), {**original,'label':'y-bus'}]
        status, response = self.command('forms', 'submit', {'board':'station', 'judgments':batch})
        self.assertEqual(status, 2)
        self.assertIn('revision', response['error'])
        summary = self.post('report/summary', {'board':'station'})
        self.assertEqual(summary['paired'], 0)
        self.assertEqual(set(summary['missing_side']), {'a','b','c','d'})
        count = self.post('forms/counts', {'board':'station','clip':'b'})
        self.assertEqual(count['events'], 0)

    def test_fuzz_replays_same_revision_schedule_for_fixed_seed(self):
        first = fuzz(63, 3)
        second = fuzz(63, 3)
        self.assertEqual(first, second)
        self.assertIn('seed', first)
        self.assertEqual(first['seed'], 63)
        self.assertEqual(first['rounds'], 3)

    def test_benchmark_reports_wall_and_peak_telemetry(self):
        data = benchmark(20, 2)
        self.assertEqual(data['rows'], 20)
        self.assertEqual(data['rounds'], 2)
        self.assertGreater(data['rows_per_second'], 0)
        self.assertGreater(data['p95_ms'], 0)
        self.assertGreater(data['peak_bytes'], 0)

    def test_cli_does_not_create_artifact_when_json_input_is_invalid(self):
        raw = io.StringIO('{"board":')
        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr), patch('sys.stdin', raw):
            code = main(['--db', str(self.file), 'export', 'create'])
        self.assertEqual(code, 2)
        self.assertEqual(stdout.getvalue(), '')
        self.assertIn('error', json.loads(stderr.getvalue()))
        response = self.post('export/list', {'board':'station'})
        self.assertEqual(response['exports'], [])

    def test_disk_database_keeps_definitions_isolated_between_clients(self):
        self.post('dictionary/register', DICTIONARY)
        self.post('board/freeze', BOARD)
        status, _ = self.command('client', 'update', PROFILE)
        self.assertEqual(status, 0)
        second_profile = {**PROFILE, 'client':'other', 'dictionary':'mobility', 'schema':'family'}
        self.post('client/update', second_profile)
        status, first = self.command('client', 'info', {'client':'desk'})
        self.assertEqual(status, 0)
        _, second = self.command('client', 'info', {'client':'other'})
        self.assertEqual(first['current'], PROFILE)
        self.assertEqual(second['current'], second_profile)
        self.assertEqual(first['previous'], second['previous'])

    def test_cli_uses_file_documents_and_rejects_unknown_export(self):
        sample = self.file.parent / 'current.json'
        sample.write_text(json.dumps(DICTIONARY), encoding='utf-8')
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            status = main(['--db', str(self.file), 'dictionary', 'register', str(sample)])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(stdout.getvalue())['dictionary'], 'current')
        status, error = self.command('export', 'info', {'export':'unknown'})
        self.assertEqual(status, 2)
        self.assertIn('does not exist', error['error'])

    def test_unknown_route_does_not_create_an_empty_database(self):
        self.assertFalse(self.file.exists())
        status, result = run_request(self.file, 'POST', '/other/report/summary', {'board':'station'})
        self.assertEqual(status, 404)
        self.assertEqual(result['error'], 'unknown review route')
        self.assertFalse(self.file.exists())

    def test_cli_preserves_quoted_unicode_dictionary_meaning(self):
        variant = {**DICTIONARY, 'labels':[{'code':'bus','family':'vehicle','meaning':'市区公交车，含“夜班”'}]}
        status, _ = self.command('dictionary', 'register', variant)
        self.assertEqual(status, 0)
        term = self.post('dictionary/term', {'dictionary':'current','code':'bus'})
        self.assertEqual(term['meaning'], '市区公交车，含“夜班”')
        self.assertEqual(term['family'], 'vehicle')
        self.assertEqual(term['code'], 'bus')
        self.assertEqual(term['dictionary'], 'current')
