"""Structured SDXL prompt conversion, with explicit axis scope."""
import copy
import json
import ollama_client

AXES=('character','expression','outfit','view','pose','style')
FIELDS=('positive','negative','positive_remove','negative_remove')
DISTANCES=('顔アップ','胸上','腰上','膝上','全身','広め全身')
SYSTEM="""Convert the user request into concise English SDXL image tags, separated by axis.
character: physical identity, hair, eyes, body. expression: facial expression.
outfit: clothes, equipment. pose: body action, stance and object interaction.
view: camera angle, framing, background, subject count. style: artistic medium and rendering.
Only output the requested axes. For revision, return complete replacement fields for those axes,
preserving attributes not requested to change. For new creation, unspecified fields are empty.
Do not invent appearance, sexual details, style exclusions or generic negative tags.
Negative fields are only explicit requested exclusions. Remove fields remove inherited exact tags;
do not use them for deleting previous text in a replacement. Keep weights and comma-separated tags concise.
view mode: first for one character, third for two. distance is a framing identifier, not a translation.
For unspecified view metadata use empty strings in new creation; in revision retain the existing metadata.
Never return prose or code fences. The supplied JSON schema defines the output.
"""

def schema(axes):
    section=dict(type='object',properties={k:{'type':'string'} for k in FIELDS},required=list(FIELDS),additionalProperties=False)
    props={k:copy.deepcopy(section) for k in axes}
    if 'view' in props:
        props['view']['properties'].update(mode={'type':'string','enum':['','first','third']},distance={'type':'string','enum':['',*DISTANCES]})
        props['view']['required']+=['mode','distance']
    return dict(type='object',properties=props,required=list(axes),additionalProperties=False)

def validate(data,axes):
    if not isinstance(data,dict) or set(data)!=set(axes):raise ValueError('変換結果の要素が一致しません')
    out={}
    for axis in axes:
        v=data[axis];fields=set(FIELDS)|({'mode','distance'} if axis=='view' else set())
        if not isinstance(v,dict) or set(v)!=fields or any(not isinstance(x,str) or len(x)>4000 for x in v.values()):
            raise ValueError('変換結果の形式が不正です: '+axis)
        if axis=='view' and (v['mode'] not in ('','first','third') or v['distance'] not in ('',*DISTANCES)):raise ValueError('視点の形式が不正です')
        out[axis]={k:x.strip() for k,x in v.items()}
    return out

def merge(current,proposal,axes):
    proposal=validate(proposal,axes)
    result=copy.deepcopy(current)
    for axis,v in proposal.items():
        old=result[axis]
        updated={**old,**{k:v[k] for k in FIELDS},'enabled':True}
        if axis=='view':
            mode=v['mode'] or old.get('mode','first')
            distance=v['distance'] or old.get('distance','全身')
            if mode=='first' and distance in ('膝上','広め全身') or mode=='third' and distance=='顔アップ':
                raise ValueError('既存の視点設定では非対応の撮影距離です')
            updated.update(mode=mode,distance=distance)
        result[axis]=updated
    return result

def convert(text,axes,model,*,current=None,base_url=ollama_client.DEFAULT_URL,temperature=.1,think=False):
    axes=tuple(axes)
    if not text.strip() or len(text)>8000 or not axes or len(set(axes))!=len(axes) or not set(axes)<=set(AXES):raise ValueError('指示と変更対象を確認してください')
    context={k:{f:current[k].get(f,'') for f in FIELDS+('mode','distance') if f in current[k]} for k in axes} if current is not None else None
    prompt=json.dumps(dict(request=text,operation='revise' if context is not None else 'new',current=context),ensure_ascii=False)
    r=ollama_client.generate(model,SYSTEM,prompt,schema(axes),base_url,temperature,think)
    return validate(json.loads(r['response']),axes),r.get('total_duration',0)/1e9
