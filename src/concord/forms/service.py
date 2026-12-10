from collections import Counter
from ..roster.service import lookup, snapshot
from ..taxonomy.contracts import ident
from ..taxonomy.service import term
from .contracts import Judgment
from .journal import DDL, append, latest, versions


def submit(conn,body):
    board,clips=snapshot(conn,body['board'])
    arrivals=body['judgments']
    if not isinstance(arrivals,list) or len(arrivals)>50000:
        raise ValueError('judgments must be a bounded list')
    total=0
    for data in arrivals:
        event=Judgment.read(board['board'], data)
        if event.clip not in clips or event.role not in board['roles']:
            raise ValueError('judgment outside clip or role schedule')
        term(conn,event.dictionary,event.label)
        total+=append(conn,event)
    return {'board':board['board'],'recorded':total,'repeats':len(arrivals)-total}


def active(conn,name):
    return latest(conn,ident(name))


def trace(conn,body):
    board,clip=lookup(conn,body['board'],body['clip'])
    return {'board':board['board'],'clip':clip['clip'],'history':{
        role:versions(conn,board['board'],clip['clip'],role) for role in board['roles']}}


def queue(conn,body):
    board,clips=snapshot(conn,body['board'])
    role=ident(body['role'])
    if role not in board['roles']:
        raise KeyError('unknown review role')
    heads=active(conn,board['board'])
    assigned=[key for key in clips if role in heads.get(key,{})]
    return {'board':board['board'],'role':role,'submitted':assigned,'outstanding':sorted(clips.keys()-set(assigned))}


def contributors(conn,body):
    board,clips=snapshot(conn,body['board'])
    latest_rows=active(conn,board['board'])
    counts={role:Counter() for role in board['roles']}
    time={role:Counter() for role in board['roles']}
    for key,receipts in latest_rows.items():
        for role,receipt in receipts.items():
            counts[role][receipt['by']]+=1
            time[role][receipt['by']]+=clips[key]['length_ms']
    return {'board':board['board'],'roles':{role:[{'reviewer': reviewer,'clips':count,'total_ms':time[role][reviewer]}
                for reviewer,count in sorted(values.items())] for role,values in counts.items()}}


def slot_status(conn,body):
    board,clip=lookup(conn,body['board'],body['clip'])
    picks=active(conn,board['board']).get(clip['clip'],{})
    return {'clip':clip['clip'],'roles':{role:picks.get(role) for role in board['roles']},
            'both_assigned': all(role in picks for role in board['roles'])}


def exposure(conn,body):
    board,clips=snapshot(conn,body['board'])
    seen=active(conn,board['board'])
    stats={role:Counter() for role in board['roles']}
    for name,value in clips.items():
        for role in seen.get(name,{}):
            stats[role][value['locale']]+=1
    return {'board':board['board'],'observed':{role:dict(sorted(counts.items())) for role,counts in stats.items()}}


def compare_slot(conn,body):
    records=trace(conn,body)['history']
    role=ident(body['role'])
    left,right=body['before'],body['after']
    values={entry['revision']:entry for entry in records[role]}
    previous, current=values[left],values[right]
    fields=['by','dictionary','label']
    return {'clip':body['clip'],'role':role,'revisions':[left,right],
            'changes':{field:[previous[field],current[field]] for field in fields if previous[field]!=current[field]}}


def pair_queue(conn,body):
    board,clips=snapshot(conn,body['board'])
    tickets=active(conn,board['board'])
    result=[]
    for clip,entry in clips.items():
        forms=tickets.get(clip,{})
        missing=[role for role in board['roles'] if role not in forms]
        if missing:
            result.append({'clip':clip,'locale':entry['locale'],'missing':missing})
    return {'board':board['board'],'pending':result,'finished_pairs':len(clips)-len(result)}


def rev_counts(conn,body):
    board,clip=lookup(conn,body['board'],body['clip'])
    grouped={role:0 for role in board['roles']}
    for role in grouped:
        grouped[role]=len(versions(conn,board['board'],clip['clip'],role))
    return {'board':board['board'],'clip':clip['clip'],'revisions':grouped,'events':sum(grouped.values())}
