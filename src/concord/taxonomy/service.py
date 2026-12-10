from .catalog import DDL, header, lookup_many, put
from .contracts import Dictionary, ident


def register(conn, body):
    edition = Dictionary.read(body)
    digest, created = put(conn, edition)
    return {'dictionary': edition.version, 'digest': digest, 'created': created, 'labels': len(edition.labels)}


def meta(conn, name):
    return header(conn, ident(name))


def labels(conn, name, family=None):
    meta(conn, name)
    return lookup_many(conn, name, family=ident(family) if family is not None else None)


def term(conn, name, code):
    row = conn.execute('''SELECT l.family,l.meaning,d.bridge FROM labels l JOIN dictionaries d ON l.dictionary=d.name
                          WHERE l.dictionary=? AND l.code=?''', (ident(name),ident(code))).fetchone()
    if row is None:
        raise KeyError('dictionary lacks label')
    return {'dictionary': name, 'code': code, 'family': row[0], 'meaning': row[1], 'bridge': row[2]}


def diff(conn, body):
    old_name, new_name = body['old'],body['new']
    previous, current = labels(conn,old_name), labels(conn,new_name)
    lost = sorted(previous.keys() - current.keys())
    added = sorted(current.keys() - previous.keys())
    modified = [{'code': code, 'previous': previous[code], 'current': current[code]}
                for code in sorted(previous.keys() & current.keys()) if previous[code] != current[code]]
    return {'old': old_name, 'new': new_name, 'retired': lost, 'added': added, 'changed': modified,
            'shared_bridge': meta(conn,old_name)['bridge']==meta(conn,new_name)['bridge']}


def families(conn, body):
    dictionary = body['dictionary']
    shape = meta(conn,dictionary)
    items = {}
    for code, term_ in labels(conn,dictionary).items():
        items.setdefault(term_['family'],[]).append(code)
    return {**shape, 'families': items}


def inventory(conn, body):
    bridge = ident(body['bridge'])
    rows = conn.execute('SELECT name FROM dictionaries WHERE bridge=? ORDER BY name',(bridge,))
    return {'bridge':bridge,'dictionaries':[header(conn,row[0]) for row in rows]}


def project(conn, body):
    name = ident(body['dictionary'])
    catalogue = labels(conn, name)
    known = []
    unknown = []
    for code in map(ident, body['codes']):
        entry = catalogue.get(code)
        if entry is None:
            unknown.append(code)
        else:
            known.append({'label': code, 'family': entry['family']})
    return {'dictionary': name, 'bridge': meta(conn,name)['bridge'], 'known': known, 'unknown': unknown}


def bridge_diff(conn, body):
    left, right = body['left'],body['right']
    before = families(conn, {'dictionary': left})
    after = families(conn, {'dictionary': right})
    parents = before['families'].keys() | after['families'].keys()
    changed = []
    for group in sorted(parents):
        old_codes = set(before['families'].get(group,[]))
        new_codes = set(after['families'].get(group,[]))
        if old_codes != new_codes:
            changed.append({'family': group, 'removed': sorted(old_codes-new_codes), 'introduced': sorted(new_codes-old_codes)})
    return {'bridge': before['bridge'], 'comparable': before['bridge']==after['bridge'], 'changes': changed}


def search_terms(conn, body):
    from .contracts import prose

    query = prose(body['phrase'], 75).casefold()
    records = labels(conn, body['dictionary'])
    return {'dictionary': body['dictionary'], 'terms': [row for row in records.values()
                                                         if query in row['meaning'].casefold() or query in row['code']]}


def family_size(conn,body):
    dictionary=ident(body['dictionary'])
    groups=families(conn,{'dictionary':dictionary})
    counts={group:len(codes) for group,codes in groups['families'].items()}
    return {'dictionary':dictionary,'counts':counts,'total_labels':sum(counts.values())}
