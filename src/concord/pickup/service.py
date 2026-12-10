from hashlib import sha256
from ..exports.service import fetch
from ..roster.contracts import int_value
from ..subscriptions.service import active
from ..taxonomy.contracts import ident
from .contracts import Collection,ticket_id
from .ledger import DDL,find,get,grant,history


def collect(conn,body):
    action=Collection.read(body)
    previous=find(conn,action.client,action.request)
    if previous:
        if previous['export']!=action.export:
            raise ValueError('pickup request used for another export')
        if previous['revoked']:
            raise KeyError('pickup ticket revoked')
        return {'status':'existing',**previous}
    profile=active(conn,action.client)
    item=fetch(conn,action.export)
    if item['board'] not in profile['boards']:
        raise ValueError('client is outside the board')
    if item['schema']!=profile['schema'] or item['dictionary']!=profile['dictionary']:
        raise ValueError('export does not match the client configuration')
    return {'status':'collected',**grant(conn,action,profile['version'],item['sha256'])}


def lookup(conn,body):
    ticket=get(conn,ticket_id(body['ticket']))
    if ticket is None or ticket['client']!=ident(body['client']):
        raise KeyError('no pickup ticket for client')
    return ticket


def download(conn,body):
    receipt=lookup(conn,body)
    if receipt['revoked']:
        raise KeyError('pickup ticket revoked')
    dataset=fetch(conn,receipt['export'])
    measured=sha256(dataset['csv'].encode()).hexdigest()
    if receipt['sha256']!=measured:
        raise ValueError('published content no longer matches receipt')
    return {'receipt':receipt,'csv':dataset['csv'],'schema':dataset['schema'],'dictionary':dataset['dictionary'],'rows':dataset['included']}


def revoke(conn,body):
    receipt=lookup(conn,body)
    if not receipt['revoked']:
        conn.execute('UPDATE pickup_tickets SET revoked=1 WHERE ticket=?',(receipt['ticket'],))
    return {'changed':not receipt['revoked'],'ticket':receipt['ticket'],'revoked':True}


def trail(conn,body):
    client=ident(body['client'])
    profile=active(conn,client)
    count=int_value(body.get('limit',100),1,1000)
    return {'client':client,'live_version':profile['version'],'tickets':history(conn,client,count)}


def check(conn,body):
    receipt=lookup(conn,body)
    current=active(conn,receipt['client'])
    return {**receipt,'active_profile':current['version'],'same_profile':current['version']==receipt['profile_version']}


def by_request(conn,body):
    client=ident(body['client'])
    action=ident(body['request'])
    receipt=find(conn,client,action)
    if receipt is None:
        raise KeyError('request has never collected an export')
    return receipt


def audit_export(conn,body):
    export=fetch(conn,body['export'])
    rows=conn.execute('''SELECT client,profile_version,revoked,digest FROM pickup_tickets
                          WHERE export=? ORDER BY client,profile_version,rowid''',(export['export'],))
    total=0
    accounts={}
    mismatched=[]
    for client,version,expired,digest in rows:
        entry=accounts.setdefault(client,{'active':0,'revoked':0,'versions':set()})
        entry['revoked' if expired else 'active']+=1
        entry['versions'].add(version)
        if digest!=export['sha256']:
            mismatched.append({'client':client,'profile_version':version})
        total+=1
    for entry in accounts.values():
        entry['versions']=sorted(entry['versions'])
    return {'export':export['export'],'accounts':accounts,'issued':total,'digest_conflicts':mismatched}


def board_history(conn,body):
    client=ident(body['client'])
    board=ident(body['board'])
    live=active(conn,client)
    records=conn.execute('''SELECT p.request,p.ticket,p.export,p.revoked,p.profile_version,e.schema_mode
                             FROM pickup_tickets p JOIN exports e USING(export) WHERE e.board=? AND p.client=?
                             ORDER BY p.rowid''',(board,client))
    return {'client':client,'board':board,'active_profile':live['version'],'receipts':[
        {'request':name,'ticket':key,'export':export,'revoked':bool(revoked),'profile_version':version,'schema':mode}
        for name,key,export,revoked,version,mode in records]}


def verified_receipt(conn,body):
    receipt=lookup(conn,body)
    current=fetch(conn,receipt['export'])
    return {'receipt':receipt,'integrity':receipt['sha256']==current['sha256'],'currently_downloadable':not receipt['revoked'],
            'artifact_dictionary':current['dictionary'],'artifact_schema':current['schema']}


def active_exports(conn,body):
    client=ident(body['client'])
    active(conn,client)
    rows=conn.execute('''SELECT export,count(*) FROM pickup_tickets WHERE client=? AND revoked=0
                         GROUP BY export ORDER BY export''',(client,))
    return {'client':client,'downloads':[{'export':key,'valid_tickets':count} for key,count in rows]}
