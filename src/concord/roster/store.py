from dataclasses import asdict
from hashlib import blake2b
from json import dumps

DDL = '''
CREATE TABLE IF NOT EXISTS boards (
    board TEXT PRIMARY KEY,
    dictionary TEXT NOT NULL REFERENCES dictionaries(name),
    first_role TEXT NOT NULL,
    second_role TEXT NOT NULL,
    seal TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS clips (
    board TEXT NOT NULL REFERENCES boards(board),
    clip TEXT NOT NULL,
    locator TEXT NOT NULL,
    length_ms INTEGER NOT NULL,
    locale TEXT NOT NULL,
    PRIMARY KEY(board,clip)
);
CREATE INDEX IF NOT EXISTS clips_by_locale ON clips(board,locale,clip);
'''


def load(conn, board):
    record=conn.execute('SELECT dictionary,first_role,second_role,seal FROM boards WHERE board=?',(board,)).fetchone()
    if record is None:
        raise KeyError('unknown review board')
    return {'board':board,'dictionary':record[0],'roles':list(record[1:3]),'seal':record[3]}


def put(conn, board):
    digest=blake2b(dumps(asdict(board),sort_keys=True).encode(),digest_size=32).hexdigest()
    before=conn.execute('SELECT seal FROM boards WHERE board=?',(board.board,)).fetchone()
    if before:
        if digest!=before[0]:
            raise ValueError('board already bound to frozen roster')
        return False
    conn.execute('INSERT INTO boards VALUES (?,?,?,?,?)',(board.board,board.dictionary,*board.roles,digest))
    conn.executemany('INSERT INTO clips VALUES (?,?,?,?,?)',((board.board,clip.clip,clip.locator,clip.length_ms,clip.locale) for clip in board.clips))
    return True


def rows(conn,board):
    items=conn.execute('SELECT clip,locator,length_ms,locale FROM clips WHERE board=? ORDER BY clip',(board,))
    return {clip:{'clip':clip,'locator':location,'length_ms':length,'locale':locale} for clip,location,length,locale in items}
