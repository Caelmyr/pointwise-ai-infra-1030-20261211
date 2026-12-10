DDL = '''
CREATE TABLE IF NOT EXISTS judgments (
    board TEXT NOT NULL,
    clip TEXT NOT NULL,
    role TEXT NOT NULL,
    revision INTEGER NOT NULL,
    reviewer TEXT NOT NULL,
    dictionary TEXT NOT NULL,
    label TEXT NOT NULL,
    PRIMARY KEY(board,clip,role,revision),
    FOREIGN KEY(board,clip) REFERENCES clips(board,clip),
    FOREIGN KEY(dictionary,label) REFERENCES labels(dictionary,code)
);
CREATE TABLE IF NOT EXISTS heads (
    board TEXT NOT NULL,
    clip TEXT NOT NULL,
    role TEXT NOT NULL,
    revision INTEGER NOT NULL,
    PRIMARY KEY(board,clip,role),
    FOREIGN KEY(board,clip,role,revision) REFERENCES judgments(board,clip,role,revision)
);
'''


def append(conn,event):
    prior=conn.execute('SELECT reviewer,dictionary,label FROM judgments WHERE board=? AND clip=? AND role=? AND revision=?',event.identity()).fetchone()
    if prior:
        if prior!=(event.by,event.dictionary,event.label):
            raise ValueError('revision conflict')
        return False
    conn.execute('INSERT INTO judgments VALUES (?,?,?,?,?,?,?)',event.row())
    conn.execute('''INSERT INTO heads VALUES (?,?,?,?) ON CONFLICT(board,clip,role)
                    DO UPDATE SET revision=excluded.revision WHERE excluded.revision>heads.revision''',event.identity())
    return True


def latest(conn,board):
    data=conn.execute('''SELECT j.clip,j.role,j.revision,j.reviewer,j.dictionary,j.label,l.family,d.bridge
                         FROM heads h JOIN judgments j USING(board,clip,role,revision)
                         JOIN labels l ON j.dictionary=l.dictionary AND j.label=l.code
                         JOIN dictionaries d ON j.dictionary=d.name WHERE h.board=? ORDER BY j.clip,j.role''',(board,))
    result={}
    for clip,role,revision,reviewer,dictionary,label,family,bridge in data:
        slots=result.setdefault(clip,{})
        slots[role]={'role':role,'revision':revision,'by':reviewer,'dictionary':dictionary,'label':label,'family':family,'bridge':bridge}
    return result


def versions(conn,board,clip,role):
    sql='''SELECT revision,reviewer,dictionary,label FROM judgments WHERE board=? AND clip=? AND role=? ORDER BY revision DESC'''
    return [{'revision':revision,'by':owner,'dictionary':dictionary,'label':label}
            for revision,owner,dictionary,label in conn.execute(sql,(board,clip,role))]
