"""Local named appearance prompts extracted from recorded generation metadata."""
from pathlib import Path
import copy
import engine,profiles,record_lock,settings
from paths import ROOT

APPEARANCE={'gender','age','face','hairstyle','haircolor','skincolor','eyecolor','head_ratio','outfit','color','material','exposure','mechanical','gearquality','anatomy','muscle','chest_size','waist_size','hip_size','thigh_size','shoulder_width','arm_size','calf_size','abdomen','leg_length','body_mass','face_shape','eye_shape','iris_pattern','pupil_shape','eyebrows','eyelashes','nose_shape','mouth_shape','skin_detail','bangs','hair_texture','head_accessory','neckwear','face_detail','eye_detail','hair_detail','costume_detail','accessory_detail','mechanical_detail','weathering'}

def directory(root=ROOT):return Path(root)/'characters'
def path_for(name,root=ROOT):return directory(root)/(profiles.name_key(name)+'.json')

def listing(root=ROOT):
    names=[]
    for p in directory(root).glob('*.json'):
        try:
            data=settings.read(p);name=data['name']
            if p==path_for(name,root) and isinstance(data['prompt'],str):names.append(name)
        except (OSError,ValueError,KeyError,TypeError,AttributeError):continue
    return sorted(names,key=str.casefold)

def load(name,root=ROOT):
    data=settings.read(path_for(name,root))
    if data['name']!=name or not isinstance(data['prompt'],str):raise ValueError('キャラクター名またはプロンプトが不正です')
    return data

def roles(meta):
    kind=meta.get('asset_type','character')
    if kind=='character':return ['character']
    if kind=='scene':return ['a'] if meta.get('genes',{}).get('shot_mode')=='first' else ['a','b']
    return []

def trace_tags(trace,scene=False):
    tags=[]
    for row in trace or []:
        source=str(row.get('source','')).split('.json')[0]
        if source not in APPEARANCE:continue
        for tag in row.get('positive_remove',[]):
            if tag in tags:tags.remove(tag)
        for tag in row.get('positive_add',[]):
            if tag not in tags:tags.append(tag)
    return tags

def extract(meta,role):
    if role not in roles(meta):raise ValueError('人物画像を選択してください')
    g=meta.get('genes',{})
    if role=='character':
        tags=trace_tags(meta.get('prompt_trace'))
        return ', '.join(tags), '記録された外見タグ。旧記録で抽出できない場合は手動入力。'
    if role=='a' and g.get('shot_mode')=='first':
        trace=trace_tags(g.get('single_prompt_trace'),True)
        distance=g.get('camera_distance')
        free=g.get('a','') if distance not in ('顔アップ','胸上') or g.get('single_selected',{}).get('portrait_free_text') else ''
        return ', '.join(x for x in (free,', '.join(trace)) if x), '人物Aと実際に適用された外見詳細。自由記述内の姿勢・装備は必要に応じて削除。'
    return str(g.get(role,'')), '記録された人物別プロンプト。装備・姿勢を含む場合は必要に応じて削除。'

def save(name,prompt,source=None,role=None,root=ROOT,overwrite=False,portrait_prompt=None,negative=None,portrait_negative=None):
    name=name.strip();prompt=prompt.strip()
    if not prompt:raise ValueError('外見プロンプトを入力してください')
    p=path_for(name,root);p.parent.mkdir(parents=True,exist_ok=True)
    with record_lock.hold(p.parent):
        if p.exists():
            old=settings.read(p)
            if old['name']!=name or not overwrite:raise FileExistsError('同名キャラクターが存在します')
        data={'version':1,'name':name,'prompt':prompt,'source_role':role}
        if portrait_prompt is not None:
            if not isinstance(portrait_prompt,str) or not portrait_prompt.strip():raise ValueError('顔用プロンプトが不正です')
            data['portrait_prompt']=portrait_prompt.strip()
        elif p.exists() and old.get('portrait_prompt') and old['prompt']==prompt:
            data['portrait_prompt']=old['portrait_prompt']
        for key,value in (('negative',negative),('portrait_negative',portrait_negative)):
            if value is None and p.exists():value=old.get(key,'')
            if value is not None:
                if not isinstance(value,str):raise ValueError(key+' must be text')
                if value.strip():data[key]=value.strip()
        if source is not None:
            data['source']={k:copy.deepcopy(source.get(k)) for k in ('image','seed','checkpoint','positive_prompt','negative_prompt','genes')}
        engine.save_json(p,data)
    return p

