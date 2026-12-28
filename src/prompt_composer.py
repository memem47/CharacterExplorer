"""Editable prompt components, local overrides and deterministic composition."""
import copy
from pathlib import Path
import character_intro as intro
import character_library as library
import scene_camera,scene_policy,settings,engine,record_lock
from paths import ROOT,REPO

AXES=('character','expression','outfit','view','pose','style')
LABELS=dict(character='顔立ち',expression='表情',outfit='衣装・装備',view='視点・構図',pose='姿勢',style='画風')

def part(p='',n='',pr='',nr='',**meta):
    return dict(positive=p,negative=n,positive_remove=pr,negative_remove=nr,**meta)

def tags(v):
    # Keep weighted expressions and commas inside parentheses intact.
    if isinstance(v,list):return [t for x in v for t in tags(x)]
    out=[];buf=[];depth=0
    for c in v:
        if c=='(':depth+=1
        elif c==')':depth=max(0,depth-1)
        if c in ',\n' and depth==0:
            if ''.join(buf).strip():out.append(''.join(buf).strip())
            buf=[]
        else:buf.append(c)
    if ''.join(buf).strip():out.append(''.join(buf).strip())
    return out

def text(v):return ', '.join(tags(v))

def rule(v,**meta):
    return part(text(v.get('positive_add',v.get('positive',[]))),text(v.get('negative_add',v.get('negative',[]))),text(v.get('positive_remove',[])),text(v.get('negative_remove',[])),**meta)

def split_character(value,root=ROOT):
    """Best-effort split of legacy comma-separated free text; never discard a tag."""
    result={k:part() for k in ('character','expression','outfit')}
    import re
    expression=re.compile(r'\b(expression|smil\w*|frown\w*|laugh\w*|blush\w*|crying|tears|closed eyes|open eyes|closed mouth|open mouth|clenched teeth|furrowed brows)\b',re.I)
    clothing=re.compile(r'\b(outfit|clothes|clothing|dress|skirt|shirt|coat|jacket|armor|armour|boots?|gloves?|sword|shield|weapon|gun|belt|cape|uniform|bodysuit|stockings|pants|trousers|necklace|earrings?|accessor\w*|helmet|fabric|sleeves?|corset|robe|scarf|shoes?|gauntlets?|greaves|leather)\b',re.I)
    for field in ('positive','negative','positive_remove','negative_remove'):
        groups={k:[] for k in result}
        for tag in tags(value.get(field,'')):
            axis='outfit' if clothing.search(tag) else 'expression' if expression.search(tag) else 'character'
            groups[axis].append(tag)
        for axis in groups:result[axis][field]=', '.join(groups[axis])
    return result

def character_components(name,root=ROOT):
    value=library.load(name,root)
    if isinstance(value.get('components'),dict):
        return {k:{**part(),**value['components'].get(k,{})} for k in ('character','expression','outfit')}
    return split_character(part(value['prompt'],value.get('negative','')),root)

def storage(root):return Path(root)/'prompt_components.json'

def presets(root=ROOT):
    d=intro.definitions(root);policy=scene_policy.load(root)
    camera=scene_camera.validate_definition(settings.prompt_definition(root,'scene_camera'),policy)
    result={k:{} for k in AXES}
    for k in ('character','expression','outfit'):result[k]['指定なし']=part()
    for group,values in settings.prompt_definition(root,'scene_facial_features').items():
        for key,v in values.items():
            if key!='unspecified':result['expression'][group+' / '+key]=rule(v)
    for name in library.listing(root):
        v=library.load(name,root)
        components=character_components(name,root)
        result['character'][name]={**components['character'], 'library_name':name,'portrait':False}
        result['outfit'][name]=components['outfit']
        if components['expression']['positive'] or components['expression']['negative']:result['expression'][name]=components['expression']
        if v.get('portrait_prompt'):
            portrait_negative=text([v.get('negative',''),v.get('portrait_negative','')])
            portrait_parts=split_character(part(v['portrait_prompt'],portrait_negative),root)
            result['character'][name+' [顔アップ]']={**portrait_parts['character'],'library_name':name,'portrait':True}
            result['outfit'][name+' [顔アップ]']=part()
    for mode,shots in camera['shots'].items():
        for distance,p in shots.items():
            close=distance not in ('全身','広め全身')
            n=policy['first_negative_add'] if mode=='first' else policy['third_negative_remove']
            result['view'][('一人称' if mode=='first' else '三人称')+'・'+distance]=part(
                text([policy['first_prefix'],camera['first_interaction'],p] if mode=='first' else p),
                text(n if mode=='first' else []),
                '',text(policy['crop_negative'] if close else []),
                mode=mode,distance=distance)
    for k,v in d['poses'].items():result['pose'][v['label']]=rule(v)
    for v in settings.prompt_definition(root,'scene_pose_round1')['cases']:
        result['pose'][v['id']+' '+v['label']]=part(text(v['pose']),text(v['negative']))
    for k,v in {**settings.read(REPO/'defaults/prompts/preferred_style.json'),**d['styles']}.items():
        result['style'][k]=rule(v)
    if storage(root).exists():
        saved=settings.read(storage(root))
        for k in AXES:result[k].update(saved.get(k,{}))
    return result

