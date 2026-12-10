from collections import defaultdict
from ..forms.service import active
from ..roster.contracts import int_value
from ..roster.service import snapshot
from ..taxonomy.contracts import ident
from ..taxonomy.service import meta
from .contracts import FAMILY, LEAF, MISSING_SIDE, SAME_REVIEWER, Query
from .measure import confusion, correlate, layer_stats, score, unsupported_rows


def population(conn, body):
    query=Query.read(body)
    board,roster=snapshot(conn,query.board)
    if query.locale is not None:
        roster={clip:row for clip,row in roster.items() if row['locale']==query.locale}
    header=meta(conn,board['dictionary'])
    pairs,pending,repeat=correlate(board['roles'],roster,active(conn,query.board),
                                  board['dictionary'],header['bridge'])
    return board,roster,pairs,pending,repeat


def _layers(pairs):
    return {layer:layer_stats(pairs,layer) for layer in (LEAF,FAMILY)}


def summary(conn, body):
    board,roster,pairs,pending,repeats=population(conn,body)
    return {'board':board['board'],'seal':board['seal'],'roster':len(roster),
            'independent_pairs':len(pairs),'missing_side':pending,'same_reviewer':repeats,
            'layers':_layers(pairs),
            # Legacy flat keys mirror the leaf layer for older readers.
            **score(pairs)}


def exclusions(conn,body):
    board,roster,pairs,pending,repeat=population(conn,body)
    clips={key:row for key,row in roster.items()}
    receipts=active(conn,board['board'])
    missing=[{'clip':key,'reason':MISSING_SIDE,'locale':clips[key]['locale'],'missing':[
        role for role in board['roles']
        if role not in receipts.get(key,{})]} for key in pending]
    duplicates=[{'clip':key,'reason':SAME_REVIEWER,'locale':clips[key]['locale']} for key in repeat]
    layers={}
    for layer in (LEAF,FAMILY):
        unsupported=unsupported_rows(pairs,layer)
        layers[layer]={'unsupported':unsupported,
                       'uncomparable':[row['clip'] for row in unsupported],
                       'disagreements':sorted(pair.clip for pair in pairs
                                              if pair.unsupported_reason(layer) is None
                                              and not pair.agrees_at(layer))}
    return {'board':board['board'],'roster':len(roster),'independent_pairs':len(pairs),
            'missing_side':sorted(missing,key=lambda row:row['clip']),
            'same_reviewer':sorted(duplicates,key=lambda row:row['clip']),'layers':layers}


def matrix(conn, body):
    board,roster,pairs,_,_=population(conn,body)
    return {'board':board['board'],'cell_count':len(pairs),
            'layers':{layer:{'confusions':confusion(pairs,layer)} for layer in (LEAF,FAMILY)}}


def disputes(conn,body):
    board,_,pairs,_,_=population(conn,body)
    layer=body.get('layer',LEAF)
    if layer not in (LEAF,FAMILY):
        raise ValueError('layer must be leaf or family')
    rows=[pair.row(layer) for pair in pairs
          if pair.unsupported_reason(layer) is None and not pair.agrees_at(layer)]
    limit=int_value(body.get('limit',40),1,1000)
    return {'board':board['board'],'layer':layer,'disputes':rows[:limit],
            'remaining':max(0,len(rows)-limit)}


def annotations(conn,body):
    board,_,pairs,pending,repeat=population(conn,body)
    start=ident(body['after']) if body.get('after') else ''
    limit=int_value(body.get('limit',50),1,2000)
    output=[pair.row() for pair in pairs if pair.clip>start]
    return {'board':board['board'],'pairs':output[:limit],'next':output[limit-1]['clip'] if len(output)>limit else None,
            'missing_sides':len(pending),'duplicate_reviewer':len(repeat)}


def shifts(conn, body):
    board,_,pairs,_,_=population(conn,body)
    counts=defaultdict(list)
    for pair in pairs:
        counts[pair.left['dictionary'],pair.right['dictionary']].append(pair)
    return {'board':board['board'],'transitions':[
        {'left':left,'right':right,'layers':_layers(rows)} for (left,right),rows in sorted(counts.items())]}


def bootstraps(conn,body):
    from random import Random

    board,_,pairs,_,_=population(conn,body)
    rounds=int_value(body.get('rounds',20),1,100)
    seed=int_value(body.get('seed',0),0,2**31-1)
    layer=body.get('layer',LEAF)
    if layer not in (LEAF,FAMILY):
        raise ValueError('layer must be leaf or family')
    eligible=[pair for pair in pairs if (pair.leaf_supported if layer==LEAF else pair.family_supported)]
    random=Random(seed)
    if len(eligible)>20_000:
        raise ValueError('selected population exceeds resampling cap')
    runs=[]
    for _ in range(rounds):
        sample=random.choices(eligible,k=len(eligible)) if eligible else []
        runs.append(layer_stats(sample,layer)['agreement'])
    return {'board':board['board'],'layer':layer,'observed_pairs':len(eligible),'seed':seed,'replicates':runs}


def risk(conn,body):
    board,roster,pairs,pending,repeat=population(conn,body)
    total=sum(row['length_ms'] for row in roster.values())
    missing=sum(roster[key]['length_ms'] for key in pending+repeat)
    conflicting=sum(pair.duration for pair in pairs if pair.leaf_supported and not pair.agrees_at(LEAF))
    return {'board':board['board'],'all_ms':total,'missing_ms':missing,'conflict_ms':conflicting,
            'matched_ms':total-missing-conflicting}


def paired_durations(conn,body):
    board,roster,pairs,pending,repeat=population(conn,body)
    group={locale:{'complete':0,'missing':0,'duplicate_reviewer':0,'discordant':0}
           for locale in sorted({item['locale'] for item in roster.values()})}
    for pair in pairs:
        bucket=group[pair.locale]
        if pair.leaf_supported:
            bucket['complete']+=pair.duration
            if not pair.agrees_at(LEAF):
                bucket['discordant']+=pair.duration
    for missing,field in ((pending,'missing'),(repeat,'duplicate_reviewer')):
        for clip in missing:
            item=roster[clip]
            group[item['locale']][field]+=item['length_ms']
    return {'board':board['board'],'language_durations':group}