def import_presets(path,root=ROOT,overwrite=False):
    """Import new names; replace existing prompts only with explicit approval."""
    entries=settings.read(path)
    if not isinstance(entries,list):raise ValueError('キャラクター一覧はJSON配列にしてください')
    checked=[]
    seen=set()
    for item in entries:
        if not isinstance(item,dict) or not isinstance(item.get('name'),str) or not item['name'].strip():
            raise ValueError('各キャラクターにnameとpromptが必要です')
        name=item['name'].strip()
        key=path_for(name,root)
        if 'prompt' not in item:
            if not key.exists():raise ValueError('部分更新には登録済みキャラクターが必要です: '+name)
            old=load(name,root)
            item={**old,**item}
        if not isinstance(item.get('prompt'),str) or not item['prompt'].strip():raise ValueError('prompt is required')
        if key in seen:raise ValueError('JSON内に重複したキャラクター名があります')
        seen.add(key)
        portrait=item.get('portrait_prompt')
        if portrait is not None and (not isinstance(portrait,str) or not portrait.strip()):raise ValueError('portrait_promptは空でない文字列にしてください')
        for k in ('negative','portrait_negative'):
            if k in item and not isinstance(item[k],str):raise ValueError(k+' must be text')
        checked.append((name,item['prompt'],portrait,item.get('negative'),item.get('portrait_negative')))
    added=[];skipped=[]
    for name,prompt,portrait,negative,portrait_negative in checked:
        try:save(name,prompt,root=root,portrait_prompt=portrait,overwrite=overwrite,negative=negative,portrait_negative=portrait_negative);added.append(name)
        except FileExistsError:skipped.append(name)
    return added,skipped

def edit_record(old_name,new_name,prompt,portrait_prompt,root=ROOT,duplicate=False,expected=None,negative=None,portrait_negative=None):
    """Edit or copy a preset, retaining its provenance; never overwrite another name."""
    new_name=new_name.strip();prompt=prompt.strip();portrait_prompt=portrait_prompt.strip()
    if not prompt:raise ValueError('全身用プロンプトを入力してください')
    target=path_for(new_name,root);target.parent.mkdir(parents=True,exist_ok=True)
    with record_lock.hold(target.parent):
        old=path_for(old_name,root) if old_name else None
        data=load(old_name,root) if old else {'version':1,'source_role':None}
        if expected is not None and data!=expected:raise ValueError('別の操作で更新されました。一覧を再読込してください')
        if target.exists() and (old!=target or duplicate):raise FileExistsError('同名キャラクターが存在します')
        data=copy.deepcopy(data);data.update(name=new_name,prompt=prompt)
        if portrait_prompt:data['portrait_prompt']=portrait_prompt
        else:data.pop('portrait_prompt',None)
        for k,v in (('negative',negative),('portrait_negative',portrait_negative)):
            if v is not None:
                if v.strip():data[k]=v.strip()
                else:data.pop(k,None)
        engine.save_json(target,data)
        if old and old!=target and not duplicate:
            try:old.unlink()
            except OSError:
                target.unlink()
                raise
    return target

def delete_record(name,root=ROOT,expected=None):
    p=path_for(name,root)
    with record_lock.hold(p.parent):
        data=load(name,root)
        if expected is not None and data!=expected:raise ValueError('別の操作で更新されました。一覧を再読込してください')
        p.unlink()

def export_presets(path,names,root=ROOT):
    if not names:raise ValueError('出力するキャラクターを選択してください')
    rows=[]
    for name in names:
        data=load(name,root)
        rows.append({k:data[k] for k in ('name','prompt','portrait_prompt','negative','portrait_negative') if k in data})
    engine.save_json(Path(path),rows)
