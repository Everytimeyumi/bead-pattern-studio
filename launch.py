import json,urllib.request,webbrowser,subprocess,sys
from pathlib import Path
from portrait import capability
url='http://127.0.0.1:8781'
try:
 d=json.load(urllib.request.urlopen(url+'/api/bootstrap',timeout=2))
 if 'palette' in d and 'token' in d:
  webbrowser.open(url);sys.exit(0)
except Exception:pass
print(capability()['message'],flush=True)
result=subprocess.call([sys.executable,str(Path(__file__).with_name('server.py')),'--open'])
if result: input('启动失败，请查看上方错误；按回车关闭。')
