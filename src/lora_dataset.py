"""Local training candidates and curated exports."""
import copy,hashlib,io,shutil
from pathlib import Path
from PIL import Image
import prompt_composer as pc
import settings,engine,image_store,private_png,record_lock
from paths import ROOT

def definition(root=ROOT):
    return settings.prompt_definition(root,'lora_dataset')

def request(character,style,ids,count,seed,root=ROOT,*,outfits=None,expressions=None,backgrounds=None,styles=None):
    """Cycle independently selected variations without multiplying batch size."""

    d=definition(root);p=pc.presets(root)
    if not ids or not 1<=count<=100 or len(ids)*count>1000:raise ValueError('構図と枚数を確認してください')
    if seed!='':int(seed)
    if character=='指定なし' or character not in p['character']:
        raise ValueError('登録キャラクターを選択してください')
    outfits=list(outfits or [character])
    expressions=list(expressions or [])
    backgrounds=list(backgrounds or [d['background']])
    styles=list(styles or [style])
    for axis,names in [('outfit',outfits),('expression',expressions),('style',styles)]:
        if any(name not in p[axis] for name in names):raise ValueError(axis+' のプリセットを確認してください')
    batches=[]
    for c in d['cases']:
        if c['id'] not in ids:continue
        distance=c['distance'];name=character
        if distance!='全身' and character+' [顔アップ]' in p['character']:name=character+' [顔アップ]'
        identity=pc.split_character(p['character'][name],root)['character']
        pose_parts=pc.split_character(pc.part(c['pose']),root)
        pose=pose_parts['character']['positive']
        for i in range(count):
            outfit_name=outfits[i%len(outfits)]
            expression_name=expressions[(i//len(outfits))%len(expressions)] if expressions else None
            background=backgrounds[(i+len(batches)//count)%len(backgrounds)]
            style_name=styles[(i+len(batches)//count)%len(styles)]
            outfit=copy.deepcopy(p['outfit'][outfit_name])
            expression=copy.deepcopy(p['expression'][expression_name]) if expression_name else pose_parts['expression']
            parts=dict(character=copy.deepcopy(identity),outfit=outfit,expression=expression,view=copy.deepcopy(p['view']['一人称・'+distance]),style=copy.deepcopy(p['style'][style_name]),pose=pc.part(pc.text([pose,background]),d['negative']))
            for v in parts.values():v['enabled']=True
            view=parts['view']
            view['positive']=pc.text([tag for tag in pc.tags(view['positive']) if tag.casefold() not in d['gaze_remove']])
            if distance=='全身':view['positive']=pc.text([view['positive'],d['full_framing']])
            result=pc.compose(parts,root)
            if result['conflicts']:raise ValueError(c['label']+' 正負重複: '+', '.join(result['conflicts']))
            actual={tag.casefold() for tag in pc.tags(result['positive'])}
            caption=pc.text([d['caption_distance'][distance],*[tag for tag in pc.tags([pose,expression['positive'],outfit['positive'],background,parts['style']['positive']]) if tag.casefold() in actual]])
            batches.append(dict(components=parts,composition=result,names=dict(character=character,view=distance,pose=c['label'],style=style_name,outfit=outfit_name,expression=expression_name or '構図標準'),training_case=c['id'],training_caption=caption))
    if not batches:raise ValueError('構図なし')
    return dict(**batches[0],count=len(batches),seed=seed,training_batches=batches)

def selection_path(root=ROOT):return Path(root)/'lora_selection.json'

def load_selection(character,root=ROOT):
    path=selection_path(root)
    return settings.read(path).get(character,{}) if path.exists() else {}

def save_selection(character,chosen,root=ROOT):
    if not character:return
    path=selection_path(root);path.parent.mkdir(parents=True,exist_ok=True)
    with record_lock.hold(path.parent):
        data=settings.read(path) if path.exists() else {}
        data[character]=dict(chosen)
        engine.save_json(path,data)

def is_candidate(meta,character):
    genes=meta.get('genes',{})
    return genes.get('character_name')==character and bool(genes.get('training_case')) and not meta.get('discard_candidate')

def candidates(character,root=ROOT):
    return [(p,m) for p,m in image_store.catalog(root,image_store.directory(root)) if is_candidate(m,character)]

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
