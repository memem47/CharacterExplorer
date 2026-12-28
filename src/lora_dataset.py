"""Local training candidates and curated exports."""
import copy,hashlib,io,shutil
from pathlib import Path
from PIL import Image
import prompt_composer as pc
import settings,engine,image_store,private_png,record_lock
from paths import ROOT

def definition(root=ROOT):
    return settings.prompt_definition(root,'lora_dataset')

def request(character,style,ids,count,seed,root=ROOT):
    d=definition(root);p=pc.presets(root)
    if not ids or not 1<=count<=100 or len(ids)*count>1000:raise ValueError('構図と枚数を確認してください')
    if seed!='':int(seed)
    batches=[]
    for c in d['cases']:
        if c['id'] not in ids:continue
        distance=c['distance'];name=character
        if distance!='全身' and character+' [顔アップ]' in p['character']:name=character+' [顔アップ]'
        parts=dict(character=copy.deepcopy(p['character'][name]),view=copy.deepcopy(p['view']['一人称・'+distance]),style=copy.deepcopy(p['style'][style]),pose=pc.part(pc.text([c['pose'],d['background']]),d['negative']))
        for v in parts.values():v['enabled']=True
        view=parts['view']
        view['positive']=pc.text([t for t in pc.tags(view['positive']) if t.casefold() not in d['gaze_remove']])
        if distance=='全身':view['positive']=pc.text([view['positive'],d['full_framing']])
        result=pc.compose(parts,root)
        if result['conflicts']:raise ValueError(c['label']+' 正負重複: '+', '.join(result['conflicts']))
        for _ in range(count):
            batches.append(dict(components=parts,composition=result,names=dict(character=character,view=distance,pose=c['label'],style=style),training_case=c['id'],training_caption=pc.text([d['caption_distance'][distance],c['pose'],d['background']])))
    if not batches:raise ValueError('構図なし')
    return dict(**batches[0],count=len(batches),seed=seed,training_batches=batches)

def candidates(character,root=ROOT):
    return [(p,m) for p,m in image_store.catalog(root,image_store.directory(root)) if m.get('genes',{}).get('character_name')==character and m.get('genes',{}).get('training_case') and not m.get('discard_candidate')]

def export(character,selected,trigger,root=ROOT):
    if not selected:raise ValueError('教師画像を選択してください')
    if not (3<=len(trigger)<=64 and trigger.isascii() and trigger[0].isalpha() and trigger.replace('_','').isalnum()):raise ValueError('トリガーは英字開始の半角英数字と_')
    root=Path(root);folder=image_store.directory(root)
    available={str(p):m for p,m in candidates(character,root)}
    out=root/'lora_datasets'/image_store.run_id();out.mkdir(parents=True,exist_ok=False)
    records=[];seen=set();checkpoint=None
    try:
        with record_lock.hold(folder):
            for i,(path,caption) in enumerate(selected,1):
                p=Path(path).resolve()
                if str(p) not in available:raise ValueError('候補を再読込してください')
                m=engine.load_json(p)
                if m.get('status')!='completed' or m.get('discard_candidate'):raise ValueError('未完成または削除候補')
                if not caption.strip():raise ValueError('キャプションを入力してください')
                if checkpoint is None:checkpoint=m['checkpoint']
                if checkpoint!=m['checkpoint']:raise ValueError('異なるcheckpointの混在')
                raw=private_png.read(p.parent/m['image']);digest=hashlib.sha256(raw).hexdigest()
                if digest in seen:raise ValueError('重複画像')
                seen.add(digest);stem=f'{i:03d}'
                with Image.open(io.BytesIO(raw)) as im:im.convert('RGB').save(out/(stem+'.png'))
                (out/(stem+'.txt')).write_text(trigger+', '+caption.strip()+'\n',encoding='utf-8')
                records.append(dict(file=stem+'.png',source=m['image'],case=m['genes']['training_case'],caption=caption,seed=m['seed']))
        engine.save_json(out/'dataset.json',dict(character=character,trigger=trigger,checkpoint=checkpoint,images=records))
    except Exception:
        shutil.rmtree(out);raise
    return out
