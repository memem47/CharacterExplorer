"""Local-only Ollama HTTP API; no extra Python packages."""
import json
import urllib.request
import urllib.parse
import urllib.error

DEFAULT_URL='http://localhost:11434'

def request(path,base_url=DEFAULT_URL,payload=None,timeout=10):
    url=urllib.parse.urlsplit(base_url.strip())
    if url.scheme!='http' or url.hostname not in ('localhost','127.0.0.1','::1') or url.username or url.password or url.path not in ('','/') or url.query or url.fragment:
        raise ValueError('Ollama接続先はローカルHTTPアドレスのみ指定できます')
    data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode('utf-8')
    req=urllib.request.Request(base_url.rstrip('/')+path,data=data,headers={'Content-Type':'application/json'})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    try:
        with opener.open(req,timeout=timeout) as response:return json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError('Ollama HTTP '+str(exc.code)+': '+exc.read(4096).decode('utf-8',errors='replace')) from exc
    except (OSError,urllib.error.URLError) as exc:
        raise RuntimeError('Ollamaに接続できません。起動状態を確認してください: '+str(exc)) from exc

def models(base_url=DEFAULT_URL):
    return [m['name'] for m in request('/api/tags',base_url).get('models',[])]

def generate(model,system,prompt,schema,base_url=DEFAULT_URL,temperature=.1,think=False):
    if not model.strip() or model.endswith('-cloud') or ':cloud' in model:
        raise ValueError('ローカルモデルを選択してください')
    if not 0<=temperature<=2:raise ValueError('温度は0〜2')
    available=request('/api/tags',base_url).get('models',[])
    entry=next((m for m in available if m.get('name')==model),None)
    if entry is None:raise ValueError('インストール済みモデルを選択してください')
    if entry.get('remote_host') or entry.get('remote_model') or entry.get('size',0)<=0:
        raise ValueError('クラウドモデルは使用できません')
    payload=dict(model=model,system=system,prompt=prompt,format=schema,stream=False,think=think,keep_alive=0,
                 options=dict(temperature=temperature,num_ctx=4096,num_predict=2048))
    result=request('/api/generate',base_url,payload,timeout=300)
    if result.get('done_reason')=='length':raise ValueError('出力が途中で切れました。入力を短くしてください')
    if not result.get('response'):raise ValueError('Ollamaの応答が空です')
    return result
