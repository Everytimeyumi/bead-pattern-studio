"""Loopback-only local studio. Optional cloud image preprocessing; no telemetry."""
import argparse,json,mimetypes,os,re,secrets,threading,traceback,uuid,webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from core import ROOT,palette,validate_palette,generate,validate_project,statistics,now,analyze
from exporter import export_bundle
from portrait import capability
import cloud

# Enable only behind an authenticated private Notebook proxy; never bind publicly.
NOTEBOOK_ORIGIN=os.environ.get('BEAD_NOTEBOOK_ORIGIN','').rstrip('/')
if NOTEBOOK_ORIGIN:
 _origin=urlparse(NOTEBOOK_ORIGIN)
 if _origin.scheme!='https' or not _origin.netloc or _origin.username or _origin.password or _origin.path or _origin.query or _origin.fragment:
  raise ValueError('BEAD_NOTEBOOK_ORIGIN 必须为 Notebook 的 HTTPS 来源，不含路径。')
LOCK=threading.RLock();TOKEN=secrets.token_urlsafe(24)
DATA=Path(os.environ.get('BEAD_DATA_ROOT',str(ROOT))).resolve()
PROJECTS=DATA/'projects';EXPORTS=DATA/'exports'
PROJECTS.mkdir(parents=True,exist_ok=True);EXPORTS.mkdir(parents=True,exist_ok=True)
def safe_id(value):
 try:return str(uuid.UUID(value))
 except (ValueError,TypeError,AttributeError):raise ValueError('项目编号无效。')
def save(p):
 validate_project(p);p['updated']=now();pid=safe_id(p['id']);folder=PROJECTS/pid;folder.mkdir(parents=True,exist_ok=True)
 with LOCK:
  stamp=p['updated'].replace(':','-');raw=json.dumps(p,ensure_ascii=False)
  (folder/(stamp+'.json')).write_text(raw,encoding='utf-8')
  tmp=folder/'latest.tmp';tmp.write_text(raw,encoding='utf-8');tmp.replace(folder/'latest.json')
 return p

def load(pid):return json.loads((PROJECTS/safe_id(pid)/'latest.json').read_text())

