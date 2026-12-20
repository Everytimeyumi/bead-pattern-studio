"""Single-owner Studio gateway. All project/API routes require a signed-in session."""
import hashlib,hmac,os,secrets,threading,time
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer
from urllib.parse import parse_qs
import server

PASSWORD=os.environ.get('BEAD_ACCESS_PASSWORD','')
SIGNING_KEY=secrets.token_bytes(32)
LOGIN=b'''<!doctype html><meta charset="utf-8"><title>Bead Studio</title><h2>\xe6\x8b\xbc\xe8\xb1\x86\xe5\xb7\xa5\xe4\xbd\x9c\xe5\x8f\xb0</h2><p>Enter your workspace password.</p><form method="post" action="login"><input type="password" name="password" autocomplete="current-password" required><button>Sign in</button></form>'''
ATTEMPTS=[]
AUTH_LOCK=threading.Lock()

def issue_cookie():
 payload=str(int(time.time())+43200)
 return payload+'.'+hmac.new(SIGNING_KEY,payload.encode(),hashlib.sha256).hexdigest()

def valid_cookie(value):
 try:
  expiry,signature=value.split('.',1)
  expected=hmac.new(SIGNING_KEY,expiry.encode(),hashlib.sha256).hexdigest()
  return int(expiry)>time.time() and hmac.compare_digest(signature,expected)
 except (ValueError,TypeError):return False

class StudioHandler(server.Handler):
 def host_ok(self):return True # Gateway is public; authentication precedes every application route.
 def signed_in(self):
  c=SimpleCookie()
  try:c.load(self.headers.get('Cookie',''))
  except Exception:return False
  return 'bead_session' in c and valid_cookie(c['bead_session'].value)
 def gate(self):
  if len(PASSWORD)<16:
   self.send(503,{'error':'请在创空间秘密变量中设置 BEAD_ACCESS_PASSWORD（至少 16 个字符），然后重启。'});return False
  if self.signed_in():return True
  if self.path=='/':self.send(200,LOGIN,'text/html; charset=utf-8')
  else:self.send(401,{'error':'请先在工作台首页登录。'})
  return False
 def do_GET(self):
  if self.path=='/healthz':return self.send(200,{'status':'ok'})
  if self.gate():super().do_GET()
 def do_POST(self):
  if self.path=='/login':
   if len(PASSWORD)<16:return self.send(503,{'error':'访问密码尚未配置。'})
   try:
    length=int(self.headers.get('Content-Length','0'))
    if not 0<length<=4096:raise ValueError()
    supplied=parse_qs(self.rfile.read(length).decode()).get('password',[''])[0]
   except (ValueError,UnicodeError):return self.send(400,{'error':'无效请求'})
   with AUTH_LOCK:
    ATTEMPTS[:]=[t for t in ATTEMPTS if t>time.time()-300]
    if len(ATTEMPTS)>=10:return self.send(429,{'error':'尝试过多，请 5 分钟后重试。'})
    if not hmac.compare_digest(supplied.encode(),PASSWORD.encode()):
     ATTEMPTS.append(time.time());return self.send(401,{'error':'密码不正确，请返回重试。'})
   self.send_response(303);self.send_header('Location','./')
   self.send_header('Set-Cookie','bead_session='+issue_cookie()+'; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=43200')
   self.send_header('Cache-Control','no-store');self.send_header('Content-Length','0');self.end_headers();return
  if not self.gate():return
  # Browser token is secret to the authenticated session. Avoid platform-reserved X-Studio-* headers.
  if self.headers.get('X-Bead-Token')!=server.TOKEN:return self.send(403,{'error':'请求校验失败，请刷新页面。'})
  # The existing backend additionally checks its local-origin constraint; the authenticated gateway
  # accepts the externally proxied origin only after verifying its unguessable CSRF token.
  if 'Origin' in self.headers:del self.headers['Origin']
  self.headers['X-Studio-Token']=server.TOKEN
  super().do_POST()
 def send(self,status,body,kind='application/json; charset=utf-8'):
  if kind=='text/javascript' or kind in ('application/javascript','text/javascript; charset=utf-8'):
   if isinstance(body,bytes):body=body.replace(b'X-Studio-Token',b'X-Bead-Token')
  super().send(status,body,kind)

if __name__=='__main__':
 server.cloud.recover_interrupted()
 ThreadingHTTPServer(('0.0.0.0',7860),StudioHandler).serve_forever()
