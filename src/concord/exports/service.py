from collections import Counter
from ..agreement.contracts import FAMILY, LEAF, MISSING_SIDE, SAME_REVIEWER
from ..agreement.service import population
from ..roster.contracts import int_value
from ..taxonomy.contracts import ident
from ..taxonomy.service import labels, meta
from .archive import DDL, compose, get, parse, store
from .contracts import Offer


def _exclusion(pair, layer, reason):
    entry={'clip':pair.clip,'locale':pair.locale,'reason':reason,
           'left_dictionary':pair.left['dictionary'],'right_dictionary':pair.right['dictionary']}
    if layer==FAMILY:
        entry['left_bridge']=pair.left['bridge']
        entry['right_bridge']=pair.right['bridge']
        entry['left_family']=pair.left['family']
        entry['right_family']=pair.right['family']
    else:
        entry['left_label']=pair.left['label']
        entry['right_label']=pair.right['label']
    return entry


def create(conn,body):
    offer=Offer.read(body)
    layer=offer.granularity
    before=get(conn,offer.export)
    if before is not None:
        if before['board']!=offer.board or before['granularity']!=layer:
            raise ValueError('export identifier already taken')
        return {'status':'existing',**metadata(conn,offer.export)}
    board,roster,pairs,pending,repeat=population(conn,body)
    board_header=meta(conn,board['dictionary'])
    known=set(labels(conn,board['dictionary']))
    line=[]
    excluded=[]
    for clip in pending:
        excluded.append({'clip':clip,'locale':roster[clip]['locale'],'reason':MISSING_SIDE})
    for clip in repeat:
        excluded.append({'clip':clip,'locale':roster[clip]['locale'],'reason':SAME_REVIEWER})
    for pair in pairs:
        reason=pair.unsupported_reason(layer)
        if reason is not None:
            excluded.append(_exclusion(pair,layer,reason))
            continue
        if not pair.agrees_at(layer):
            excluded.append(_exclusion(pair,layer,'different_'+layer))
            continue
        row=roster[pair.clip]
        if layer==LEAF:
            if pair.left['label'] not in known:
                excluded.append(_exclusion(pair,layer,'label_not_in_board_dictionary'))
                continue
            label=pair.left['label']
        else:
            label=pair.left['family']
        line.append({**row,'label':label})
    excluded.sort(key=lambda entry:entry['clip'])
    document,digest=compose(line)
    if layer==LEAF:
        identity={'schema':LEAF,'dictionary':board['dictionary'],'digest':board_header['digest']}
        stored_dictionary=board['dictionary']
    else:
        bridge=board_header['bridge']
        sources=set()
        for pair in pairs:
            if pair.family_supported and pair.agrees_at(FAMILY):
                sources.add(pair.left['dictionary'])
                sources.add(pair.right['dictionary'])
        identity={'schema':FAMILY,'bridge':bridge,'dictionaries':sorted(sources)}
        stored_dictionary=bridge
    report={'roster_seal':board['seal'],'granularity':layer,'label_identity':identity,
            'included':len(line),'unresolved':sorted(entry['clip'] for entry in excluded),
            'exclusions':excluded,
            'label_counts':dict(sorted(Counter(entry['label'] for entry in line).items()))}
    store(conn,offer.export,offer.board,layer,stored_dictionary,digest,document,report)
    return {'status':'prepared',**metadata(conn,offer.export)}


def fetch(conn,name):
    result=get(conn,ident(name))
    if result is None:
        raise KeyError('export does not exist')
    return result


def metadata(conn,name):
    return {field:value for field,value in fetch(conn,name).items() if field!='csv'}


def list_exports(conn,body):
    board=ident(body['board'])
    values=conn.execute('SELECT export FROM exports WHERE board=? ORDER BY export',(board,))
    return {'board':board,'exports':[metadata(conn,name) for name, in values]}


def preview(conn,body):
    name=ident(body['export'])
    cutoff=ident(body['after']) if body.get('after') else ''
    maximum=int_value(body.get('limit',20),1,2000)
    result=fetch(conn,name)
    rows=[row for row in parse(result['csv']) if row['clip']>cutoff]
    return {'export':name,'schema':result['schema'],'entries':rows[:maximum],
            'next':rows[maximum-1]['clip'] if len(rows)>maximum else None,'sha256':result['sha256']}


def difference(conn,body):
    a,b=(fetch(conn,body[name]) for name in ('left','right'))
    old={row['clip']:row['label'] for row in parse(a['csv'])}
    new={row['clip']:row['label'] for row in parse(b['csv'])}
    changes=[{'clip':key,'old':old[key],'new':new[key]} for key in sorted(old.keys()&new.keys()) if old[key]!=new[key]]
    return {'left':a['export'],'right':b['export'],'added':sorted(new.keys()-old.keys()),
            'removed':sorted(old.keys()-new.keys()),'changed':changes,'same_schema':(a['schema'],a['dictionary'])==(b['schema'],b['dictionary'])}


def durations(conn,body):
    record=fetch(conn,body['export'])
    items=parse(record['csv'])
    groups={}
    for item in items:
        group=groups.setdefault(item['label'],{'clips':0,'length_ms':0})
        group['clips']+=1
        group['length_ms']+=item['length_ms']
    return {'export':record['export'],'dictionary':record['dictionary'],'totals':groups,
            'ms':sum(value['length_ms'] for value in groups.values())}


def locate(conn,body):
    record=fetch(conn,body['export'])
    target=ident(body['clip'])
    for entry in parse(record['csv']):
        if entry['clip']==target:
            return {'export':record['export'],'included':True,'entry':entry}
    reason=next((item['reason'] for item in record['exclusions'] if item['clip']==target),None)
    return {'export':record['export'],'included':False,'unresolved':target in record['unresolved'],'reason':reason}


def check(conn,body):
    from hashlib import sha256

    export=fetch(conn,body['export'])
    content=export['csv'].encode()
    actual=sha256(content).hexdigest()
    expected=body.get('expected',export['sha256'])
    return {'export':export['export'],'bytes':len(content),'sha256':actual,
            'matches_expected':actual==expected,'matches_record':actual==export['sha256']}


def subset(conn,body):
    manifest=fetch(conn,body['export'])
    locale=ident(body['locale'])
    lines=[item for item in parse(manifest['csv']) if item['locale']==locale]
    content,digest=compose(lines)
    return {'export':manifest['export'],'locale':locale,'rows':len(lines),'schema':manifest['schema'],
            'csv':content,'sha256':digest,'parent_sha256':manifest['sha256']}


def unresolved_span(conn,body):
    manifest=fetch(conn,body['export'])
    start=ident(body['after']) if body.get('after') else ''
    cap=int_value(body.get('limit',50),1,1000)
    records=[entry for entry in manifest['exclusions'] if entry['clip']>start]
    return {'export':manifest['export'],'pending':[entry['clip'] for entry in records[:cap]],
            'exclusions':records[:cap],'remaining':max(0,len(records)-cap),
            'next':records[cap-1]['clip'] if len(records)>cap else None}


def summary_by_locale(conn,body):
    manifest=fetch(conn,body['export'])
    counts={}
    for row in parse(manifest['csv']):
        group=counts.setdefault(row['locale'],{'included':0,'duration_ms':0})
        group['included']+=1
        group['duration_ms']+=row['length_ms']
    return {'export':manifest['export'],'schema':manifest['schema'],'granularity':manifest['granularity'],
            'by_locale':counts,'unresolved':len(manifest['unresolved'])}
