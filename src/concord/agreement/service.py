from collections import defaultdict
from ..forms.service import active
from ..roster.contracts import int_value
from ..roster.service import snapshot
from ..taxonomy.contracts import ident
from .contracts import Query
from .measure import confusion, correlate, score


def population(conn, body):
    query=Query.read(body)
    board,roster=snapshot(conn,query.board)
    if query.locale is not None:
        roster={clip:row for clip,row in roster.items() if row['locale']==query.locale}
    pairs,pending,repeat=correlate(board['roles'],roster,active(conn,query.board))
    return board,roster,pairs,pending,repeat


def summary(conn, body):
    board,roster,pairs,pending,repeats=population(conn,body)
    return {'board':board['board'],'seal':board['seal'],'roster':len(roster),'missing_side':pending,
            'same_reviewer':repeats,**score(pairs)}


def matrix(conn, body):
    board,roster,pairs,_,_=population(conn,body)
    by_language={entry['locale']:[] for entry in roster.values()}
    for pair in pairs:
        by_language[pair.locale].append(pair)
    return {'board':board['board'],'cell_count':len(pairs),'confusions':confusion(pairs),
            'by_locale':{language:confusion(rows) for language,rows in sorted(by_language.items())}}


def disputes(conn,body):
    board,_,pairs,_,_=population(conn,body)
    limit=int_value(body.get('limit',40),1,1000)
    rows=[pair.row() for pair in pairs if not pair.matches]
    return {'board':board['board'],'disputes':rows[:limit],'remaining':max(0,len(rows)-limit)}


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
        {'left':left,'right':right,**score(rows)} for (left,right),rows in sorted(counts.items())]}


def bootstraps(conn,body):
    from random import Random

    board,_,pairs,_,_=population(conn,body)
    rounds=int_value(body.get('rounds',20),1,100)
    seed=int_value(body.get('seed',0),0,2**31-1)
    random=Random(seed)
    if len(pairs)>20_000:
        raise ValueError('selected population exceeds resampling cap')
    runs=[]
    for _ in range(rounds):
        sample=random.choices(pairs,k=len(pairs)) if pairs else []
        summary=score(sample)
        runs.append(summary['agreement'])
    return {'board':board['board'],'observed_pairs':len(pairs),'seed':seed,'replicates':runs}


def risk(conn,body):
    board,roster,pairs,pending,repeat=population(conn,body)
    total=sum(row['length_ms'] for row in roster.values())
    missing=sum(roster[key]['length_ms'] for key in pending+repeat)
    conflicting=sum(pair.duration for pair in pairs if not pair.matches)
    return {'board':board['board'],'all_ms':total,'missing_ms':missing,'conflict_ms':conflicting,
            'matched_ms':total-missing-conflicting}


def paired_durations(conn,body):
    board,roster,pairs,pending,repeat=population(conn,body)
    group={locale:{'complete':0,'missing':0,'duplicate_reviewer':0,'discordant':0}
           for locale in sorted({item['locale'] for item in roster.values()})}
    for pair in pairs:
        bucket=group[pair.locale]
        bucket['complete']+=pair.duration
        if not pair.matches:
            bucket['discordant']+=pair.duration
    for missing,field in ((pending,'missing'),(repeat,'duplicate_reviewer')):
        for clip in missing:
            item=roster[clip]
            group[item['locale']][field]+=item['length_ms']
    return {'board':board['board'],'language_durations':group}
