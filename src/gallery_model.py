"""Pure filtering and pagination for completed-image metadata."""
import hashlib
import json

SEARCH_SCOPES=('label','positive','negative','character','genes')
DEFAULT_SCOPES=('label','positive','character')

def matches(path,m,query='',logic='and',scopes=DEFAULT_SCOPES,checkpoint='all',distance='all',shot='all'):
    g=m.get('genes') or {}
    if checkpoint!='all' and m.get('checkpoint','unknown')!=checkpoint:return False
    if distance!='all' and g.get('camera_distance','unknown')!=distance:return False
    if shot!='all' and g.get('shot_mode','unknown')!=shot:return False
    fields={'label':[str(path),m.get('profile_name',''),m.get('variant_label',''),m.get('run_id','')], 'positive':[m.get('positive_prompt','')], 'negative':[m.get('negative_prompt','')], 'character':[g.get(k,'') for k in ('character_name','character_a_name','character_b_name','a_name','b_name','profile_a','profile_b')]+[m.get('character_name','')], 'genes':[json.dumps(g,ensure_ascii=False)]}
    hay=' '.join(str(x) for k in scopes for x in fields.get(k,())).casefold()
    terms=[t.strip().casefold() for t in query.split(',') if t.strip()]
    include=[t for t in terms if not t.startswith('-')];exclude=[t[1:].strip() for t in terms if t.startswith('-') and t[1:].strip()]
    return not any(t in hay for t in exclude) and (not include or (any if logic=='or' else all)(t in hay for t in include))


def filter_items(items,rating='all',kind='all',style='all',query='',order='newest',stamps=None,random_seed=0,**search_options):
    result=[]
    query=query.casefold().strip()
    for path,m in items:
        score=m.get('rating')
        if rating=='discard' and not m.get('discard_candidate'):continue
        if rating=='unrated' and score in (1,2,3,4,5):continue
        if rating in ('1','2','3','4','5') and score!=int(rating):continue
        if rating=='4+' and score not in (4,5):continue
        if kind!='all' and m.get('asset_type','character')!=kind:continue
        if style!='all' and m.get('art_style','normal')!=style:continue
        if not matches(path,m,query,**search_options):continue
        result.append((path,m))
    def chronological(item):
        path,m=item
        if stamps is not None:return stamps.get(path,0),str(path)
        try:stamp=(path.parent/m['image']).stat().st_mtime_ns
        except (OSError,KeyError,AttributeError,TypeError):stamp=0
        return stamp,str(path)
    if order=='rating':result.sort(key=lambda x:(x[1].get('rating') or 0,chronological(x)),reverse=True)
    elif order=='random':
        result.sort(key=lambda x:(hashlib.sha256((str(random_seed)+'\\0'+str(x[0])).encode('utf-8')).digest(),str(x[0])))
    elif order=='oldest':result.sort(key=chronological)
    else:result.sort(key=chronological,reverse=True)
    return result

