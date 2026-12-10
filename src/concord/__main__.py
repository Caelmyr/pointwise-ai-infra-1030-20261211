import argparse
import json
import os
import sys
from pathlib import Path

from .review import COMMANDS,execute,open_review
from .transport import serve
from .workload import benchmark,demo,fuzz


def main(argv=None):
    parser=argparse.ArgumentParser(prog='concord')
    parser.add_argument('--db',default=os.environ.get('CONCORD_DB','labels.sqlite'))
    commands=parser.add_subparsers(dest='area',required=True)
    for area,verbs in COMMANDS.items():
        command=commands.add_parser(area)
        command.add_argument('verb',choices=sorted(verbs))
        command.add_argument('document',default='-',nargs='?')
    commands.add_parser('demo')
    timing=commands.add_parser('bench')
    timing.add_argument('--rows',type=int,default=1400)
    timing.add_argument('--rounds',type=int,default=6)
    replay=commands.add_parser('fuzz')
    replay.add_argument('--seed',type=int,default=61)
    replay.add_argument('--rounds',type=int,default=40)
    server=commands.add_parser('serve')
    server.add_argument('--port',type=int,default=8080)
    server.add_argument('--host',default='127.0.0.1')
    args=parser.parse_args(argv)
    try:
        if args.area=='serve':
            serve(args.db,args.host,args.port)
            return 0
        if args.area=='bench':
            if not 1<=args.rows<=20000 or not 1<=args.rounds<=100:
                parser.error('benchmark exceeds available size')
            response=benchmark(args.rows,args.rounds)
        elif args.area=='fuzz':
            if not 1<=args.rounds<=1000:
                parser.error('rounds outside supported range')
            response=fuzz(args.seed,args.rounds)
        elif args.area=='demo':
            with open_review(':memory:') as conn:
                response=demo(conn)
        else:
            source=sys.stdin.read() if args.document=='-' else Path(args.document).read_text(encoding='utf-8')
            with open_review(args.db) as conn:
                response=execute(conn,args.area,args.verb,json.loads(source))
    except (OSError,TypeError,KeyError,ValueError) as problem:
        print(json.dumps({'error':str(problem)},ensure_ascii=False),file=sys.stderr)
        return 2
    print(json.dumps(response,sort_keys=True,ensure_ascii=False))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
