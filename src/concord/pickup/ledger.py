from uuid import uuid4

DDL='''
CREATE TABLE IF NOT EXISTS pickup_tickets (
    ticket TEXT PRIMARY KEY,
    client TEXT NOT NULL,
    profile_version INTEGER NOT NULL,
    request TEXT NOT NULL,
    export TEXT NOT NULL REFERENCES exports(export),
    digest TEXT NOT NULL,
    revoked BOOLEAN NOT NULL DEFAULT 0,
    UNIQUE(client,request),
    FOREIGN KEY(client,profile_version) REFERENCES client_versions(client,version)
);
'''

FIELDS=['ticket','client','profile_version','request','export','sha256','revoked']


def record(row):
    result=dict(zip(FIELDS,row))
    result['revoked']=bool(result['revoked'])
    return result


def get(conn,ticket):
    item=conn.execute('SELECT * FROM pickup_tickets WHERE ticket=?',(ticket,)).fetchone()
    return None if item is None else record(item)


def find(conn,client,request):
    item=conn.execute('SELECT * FROM pickup_tickets WHERE client=? AND request=?',(client,request)).fetchone()
    return None if item is None else record(item)


def grant(conn,claim,version,digest):
    ticket=uuid4().hex
    conn.execute('INSERT INTO pickup_tickets(ticket,client,profile_version,request,export,digest) VALUES (?,?,?,?,?,?)',
                 (ticket,claim.client,version,claim.request,claim.export,digest))
    return get(conn,ticket)


def history(conn,client,limit):
    return [record(row) for row in conn.execute('SELECT * FROM pickup_tickets WHERE client=? ORDER BY rowid DESC LIMIT ?',
                                                (client,limit))]