class Handler(BaseHTTPRequestHandler):
 server_version='BeadStudio/1'
 def send(self,status,body,kind='application/json; charset=utf-8'):
  if not isinstance(body,bytes):body=json.dumps(body,ensure_ascii=False).encode()
  self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)));self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','no-store');self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'");self.end_headers();self.wfile.write(body)
 def host_ok(self):
  return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}',urlparse(NOTEBOOK_ORIGIN).netloc if NOTEBOOK_ORIGIN else '')
 def do_GET(self):
  if not self.host_ok():return self.send(403,{'error':'仅支持本机访问'})
  path=urlparse(self.path).path
  try:
   if path=='/api/cloud/config':return self.send(200,cloud.public_config())
   if path.startswith('/api/cloud/jobs/'):return self.send(200,cloud.job_public(cloud.load_job(path.rsplit('/',1)[1])))
   if path=='/api/bootstrap':return self.send(200,{'token':TOKEN,'palette':palette(),'portrait':capability(),'app_version':3})
   if path=='/api/projects':
    rows=[]
    for f in PROJECTS.glob('*/latest.json'):
     try:
      p=json.loads(f.read_text());rows.append({k:p[k] for k in ('id','title','updated')})
     except (ValueError,KeyError):continue
    return self.send(200,sorted(rows,key=lambda x:x['updated'],reverse=True))
   if path.startswith('/api/project/'):
    parts=path.split('/');pid=safe_id(parts[3])
    if len(parts)==5 and parts[4]=='versions':return self.send(200,[f.stem for f in sorted((PROJECTS/pid).glob('*.json'),reverse=True) if f.name!='latest.json'])
    if len(parts)==6 and parts[4]=='version':
     name=parts[5]
     if not re.fullmatch(r'[0-9T.\-+]+',name):raise ValueError('版本编号无效。')
     return self.send(200,json.loads((PROJECTS/pid/(name+'.json')).read_text()))
    return self.send(200,load(pid))
   if path.startswith('/download/'):
    parts=path.split('/');pid=safe_id(parts[2]);eid=safe_id(parts[3]);f=EXPORTS/pid/eid/'图纸交付包.zip'
    return self.send(200,f.read_bytes(),'application/zip')
   files={'/':ROOT/'web/index.html','/geometry.js':ROOT/'web/geometry.js','/cloud.js':ROOT/'web/cloud.js','/app.js':ROOT/'web/app.js','/style.css':ROOT/'web/style.css'}
   f=files.get(path)
   if f is None:return self.send(404,{'error':'找不到页面。'})
   return self.send(200,f.read_bytes(),mimetypes.guess_type(str(f))[0] or 'application/octet-stream')
  except (ValueError,IndexError) as e:self.send(400,{'error':str(e)})
  except FileNotFoundError:self.send(404,{'error':'项目或文件不存在。'})
 def do_POST(self):
  if not self.host_ok() or self.headers.get('X-Studio-Token')!=TOKEN:return self.send(403,{'error':'请从本机工作台发起操作。'})
  origin=self.headers.get('Origin')
  if origin and origin not in (f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}',NOTEBOOK_ORIGIN):return self.send(403,{'error':'来源无效。'})
  try:
   length=int(self.headers.get('Content-Length','0'))
   if not 0<length<=55_000_000:raise ValueError('请求体积过大或为空。')
   body=json.loads(self.rfile.read(length));path=urlparse(self.path).path
   if path=='/api/cloud/image-info':return self.send(200,cloud.image_info(body['source']))
   if path=='/api/cloud/config':return self.send(200,cloud.save_config(body))
   if path=='/api/cloud/prompt':return self.send(200,{'prompt':cloud.prompt(body)})
   if path=='/api/cloud/jobs':return self.send(200,cloud.start(body))
   if path=='/api/cloud/test':return self.send(200,cloud.start(body,test=True))
   if path=='/api/cloud/control':return self.send(200,cloud.control(body['id'],body['operation']))
   if path=='/api/cloud/adopt':return self.send(200,cloud.adopt_job(body['id']))
   if path=='/api/analyze':
    with LOCK:result=analyze(body)
    return self.send(200,result)
   if path=='/api/generate':
    # Preserve the edited predecessor before generating an independent successor.
    if body.get('previous'):save(body['previous'])
    with LOCK:p=generate(body)
    save(p);return self.send(200,p)
   if path in ('/api/save','/api/import'):
    p=validate_project(body)
    if path=='/api/import':p['id']=str(uuid.uuid4())
    return self.send(200,save(p))
   if path=='/api/palette':return self.send(200,validate_palette(body))
   if path=='/api/export':
    p=save(validate_project(body));eid=str(uuid.uuid4())
    with LOCK:m=export_bundle(p,EXPORTS/p['id']/eid)
    return self.send(200,{'url':f"/download/{p['id']}/{eid}",'manifest':m})
   self.send(404,{'error':'未知操作。'})
  except (ValueError,KeyError,TypeError) as e:self.send(400,{'error':str(e)})
  except Exception:
   traceback.print_exc();self.send(500,{'error':'处理失败，原项目保留。请查看启动终端中的错误信息。'})

def main():
 cloud.recover_interrupted()
 ap=argparse.ArgumentParser();ap.add_argument('--port',type=int,default=8781);ap.add_argument('--open',action='store_true');args=ap.parse_args()
 server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
 print(f'拼豆工作台 http://127.0.0.1:{args.port}',flush=True)
 if args.open:threading.Timer(.5,lambda:webbrowser.open(f'http://127.0.0.1:{args.port}')).start()
 server.serve_forever()
if __name__=='__main__':main()
