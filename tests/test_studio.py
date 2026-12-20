import importlib,json,os,sys,tempfile,threading,unittest,urllib.request,urllib.error
from http.server import ThreadingHTTPServer
from unittest.mock import patch

class StudioGatewayTests(unittest.TestCase):
 def test_gateway(self):
  import studio_app as app
  class NoRedirect(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,*a,**kw):return None
  with patch.object(app,'PASSWORD','a-test-password-long-enough'):
   http=ThreadingHTTPServer(('127.0.0.1',0),app.StudioHandler)
   thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
   base='http://127.0.0.1:'+str(http.server_port)
   def request(path,data=None,headers=None):
    req=urllib.request.Request(base+path,data=data,headers=headers or {})
    try:return urllib.request.build_opener(NoRedirect()).open(req)
    except urllib.error.HTTPError as e:return e
   try:
    with request('/api/bootstrap') as r:self.assertEqual(r.status,401)
    with request('/login',b'password=wrong') as r:self.assertEqual(r.status,401)
    with request('/login',b'password=a-test-password-long-enough') as r:
     self.assertEqual(r.status,303);cookie=r.headers['Set-Cookie'].split(';')[0]
     self.assertIn('Secure',r.headers['Set-Cookie']);self.assertIn('HttpOnly',r.headers['Set-Cookie'])
    h={'Cookie':cookie}
    with request('/api/bootstrap',headers=h) as r:
     self.assertEqual(r.status,200);token=json.load(r)['token']
    with request('/app.js',headers=h) as r:
     script=r.read();self.assertIn(b'X-Bead-Token',script);self.assertNotIn(b'X-Studio-Token',script)
    with request('/api/cloud/prompt',b'{}',h) as r:self.assertEqual(r.status,403)
    with request('/api/cloud/prompt',b'{}',dict(h,**{'X-Bead-Token':token,'Origin':'https://studio.example','Content-Type':'application/json'})) as r:self.assertEqual(r.status,200)
    self.assertFalse(app.valid_cookie('9999999999.invalid'))
    with patch.object(app,'PASSWORD',''):
     with request('/',headers=h) as r:self.assertEqual(r.status,503)
   finally:http.shutdown();http.server_close();thread.join()
if __name__=='__main__':unittest.main()
