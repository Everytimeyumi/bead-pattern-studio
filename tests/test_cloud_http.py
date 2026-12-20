import unittest,tempfile,threading,json,urllib.request,urllib.error,copy
from pathlib import Path
from http.server import ThreadingHTTPServer
from unittest.mock import patch
import server,cloud,core
from PIL import Image
class HTTPTests(unittest.TestCase):
 def test_routes_and_no_secret_disclosure(self):
  with tempfile.TemporaryDirectory() as d,patch.object(cloud,'HOME',Path(d)):
   http=ThreadingHTTPServer(('127.0.0.1',0),server.Handler);threading.Thread(target=http.serve_forever,daemon=True).start()
   base='http://127.0.0.1:'+str(http.server_port)
   def req(path,data=None,token=server.TOKEN):
    r=urllib.request.Request(base+'/api/'+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json','X-Studio-Token':token})
    with urllib.request.urlopen(r) as f:return json.load(f)
   try:
    self.assertEqual(req('bootstrap')['app_version'],3)
    c=req('cloud/config');self.assertNotIn('api_key',json.dumps(c));c['vision']['model']='configured-model'
    self.assertEqual(req('cloud/config',c)['vision']['model'],'configured-model')
    with self.assertRaises(urllib.error.HTTPError) as e:req('cloud/config',c,token='bad')
    self.assertEqual(e.exception.code,403);e.exception.close()
    for kind in ['person','animal','landscape','object','illustration']:
     text=req('cloud/prompt',{'subject':kind,'style':'水彩','background':'transparent'})['prompt']
     self.assertIn('水彩',text);self.assertIn('RGBA',text)
    with patch('cloud.worker'):
     j=req('cloud/jobs',{'role':'image','source':core.image_url(Image.new('RGB',(16,16),'red'))})
    self.assertEqual(req('cloud/jobs/'+j['id'])['status'],'queued')
    self.assertEqual(req('cloud/control',{'id':j['id'],'operation':'stop'})['status'],'stopped')
    with self.assertRaises(urllib.error.HTTPError) as error:req('cloud/adopt',{'id':j['id']})
    error.exception.close()
   finally:http.shutdown();http.server_close()
