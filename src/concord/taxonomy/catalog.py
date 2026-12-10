from dataclasses import asdict
from hashlib import sha256
from json import dumps

DDL = '''
CREATE TABLE IF NOT EXISTS dictionaries (
    name TEXT PRIMARY KEY,
    bridge TEXT NOT NULL,
    language TEXT NOT NULL,
    digest TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS labels (
    dictionary TEXT NOT NULL REFERENCES dictionaries(name),
    code TEXT NOT NULL,
    family TEXT NOT NULL,
    meaning TEXT NOT NULL,
    PRIMARY KEY(dictionary,code)
);
CREATE INDEX IF NOT EXISTS labels_by_family ON labels(dictionary,family,code);
'''


def put(conn, dictionary):
    binary = dumps(asdict(dictionary), ensure_ascii=False, sort_keys=True).encode('utf-8')
    digest = sha256(binary).hexdigest()
    previous = conn.execute('SELECT digest FROM dictionaries WHERE name=?', (dictionary.version,)).fetchone()
    if previous:
        if previous[0] != digest:
            raise ValueError('dictionary version already sealed')
        return digest, False
    conn.execute('INSERT INTO dictionaries VALUES (?,?,?,?)',
                 (dictionary.version, dictionary.bridge, dictionary.language, digest))
    conn.executemany('INSERT INTO labels VALUES (?,?,?,?)',
                     ((dictionary.version, row.code, row.family, row.meaning) for row in dictionary.labels))
    return digest, True


def header(conn, name):
    row = conn.execute('SELECT bridge,language,digest FROM dictionaries WHERE name=?', (name,)).fetchone()
    if row is None:
        raise KeyError('unknown dictionary')
    return {'dictionary': name, 'bridge': row[0], 'language': row[1], 'digest': row[2]}


def lookup_many(conn, dictionary, *, family=None):
    if family is None:
        query, args = 'SELECT code,family,meaning FROM labels WHERE dictionary=? ORDER BY code', (dictionary,)
    else:
        query, args = 'SELECT code,family,meaning FROM labels WHERE dictionary=? AND family=? ORDER BY code', (dictionary,family)
    return {code: {'code': code, 'family': group, 'meaning': explanation}
            for code, group, explanation in conn.execute(query,args)}
