import json
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

from .review import COMMANDS,execute,open_review


def run_request(database,method,path,data=None):
    if method=='GET':
        if path=='/routes':
            return 200,{'commands':{group:sorted(actions) for group,actions in COMMANDS.items()}}
        if path=='/healthz':
            with open_review(database) as conn:
                conn.execute('SELECT count(*) FROM dictionaries').fetchone()
            return 200,{'ready':True}
    if method=='POST':
        parts=path.strip('/').split('/')
        if len(parts)==3 and parts[0]=='review' and parts[2] in COMMANDS.get(parts[1],{}):
            with open_review(database) as conn:
                return 200,execute(conn,parts[1],parts[2],data)
    return 404,{'error':'unknown review route'}


def serve(file,host,port):
    class Handler(BaseHTTPRequestHandler):
        def answer(self,status,body):
            wire=json.dumps(body,ensure_ascii=False).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Length',str(len(wire)))
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.end_headers()
            self.wfile.write(wire)

        def do_GET(self):
            self.answer(*run_request(file,'GET',self.path))

        def do_POST(self):
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=8*1024*1024:
                    raise ValueError('invalid body size')
                response=run_request(file,'POST',self.path,json.loads(self.rfile.read(size)))
            except (TypeError,ValueError,KeyError) as problem:
                response=400,{'error':str(problem)}
            self.answer(*response)

    with ThreadingHTTPServer((host,port),Handler) as server:
        server.serve_forever()
