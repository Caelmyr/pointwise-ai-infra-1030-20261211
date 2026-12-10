from contextlib import contextmanager
from sqlite3 import connect

from .taxonomy import service as taxonomy
from .roster import service as roster
from .forms import service as forms
from .agreement import service as agreement
from .exports import service as exports
from .subscriptions import service as subscriptions
from .pickup import service as pickup

SCHEMA=[taxonomy.DDL,roster.DDL,forms.DDL,exports.DDL,subscriptions.DDL,pickup.DDL]

COMMANDS={
    'dictionary': {'register':taxonomy.register,'inspect':lambda db,d:taxonomy.families(db,d),'term':lambda db,d:taxonomy.term(db,d['dictionary'],d['code']),
                   'diff':taxonomy.diff,'bridge':taxonomy.inventory,'project':taxonomy.project,'bridge-diff':taxonomy.bridge_diff,
                   'search':taxonomy.search_terms,'counts':taxonomy.family_size},
    'board': {'freeze':roster.freeze,'summary':roster.summary,'jobs':roster.intake,'diff':roster.delta,
              'inventory':roster.inventory,'locators':roster.repeated_audio,'window':roster.sample_window,'locale':roster.local_summary},
    'forms': {'submit':forms.submit,'history':forms.trace,'queue':forms.queue,'contributors':forms.contributors,
              'status':forms.slot_status,'exposure':forms.exposure,'diff':forms.compare_slot,'unfinished':forms.pair_queue,'counts':forms.rev_counts},
    'report': {'summary':agreement.summary,'matrix':agreement.matrix,'disputes':agreement.disputes,'pairs':agreement.annotations,
               'transitions':agreement.shifts,'resample':agreement.bootstraps,'risk':agreement.risk,'duration':agreement.paired_durations,
               'exclusions':agreement.exclusions},
    'export': {'create':exports.create,'info':lambda db,d:exports.metadata(db,d['export']),'list':exports.list_exports,'preview':exports.preview,
               'diff':exports.difference,'duration':exports.durations,'locate':exports.locate,'verify':exports.check,
               'locale':exports.subset,'unresolved':exports.unresolved_span,'locale-totals':exports.summary_by_locale},
    'client': {'update':subscriptions.attach,'info':subscriptions.describe,'impact':subscriptions.impact,'audience':subscriptions.audience,
               'configured':subscriptions.configured_schema,'history':subscriptions.versions_for_board,'peers':subscriptions.peers,'support':subscriptions.edition_support},
    'pickup': {'collect':pickup.collect,'download':pickup.download,'revoke':pickup.revoke,'history':pickup.trail,'check':pickup.check,
               'request':pickup.by_request,'audit':pickup.audit_export,'board-history':pickup.board_history,'verify':pickup.verified_receipt,'active':pickup.active_exports},
}
WRITES={('dictionary','register'),('board','freeze'),('forms','submit'),('export','create'),('client','update'),('pickup','collect'),('pickup','revoke')}


@contextmanager
def open_review(database):
    conn=connect(database)
    try:
        conn.execute('PRAGMA foreign_keys = ON')
        conn.execute('PRAGMA journal_mode = WAL')
        conn.executescript('\n'.join(SCHEMA))
        yield conn
    finally:
        conn.close()


def execute(conn,area,verb,data):
    if not isinstance(data,dict):
        raise ValueError('expected one JSON object')
    handler=COMMANDS[area][verb]
    with conn:
        conn.execute('BEGIN IMMEDIATE' if (area,verb) in WRITES else 'BEGIN')
        return handler(conn,data)
