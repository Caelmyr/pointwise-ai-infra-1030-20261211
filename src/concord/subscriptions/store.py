from json import dumps,loads

DDL='''
CREATE TABLE IF NOT EXISTS client_versions (
   client TEXT NOT NULL,
   version INTEGER NOT NULL,
   schema_mode TEXT NOT NULL,
   dictionary TEXT NOT NULL,
   boards TEXT NOT NULL,
   PRIMARY KEY (client,version)
);
CREATE TABLE IF NOT EXISTS clients (
   client TEXT PRIMARY KEY,
   version INTEGER NOT NULL,
   FOREIGN KEY (client,version) REFERENCES client_versions(client,version)
);
'''


def read(conn,client,version=None):
    if version is None:
        entry=conn.execute('SELECT version FROM clients WHERE client=?',(client,)).fetchone()
        if entry is None:
            return None
        version=entry[0]
    entry=conn.execute('SELECT schema_mode,dictionary,boards FROM client_versions WHERE client=? AND version=?',(client,version)).fetchone()
    if entry is None:
        return None
    return {'client':client,'version':version,'schema':entry[0],'dictionary':entry[1],'boards':loads(entry[2])}


def put(conn,profile):
    conn.execute('INSERT INTO client_versions VALUES (?,?,?,?,?)',(profile.client,profile.version,profile.mode,profile.dictionary,dumps(profile.boards)))
    conn.execute('''INSERT INTO clients VALUES (?,?) ON CONFLICT(client)
                    DO UPDATE SET version=excluded.version''',(profile.client,profile.version))


def history(conn,client):
    versions=conn.execute('SELECT version FROM client_versions WHERE client=? ORDER BY version DESC',(client,))
    return [read(conn,client,version) for version, in versions]
