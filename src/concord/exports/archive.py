from csv import DictReader,DictWriter
from hashlib import sha256
from io import StringIO
from json import dumps,loads

FIELDS=['clip','locator','locale','label','length_ms']
DDL='''
CREATE TABLE IF NOT EXISTS exports (
    export TEXT PRIMARY KEY,
    board TEXT NOT NULL REFERENCES boards(board),
    schema_mode TEXT NOT NULL,
    dictionary TEXT NOT NULL,
    digest TEXT NOT NULL,
    csv TEXT NOT NULL,
    manifest TEXT NOT NULL
);
'''


def compose(lines):
    stream=StringIO()
    writer=DictWriter(stream,fieldnames=FIELDS,lineterminator='\n')
    writer.writeheader()
    writer.writerows(lines)
    raw=stream.getvalue()
    return raw,sha256(raw.encode()).hexdigest()


def parse(data):
    rows=DictReader(StringIO(data))
    return [{**item,'length_ms':int(item['length_ms'])} for item in rows]


def store(conn,name,board,mode,dictionary,digest,content,manifest):
    conn.execute('INSERT INTO exports VALUES (?,?,?,?,?,?,?)',(name,board,mode,dictionary,digest,content,dumps(manifest)))


def get(conn,name):
    row=conn.execute('SELECT board,schema_mode,dictionary,digest,csv,manifest FROM exports WHERE export=?',(name,)).fetchone()
    if row is None:
        return None
    board,mode,dictionary,digest,content,manifest=row
    return {'export':name,'board':board,'schema':mode,'dictionary':dictionary,'sha256':digest,'csv':content,**loads(manifest)}
