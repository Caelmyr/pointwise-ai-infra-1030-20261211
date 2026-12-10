from ..roster.contracts import int_value
from ..roster.service import head
from ..taxonomy.contracts import ident
from ..taxonomy.service import meta
from .contracts import Profile
from .store import DDL, history, put, read


def attach(conn,body):
    profile=Profile.read(body)
    if profile.mode=='leaf':
        meta(conn,profile.dictionary)
    else:
        exists=conn.execute('SELECT 1 FROM dictionaries WHERE bridge=? LIMIT 1',(profile.dictionary,)).fetchone()
        if exists is None:
            raise KeyError('unknown bridge')
    for board in profile.boards:
        head(conn,board)
    previous=read(conn,profile.client)
    current=previous['version'] if previous else 0
    stored=read(conn,profile.client,profile.version)
    if stored is not None:
        if stored!=profile.as_dict():
            raise ValueError('profile version already sealed')
        return {'status':'existing','active_version':current,**stored}
    expected=int_value(body.get('expected',0),0,2**31-1)
    if expected!=current or profile.version<=current:
        raise ValueError('stale expected profile')
    put(conn,profile)
    return {'status':'updated','active_version':profile.version,**profile.as_dict()}


def active(conn,client):
    result=read(conn,ident(client))
    if not result:
        raise KeyError('unknown reader profile')
    return result


def describe(conn,body):
    current=active(conn,body['client'])
    return {'current':current,'previous':history(conn,current['client'])[1:]}


def impact(conn,body):
    a,b=[read(conn,ident(body['client']),int_value(body[item],1,2**31-1)) for item in ('left','right')]
    if a is None or b is None:
        raise KeyError('profile version unavailable')
    old,new=set(a['boards']),set(b['boards'])
    return {'client':body['client'],'left':a['version'],'right':b['version'],'lost':sorted(old-new),'gained':sorted(new-old),
            'dictionary_changed':a['dictionary']!=b['dictionary'],'schema_changed':a['schema']!=b['schema']}


def audience(conn,body):
    board=ident(body['board'])
    all_ids=conn.execute('SELECT client FROM clients ORDER BY client')
    result=[]
    for name, in all_ids:
        profile=read(conn,name)
        if board in profile['boards']:
            result.append(profile)
    return {'board':board,'subscribers':result}


def versions_for_board(conn,body):
    target=ident(body['board'])
    current=active(conn,body['client'])
    compatible=[entry['version'] for entry in history(conn,current['client']) if target in entry['boards']]
    return {'client':current['client'],'board':target,'active':current['version'],
            'subscribed_now':target in current['boards'],'versions':compatible}


def peers(conn,body):
    current=active(conn,body['client'])
    where=conn.execute('''SELECT name.client FROM clients name JOIN client_versions cv USING(client,version)
                          WHERE cv.schema_mode=? AND cv.dictionary=? ORDER BY name.client''',
                       (current['schema'],current['dictionary']))
    group=[]
    owned=set(current['boards'])
    for name, in where:
        if name==current['client']:
            continue
        other=read(conn,name)
        common=sorted(owned.intersection(other['boards']))
        if common:
            group.append({'client':name,'overlap':common,'version':other['version']})
    return {'client':current['client'],'dictionary':current['dictionary'],'schema':current['schema'],'peers':group}


def edition_support(conn,body):
    current=active(conn,body['client'])
    names=[]
    for item in current['boards']:
        header=head(conn,item)
        if current['schema']=='leaf':
            eligible=header['dictionary']==current['dictionary']
        else:
            eligible=meta(conn,header['dictionary'])['bridge']==current['dictionary']
        names.append({'board':item,'declared_dictionary':header['dictionary'],'supports_default':eligible})
    return {'client':current['client'],'profile_version':current['version'],'boards':names}


def configured_schema(conn,body):
    profile=active(conn,body['client'])
    if profile['schema']=='leaf':
        known=meta(conn,profile['dictionary'])
        return {'profile':profile,'document_digest':known['digest'],'bridge':known['bridge']}
    return {'profile':profile,'bridge':profile['dictionary'],'document_digest':None}
