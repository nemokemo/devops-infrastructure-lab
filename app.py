import json, os, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
lock = threading.Lock()
counts = {}
def query(sql, params=(), fetch=False):
    import psycopg
    with psycopg.connect(os.environ['DATABASE_URL'], connect_timeout=2) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            if fetch: return cur.fetchall()
def ready():
    query('SELECT 1', fetch=True)
class Handler(BaseHTTPRequestHandler):
    def respond(self, status, value, mime='application/json'):
        body = json.dumps(value, ensure_ascii=False).encode() if mime == 'application/json' else value.encode()
        if self.path != '/metrics':
            with lock:
                key=(self.path if self.path in ('/health','/ready','/events') else '/other', status)
                counts[key]=counts.get(key,0)+1
        self.send_response(status); self.send_header('Content-Type',mime); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path=='/health': return self.respond(200, {'status':'ok'})
        if self.path=='/metrics':
            with lock:
                body='# HELP lab_http_requests_total HTTP responses by path and status.\n# TYPE lab_http_requests_total counter\n' + ''.join('lab_http_requests_total{path="%s",status="%s"} %d\n' % (p,s,n) for (p,s),n in sorted(counts.items()))
            return self.respond(200,body,'text/plain; version=0.0.4; charset=utf-8')
        if self.path not in ('/ready','/events'): return self.respond(404,{'error':'not found'})
        try:
            if self.path=='/ready': ready(); return self.respond(200,{'status':'ready'})
            rows=query('SELECT id, name FROM events ORDER BY id DESC LIMIT 50',fetch=True)
            return self.respond(200,[{'id':i,'name':n} for i,n in rows])
        except Exception as exc:
            self.log_error('database unavailable: %s',type(exc).__name__); return self.respond(503,{'error':'database unavailable'})
    def do_POST(self):
        if self.path!='/events': return self.respond(404,{'error':'not found'})
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=4096: raise ValueError()
            name=json.loads(self.rfile.read(size))['name']
            if not isinstance(name,str) or not name.strip() or len(name)>100: raise ValueError()
        except (ValueError,TypeError,KeyError,UnicodeDecodeError): return self.respond(400,{'error':'name: 1–100 characters required'})
        try:
            query('INSERT INTO events(name) VALUES(%s)',(name.strip(),)); return self.respond(201,{'status':'created'})
        except Exception as exc:
            self.log_error('database unavailable: %s',type(exc).__name__); return self.respond(503,{'error':'database unavailable'})
if __name__=='__main__': ThreadingHTTPServer(('0.0.0.0',8000),Handler).serve_forever()