def save(axis,name,value,root=ROOT,overwrite=False):
    if axis not in AXES or not name.strip():raise ValueError('要素名と保存名を指定してください')
    name=name.strip()
    if name in presets(root)[axis] and not overwrite:raise FileExistsError('同名プリセットが存在します')
    p=storage(root);p.parent.mkdir(parents=True,exist_ok=True)
    with record_lock.hold(p.parent):
        data=settings.read(p) if p.exists() else {}
        data.setdefault(axis,{})[name]=copy.deepcopy(value)
        engine.save_json(p,data)

def compose(parts,root=ROOT):
    d=intro.definitions(root);policy=d['policy']
    safety=settings.prompt_definition(root,'safety')
    trace=[];p=[];n=[]
    def add(target,values,source,side):
        seen={t.casefold() for t in target}
        for t in tags(values):
            if t.casefold() not in seen:
                target.append(t);seen.add(t.casefold())
                trace.append(source+' '+side+' ADD: '+t)
    def remove(target,values,source,side):
        keys={t.casefold() for t in tags(values)}
        gone=[t for t in target if t.casefold() in keys]
        target[:]=[t for t in target if t.casefold() not in keys]
        trace.extend(source+' '+side+' REMOVE: '+t for t in gone)
    view=parts['view'];mode=view.get('mode','first');distance=view.get('distance','全身')
    close=distance not in ('全身','広め全身')
    common=d['base']['positive']+d['positive']
    add(p,common,'共通','Positive')
    remove(p,policy['base_positive_remove']+policy['presentation_positive_remove'],'紹介絵policy','Positive')
    # Camera owns framing and count. Do not leak the introduction full-body defaults.
    camera=scene_camera.validate_definition(settings.prompt_definition(root,'scene_camera'),scene_policy.load(root))
    old=tags(camera['shots']['first']['全身'])+['head to toe','entire figure visible','feet visible']
    remove(p,old,'視点優先','Positive')
    if mode=='third':remove(p,['solo','one adult character'],'三人称','Positive')
    add(n,d['base']['negative']+d['negative'],'共通','Negative')
    if mode=='third':remove(n,['extra person','multiple characters','solo','single character'],'三人称','Negative')
    add(p,d['image_quality']['positive'],'画質','Positive')
    add(n,d['image_quality']['negative'],'画質','Negative')
    # Style removes inherited common tags only, as in the style experiments.
    style=parts['style']
    if style.get('enabled',True):
        remove(p,style['positive_remove'],'画風・共通限定','Positive')
        remove(n,style['negative_remove'],'画風・共通限定','Negative')
    add(p,policy['positive_add'],'紹介絵policy','Positive')
    add(n,policy['negative_add'],'紹介絵policy','Negative')
    if close:remove(n,policy['portrait_negative_remove'],'近距離・共通限定','Negative')
    for axis in ('view','character','expression','outfit','pose','style'):
        v=parts.get(axis,part())
        if not v.get('enabled',True):continue
        if axis!='style':
            remove(p,v['positive_remove'],LABELS[axis],'Positive')
            remove(n,v['negative_remove'],LABELS[axis],'Negative')
        add(p,v['positive'],LABELS[axis],'Positive')
        add(n,v['negative'],LABELS[axis],'Negative')
    add(p,safety['positive_add'],'共通安全','Positive')
    add(n,safety['negative_add'],'共通安全','Negative')
    conflicts=sorted({t.casefold() for t in p}&{t.casefold() for t in n})
    return dict(positive=', '.join(p),negative=', '.join(n),trace=trace,conflicts=conflicts,mode=mode,distance=distance)

HELP="""連結順序：共通base・紹介絵・画質 → 画風のremove（共通タグのみ）→ 紹介絵補助 → 視点 → 顔立ち → 表情 → 衣装・装備 → 姿勢 → 画風 → 共通安全。
各部品のPositive/Negativeは編集欄が正。removeは大文字小文字を無視した完全一致。画風以外のremoveはその時点までのタグに適用し、後続の追加は可能。重複は最初の出現を保持。共通安全は最後に必ず追加。
紹介絵の全身指定は視点に任せる。三人称では共通の単独指定を外す。近距離では共通のcropped/out of frameを外す。ユーザーの髪・衣装・年齢表現などは自動置換しない。正負同一タグは警告し、勝手に解消しない。意味的な矛盾（正面と背面など）は手動確認。
三人称は既存の二人用構図。一つの顔立ち欄に二人分を記述できるが属性分離は保証しない。キャラクター選択で顔立ちと衣装を同時に読み込む。表情は維持する。旧JSONはタグ単位の推定分離なので編集して確認する。顔アップ用設定では衣装を空にする。旧合成用プリセットは元のタグを維持する。視点IDは画像サイズにも使う。姿勢の向きと視点が競合する場合は編集する。
上書き・名前付き保存はlocal/prompt_components.json内の合成用プリセット。元のキャラライブラリや標準JSONは変更しない。生成時の部品と最終文を記録する。"""
