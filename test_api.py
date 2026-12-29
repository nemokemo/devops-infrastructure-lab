import json, threading, unittest, urllib.request, urllib.error
from unittest.mock import patch
from http.server import ThreadingHTTPServer
import app
class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.url='http://127.0.0.1:'+str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls): cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def request(self,path,payload=None):
        request=urllib.request.Request(self.url+path,data=None if payload is None else json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
        try: r=urllib.request.urlopen(request,timeout=3)
        except urllib.error.HTTPError as e: r=e
        with r: return r.status,r.read().decode()
    def test_health(self): self.assertEqual(self.request('/health')[0],200)
    def test_ready(self):
        with patch('app.ready'): self.assertEqual(self.request('/ready')[0],200)
    def test_database_down(self):
        with patch('app.ready',side_effect=RuntimeError()): self.assertEqual(self.request('/ready')[0],503)
    def test_create(self):
        with patch('app.query') as q:
            self.assertEqual(self.request('/events',{'name':'hello'})[0],201);q.assert_called_once_with('INSERT INTO events(name) VALUES(%s)',('hello',))
    def test_invalid(self): self.assertEqual(self.request('/events',{'name':''})[0],400)
    def test_list(self):
        with patch('app.query',return_value=[(1,'hello')]): self.assertEqual(json.loads(self.request('/events')[1]),[{'id':1,'name':'hello'}])
    def test_missing(self): self.assertEqual(self.request('/missing')[0],404)
    def test_metrics(self):
        self.request('/health');self.assertIn('lab_http_requests_total{path="/health",status="200"}',self.request('/metrics')[1])
if __name__=='__main__': unittest.main()