def move_page_index(items,page,delta,size=24):
    if size<1:raise ValueError('Invalid page size')
    pages=max(1,(len(items)+size-1)//size)
    return (page+delta)%pages

def page_slice(items,page,size=24):
    if size<1:raise ValueError('Invalid page size')
    pages=max(1,(len(items)+size-1)//size)
    page=max(0,min(page,pages-1))
    return items[page*size:(page+1)*size],page,pages

# Display recorded values rather than the current generation settings.
INFO_FIELDS=(
    ('asset_type','生成対象'),('art_style','画風'),('quality','画質'),
    ('exposure','露出'),('mechanical','機械化'),('gender','性別表現'),
    ('color','衣装色'),('material','衣装材質'),('outfit','衣装'),
    ('face','表情'),('hairstyle','髪型'),('haircolor','髪色'),
    ('skincolor','肌色'),('eyecolor','目色'),('age','年齢'),
    ('head_ratio','頭身'),('render_style','描画タッチ'),('bodytype','旧体形'),
    ('muscle','筋肉量'),('chest_size','胸部'),('waist_size','腰'),
    ('hip_size','骨盤幅・臀部'),('thigh_size','太腿'),('shoulder_width','肩幅'),
    ('arm_size','腕'),('calf_size','ふくらはぎ'),('abdomen','腹部'),
    ('leg_length','脚の長さ'),('body_mass','肉付き'),('injury','外傷'),
    ('pose','ポーズ'),('action_pose','動作'),('gearquality','装備品質'),
    ('asset_shape','形状'),('asset_color','色'),('asset_material','材質'),
    ('seed','Seed'),('cfg','CFG'),('steps','Steps'),
)
def pose_labels(genes,definition=None):
    import pose_genes as pg
    import bands
    result={}
    for k in pg.AXES:
        if k not in genes:continue
        v=genes[k]
        try:
            if k in pg.NUM:
                result[k]=bands.name(bands.find(pg.axis_bands(k,definition),v))
            else:
                result[k]=pg.definition(definition)['options'][k][v]['label']
        except (KeyError,ValueError,TypeError):result[k]=v
    return result

def info_lines(path,m):
    genes=m.get('genes') or {}
    values={**{k:m[k] for k,_ in INFO_FIELDS if k in m},**genes}
    if m.get('effective_anatomy') or 'anatomy_form' in genes:values['mechanical']='部位別指定（全体機械度は非適用）'
    lines=[f"{m.get('profile_name',path.parent.name)}/{m.get('image',path.stem+'.png')}",
           f"評価: {m.get('rating') or '-'} / 世代: {m.get('generation','-')}"]
    from paths import ROOT
    from pathlib import Path
    p=Path(path).resolve()
    try:lines.append('保存先: '+(p.parent/m.get('image',p.stem+'.png')).relative_to(ROOT.resolve()).as_posix())
    except ValueError:lines.append('保存先: '+str(p.parent/m.get('image',p.stem+'.png')))
    if m.get('discard_candidate'):lines.append('削除候補')
    if m.get('comparison_group'):
        if m.get('comparison_cycle'):lines.append(f"周回: {m['comparison_cycle']}/{m.get('comparison_cycles','?')}")
        lines.append(f"比較: {m.get('comparison_index')}/{m.get('comparison_count')} | {m.get('comparison_value')}")
        lines.append('比較グループ: '+str(m['comparison_group']))
    def format_value(v):
        if isinstance(v,(list,tuple)):return ', '.join(map(str,v)) or 'なし'
        if isinstance(v,dict):return ', '.join(f'{k}={x}' for k,x in v.items()) or 'なし'
        return str(v)
    if genes.get('clothing_mode') in ('simple','detailed'):
        values['clothing_mode']='簡単設定' if genes['clothing_mode']=='simple' else '詳細設定'
    labels=dict(INFO_FIELDS)
    labels['clothing_mode']='衣装設定'
    labels.update(background='ロケーション',equipment='携行装備',effect='ゲームエフェクト',scene='シーン・演出')
    import pose_genes as pg
    labels.update(pg.AXES)
    # New images store the actual names used at generation time. Older records
    # use the saved run definition if available, otherwise the standard mapping.
    names=m.get('pose_labels')
    if names is None and any(k in genes for k in pg.AXES):
        import settings
        from pathlib import Path
        folder=Path(path).parent
        manifest=folder/'runs'/(str(m['run_id'])+'.json') if m.get('run_id') else folder/'experiment.json'
        definition=None
        try:definition=settings.read(manifest).get('prompts',{}).get('independent_pose')
        except (OSError,ValueError,TypeError,AttributeError):pass
        names=pose_labels(genes,definition)
    values.update(names or {})
    labels.update({'anatomy_form':'身体構造','anatomy_arms':'腕の本数','anatomy_legs':'脚の本数','anatomy_neck':'首','anatomy_head':'頭部','anatomy_mech_head':'顔・頭部','anatomy_mech_torso':'胴体','anatomy_mech_left_arm':'左腕','anatomy_mech_right_arm':'右腕','anatomy_mech_left_leg':'左脚','anatomy_mech_right_leg':'右脚','details':'ディテール'})
    known=set()
    def group(title,keys):
        rows=[]
        for k in keys:
            if k in known:continue
            known.add(k)
            if k in values and values[k] is not None:rows.append(labels.get(k,k)+': '+format_value(values[k]))
        if rows:lines.append('―― '+title+' ――');lines.extend(rows)
    if values.get('asset_type') is not None:lines.append('生成対象: '+format_value(values['asset_type']))
    known.add('asset_type')
    group('画風・品質',('art_style','render_style','quality','head_ratio'))
    group('衣装・装備',('clothing_mode','exposure','outfit','color','material','gearquality','equipment','asset_shape','asset_color','asset_material'))
    group('人物・顔',('gender','age','skincolor','face','hairstyle','haircolor','eyecolor'))
    group('身体・体型',('bodytype','muscle','chest_size','waist_size','hip_size','thigh_size','shoulder_width','arm_size','calf_size','abdomen','leg_length','body_mass'))
    group('機械化・構造',('mechanical','anatomy_form','anatomy_arms','anatomy_legs','anatomy_neck','anatomy_head','anatomy_mech_head','anatomy_mech_torso','anatomy_mech_left_arm','anatomy_mech_right_arm','anatomy_mech_left_leg','anatomy_mech_right_leg',*[k for k in genes if k.startswith('anatomy_')]))
    group('シーン・演出',('scene',))
    group('背景',('background',))
    group('エフェクト',('injury','effect'))
    group('姿勢・動作',('pose','action_pose',*[k for k in genes if k.startswith('pose_')]))
    group('仕上げ・その他',('details',*[k for k in genes if k not in labels and not k.startswith(('pose_','anatomy_'))]))
    group('生成条件',('seed','cfg','steps'))
    group('その他',values.keys())
    if not genes and m.get('variant_label'):
        lines.extend(x.strip() for x in m['variant_label'].split('|') if x.strip())
    return lines
