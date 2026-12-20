"""One-time, pinned asset acquisition. Never needed at runtime."""
import urllib.request,json,base64,csv,io,re,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def api(url): return json.load(urllib.request.urlopen(url,timeout=60))
def file(repo,path,ref):
 d=api(f'https://api.github.com/repos/{repo}/contents/{path}?ref={ref}')
 if d.get('content'): return base64.b64decode(d['content'])
 return urllib.request.urlopen(d['download_url'],timeout=120).read()
sha='29229889daab404fb30531d4bb785fd73f7f58e3'
raw=file('maxcleme/beadcolors','raw/mard.csv',sha)
(ROOT/'palettes/mard-source.csv').write_bytes(raw)
(ROOT/'licenses/beadcolors-MIT.txt').write_bytes(file('maxcleme/beadcolors','LICENSE',sha))
rows=list(csv.reader(io.StringIO(raw.decode())))
colors=[{'code':r[0],'rgb':list(map(int,r[2:5]))} for r in rows if re.fullmatch(r'[A-HM]\d+',r[0])]
colors.sort(key=lambda c:(re.match(r'[A-Z]+',c['code'])[0],int(re.search(r'\d+',c['code'])[0])))
assert len(colors)==221 and len(rows)==291
p={'brand':'MARD','version':'221 / beadcolors@29229889','source':f'https://github.com/maxcleme/beadcolors/blob/{sha}/raw/mard.csv','license':'MIT','note':'社区整理，RGB 为屏幕近似值，非官方实测色卡；实物以店铺色卡和批次为准。','source_sha256':hashlib.sha256(raw).hexdigest(),'colors':colors}
(ROOT/'palettes/mard221.json').write_text(json.dumps(p,ensure_ascii=False,indent=2))
print('Palette saved:',len(colors),flush=True)
fontsha=api('https://api.github.com/repos/google/fonts/commits?path=ofl/notosanssc&per_page=1')[0]['sha']
(ROOT/'fonts/NotoSansSC.ttf').write_bytes(file('google/fonts','ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf',fontsha))
(ROOT/'licenses/NotoSansSC-OFL.txt').write_bytes(file('google/fonts','ofl/notosanssc/OFL.txt',fontsha))
(ROOT/'fonts/source.json').write_text(json.dumps({'repository':'google/fonts','commit':fontsha,'path':'ofl/notosanssc/NotoSansSC[wght].ttf','license':'OFL-1.1'},indent=2))
print('Font saved',flush=True)
