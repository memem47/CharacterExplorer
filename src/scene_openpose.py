"""Experiment-only synthetic COCO-18 OpenPose maps and standard ComfyUI nodes."""
import hashlib,io,uuid,copy
from urllib.request import Request,urlopen
import json
import engine,settings
from paths import REPO

EXPERIMENT=19
LIMBS=((1,2),(1,5),(2,3),(3,4),(5,6),(6,7),(1,8),(8,9),(9,10),(1,11),(11,12),(12,13),(1,0),(0,14),(14,16),(0,15),(15,17))
COLORS=((255,0,0),(255,85,0),(255,170,0),(255,255,0),(170,255,0),(85,255,0),(0,255,0),(0,255,85),(0,255,170),(0,255,255),(0,170,255),(0,85,255),(0,0,255),(85,0,255),(170,0,255),(255,0,255),(255,0,170),(255,0,85))

def definition():
    return settings.read(REPO/'defaults/prompts/scene_pose_round2.json')

def study_spec():
    spec=settings.read(REPO/'defaults/prompts/scene_pose_round1.json')
    d=definition()
    spec['cases']=[c for c in spec['cases'] if c['id'] in d['poses']]
    source=spec['styles'][0]['source']
    spec['styles']=[dict(id=c['id'],label=c['label'],source=source) for c in d['conditions']]
    return spec

def render(points,width=1024,height=1536):
    from PIL import Image,ImageDraw
    if len(points)!=18 or any(len(p)!=2 or any(not 0<=v<=1 for v in p) for p in points):
        raise ValueError('Invalid COCO-18 points')
    im=Image.new('RGB',(width,height),'black');draw=ImageDraw.Draw(im)
    xy=[(round(x*(width-1)),round(y*(height-1))) for x,y in points]
    scale=min(width,height)/512
    for i,(a,b) in enumerate(LIMBS):
        draw.line([xy[a],xy[b]],fill=tuple(round(c*.6) for c in COLORS[i]),width=max(1,round(8*scale)))
    radius=max(1,round(4*scale))
    for i,(x,y) in enumerate(xy):
        draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill=COLORS[i])
    out=io.BytesIO();im.save(out,format='PNG');return out.getvalue()

def upload(server,data):
    # Keep the input on ComfyUI for saved workflow resumption.
    name='ce_openpose_'+hashlib.sha256(data).hexdigest()[:24]+'.png'
    boundary='CE'+uuid.uuid4().hex
    parts=[('--'+boundary+'\r\nContent-Disposition: form-data; name="image"; filename="'+name+'"\r\nContent-Type: image/png\r\n\r\n').encode(),data,b'\r\n']
    for key,value in (('type','input'),('subfolder','CharacterExplorer/OpenPose'),('overwrite','true')):
        parts.append(('--'+boundary+'\r\nContent-Disposition: form-data; name="'+key+'"\r\n\r\n'+value+'\r\n').encode())
    parts.append(('--'+boundary+'--\r\n').encode())
    req=Request(server.rstrip('/')+'/upload/image',data=b''.join(parts),headers={'Content-Type':'multipart/form-data; boundary='+boundary})
    with urlopen(req,timeout=30) as response:result=json.load(response)
    if result.get('type','input')!='input' or not result.get('name'):raise ValueError('OpenPose upload failed')
    return '/'.join(filter(None,(result.get('subfolder',''),result['name'])))

def prepare(server,d,width,height):
    info=engine.request(server,'/object_info/ControlNetLoader')
    names=info['ControlNetLoader']['input']['required']['control_net_name'][0]
    if d['model'] not in names:raise ValueError('OpenPoseモデルが見つかりません: '+d['model'])
    for node in ('LoadImage','ControlNetApplyAdvanced'):
        if node not in engine.request(server,'/object_info/'+node):raise ValueError('ComfyUIノードが見つかりません: '+node)
    return {k:upload(server,render(v,width,height)) for k,v in d['poses'].items()}

def apply(workflow,condition,d,image):
    w=copy.deepcopy(workflow)
    strength=condition['strength']
    if not strength:return w
    if not 0<strength<=2 or not 0<=d['start']<d['end']<=1:raise ValueError('Invalid ControlNet strength/range')
    ids=[]
    for _ in range(3):
        i=str(max((int(k) for k in [*w,*ids] if k.isdigit()),default=0)+1);ids.append(i)
    load,model,apply_id=ids
    sampler=w['14']['inputs']
    w[load]={'class_type':'LoadImage','inputs':{'image':image}}
    w[model]={'class_type':'ControlNetLoader','inputs':{'control_net_name':d['model']}}
    w[apply_id]={'class_type':'ControlNetApplyAdvanced','inputs':{'positive':sampler['positive'],'negative':sampler['negative'],'control_net':[model,0],'image':[load,0],'strength':strength,'start_percent':d['start'],'end_percent':d['end']}}
    sampler.update(positive=[apply_id,0],negative=[apply_id,1])
    return w
