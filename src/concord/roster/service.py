from collections import Counter
from ..taxonomy.contracts import ident
from ..taxonomy.service import meta
from .contracts import Board, int_value
from .store import DDL, load, put, rows


def freeze(conn, body):
    board=Board.read(body)
    dictionary=meta(conn,board.dictionary)
    created=put(conn,board)
    return {**load(conn,board.board),'created':created,'clips':len(board.clips),'bridge':dictionary['bridge']}


def snapshot(conn, name):
    return load(conn,ident(name)),rows(conn,name)


def summary(conn, body):
    board, clips=snapshot(conn,body['board'])
    languages=Counter(item['locale'] for item in clips.values())
    durations=Counter()
    for item in clips.values():
        durations[item['locale']]+=item['length_ms']
    return {**board,'population':len(clips),'by_locale':dict(languages),'duration_ms':dict(durations)}


def intake(conn, body):
    board, clips=snapshot(conn,body['board'])
    role=ident(body['role'])
    if role not in board['roles']:
        raise ValueError('unknown field role')
    locale=body.get('locale')
    cap=int_value(body.get('limit',50),1,2000)
    after=ident(body['after']) if body.get('after') else ''
    candidates=[row for key,row in clips.items() if key>after and (locale is None or row['locale']==locale)]
    return {'board':board['board'],'role':role,'dictionary':board['dictionary'],'jobs':candidates[:cap],
            'next':candidates[cap-1]['clip'] if len(candidates)>cap else None}


def delta(conn, body):
    a, left=snapshot(conn,body['old'])
    b,right=snapshot(conn,body['new'])
    touched=[]
    for key in sorted(left.keys()&right.keys()):
        if left[key]!=right[key]:
            touched.append({'clip':key,'old':left[key],'new':right[key]})
    return {'from':a['seal'],'to':b['seal'],'removed':sorted(left.keys()-right.keys()),'added':sorted(right.keys()-left.keys()),'changed':touched}


def lookup(conn,name,clip):
    board=load(conn,ident(name))
    row=conn.execute('SELECT locator,length_ms,locale FROM clips WHERE board=? AND clip=?',(name,ident(clip))).fetchone()
    if row is None:
        raise KeyError('clip outside frozen roster')
    return board,{'clip':clip,'locator':row[0],'length_ms':row[1],'locale':row[2]}


def inventory(conn,body):
    dictionary=ident(body['dictionary'])
    meta(conn,dictionary)
    items=conn.execute('''SELECT b.board,count(c.clip),coalesce(sum(c.length_ms),0) FROM boards b LEFT JOIN clips c USING(board)
                           WHERE b.dictionary=? GROUP BY b.board ORDER BY b.board''',(dictionary,))
    return {'dictionary':dictionary,'boards':[{'board':board,'clips':count,'length_ms':runtime} for board,count,runtime in items]}


def repeated_audio(conn,body):
    board,clips=snapshot(conn,body['board'])
    locations={}
    for clip,row in clips.items():
        locations.setdefault(row['locator'],[]).append(clip)
    dup=[{'locator':name,'clips':ids} for name,ids in sorted(locations.items()) if len(ids)>1]
    return {'board':board['board'],'locators':len(locations),'reused':dup}


def sample_window(conn,body):
    board,clips=snapshot(conn,body['board'])
    low=int_value(body.get('minimum_ms',1),1,3_600_000)
    high=int_value(body.get('maximum_ms',3_600_000),low,3_600_000)
    locale=body.get('locale')
    accepted=[]
    total=0
    for row in clips.values():
        if low<=row['length_ms']<=high and (locale is None or locale==row['locale']):
            accepted.append(row['clip'])
            total+=row['length_ms']
    return {'board':board['board'],'population':len(clips),'matched':accepted,'duration_ms':total}


def head(conn,name):
    return load(conn,ident(name))


def local_summary(conn,body):
    board=head(conn,body['board'])
    locale=ident(body['locale'])
    row=conn.execute('''SELECT count(*),coalesce(sum(length_ms),0),min(length_ms),max(length_ms) FROM clips
                         WHERE board=? AND locale=?''',(board['board'],locale)).fetchone()
    return {'board':board['board'],'locale':locale,'population':row[0],'duration_ms':row[1],
            'shortest_ms':row[2],'longest_ms':row[3]}
