from random import Random
from statistics import quantiles
from time import perf_counter
from tracemalloc import get_traced_memory, start, stop

from .review import execute,open_review


def inputs(size):
    taxonomy={'dictionary':'v2','bridge':'study','language':'multi','labels':[
        {'code':'truck','family':'road','meaning':'cargo truck'},
        {'code':'train','family':'rail','meaning':'urban train'},
    ]}
    roster={'board':'tape','roles':['east','west'],'dictionary':'v2','clips':[
        {'clip':f'c{i:06d}','locator':f'audio-{i}','length_ms':150+i%100,'locale':'zh' if i%2 else 'en'} for i in range(size)
    ]}
    forms=[{'clip':row['clip'],'dictionary':'v2','label':'train' if i%2 else 'truck','role':role,'revision':1,'by':who}
           for i,row in enumerate(roster['clips']) for role,who in [('east','vivi'),('west','ben')]]
    return taxonomy,roster,forms


def setup(conn,size):
    dictionary,board,forms=inputs(size)
    execute(conn,'dictionary','register',dictionary)
    execute(conn,'board','freeze',board)
    return forms


def demo(conn):
    forms=setup(conn,5)
    execute(conn,'forms','submit',{'board':'tape','judgments':forms})
    report=execute(conn,'report','summary',{'board':'tape'})
    export=execute(conn,'export','create',{'board':'tape','export':'round-1'})
    profile={'client':'trainer','boards':['tape'],'version':1,'schema':'leaf','dictionary':'v2'}
    execute(conn,'client','update',profile)
    pickup=execute(conn,'pickup','collect',{'client':'trainer','export':'round-1','request':'start'})
    downloaded=execute(conn,'pickup','download',pickup)
    return {'report':report,'export':export,'pickup':pickup,'download':downloaded}


def benchmark(size,rounds):
    with open_review(':memory:') as conn:
        forms=setup(conn,size)
        execute(conn,'forms','submit',{'board':'tape','judgments':forms})
        timings=[]
        start()
        try:
            for _ in range(rounds):
                moment=perf_counter()
                execute(conn,'report','summary',{'board':'tape'})
                timings.append(perf_counter()-moment)
            peak=get_traced_memory()[1]
        finally:
            stop()
    p95=quantiles(timings,n=20,method='inclusive')[-1] if rounds>1 else timings[0]
    return {'rows':size,'rows_per_second':size*rounds/sum(timings),'rounds':rounds,'p95_ms':p95*1000,'peak_bytes':peak}


def fuzz(seed,cycles):
    random=Random(seed)
    for _ in range(cycles):
        with open_review(':memory:') as conn:
            forms=setup(conn,6)
            forms.append(forms[0] | {'revision':2})
            forms.append(forms[-1].copy())
            random.shuffle(forms)
            offset=0
            while offset<len(forms):
                last=offset+random.randint(1,5)
                execute(conn,'forms','submit',{'board':'tape','judgments':forms[offset:last]})
                offset=last
            total=execute(conn,'report','summary',{'board':'tape'})
            leaf=total['layers']['leaf']
            if (leaf['comparable'],leaf['same'],leaf['kappa'])!=(6,6,'1'):
                raise AssertionError('split or revision order affected report')
    return {'seed':seed,'rounds':cycles,'invariant':'pair count and agreement preserved'}
