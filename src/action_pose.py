"""Whole-body pose library; run-level expression filters sampling and inheritance."""
MODES={'standard':{'neutral','combat'},'fashion':{'neutral','fashion','combat'},'combat':{'neutral','combat'}}
def domains(c,lib,override=None):
    mode=c.get('expression','standard')
    if mode not in MODES:raise ValueError('Invalid expression mode')
    s=c['action_pose']
    if s['mode'] not in ('fixed','random'):raise ValueError('Invalid action_pose mode')
    vals=override if override is not None else ([s['value']] if s['mode']=='fixed' else s['candidates'])
    if not vals or any(v!='independent' and v not in lib for v in vals):raise ValueError('Invalid action pose candidates')
    allowed=[v for v in vals if v=='independent' or lib[v]['group'] in MODES[mode]]
    if not allowed:raise ValueError('選択した姿勢は表現モードに対応していません')
    return allowed
def apply(key,lib,mode,pos,neg,anatomy=None):
    if key=='independent':return
    item=lib[key]
    if item['group'] not in MODES[mode]:raise ValueError('Pose not allowed in expression mode')
    if anatomy and (anatomy['form']!='cyborg' or anatomy['arms']!=2 or anatomy['legs']!=2 or anatomy['head']=='absent'):
        pos.append('dynamic mechanical chassis orientation' if item['group']=='combat' else 'stable mechanical chassis orientation')
        return
    pos.append(item['prompt'])
