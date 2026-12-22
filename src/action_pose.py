"""Whole-body pose library: select directly, without an expression mode."""
GROUPS={'neutral','fashion','combat'}
def domains(c,lib,override=None):
    s=c['action_pose']
    if s['mode'] not in ('fixed','random'):raise ValueError('Invalid action_pose mode')
    vals=override if override is not None else ([s['value']] if s['mode']=='fixed' else s['candidates'])
    if not vals or any(v!='independent' and (v not in lib or lib[v]['group'] not in GROUPS) for v in vals):raise ValueError('Invalid action pose candidates')
    return vals
def apply(key,lib,pos,neg,anatomy=None):
    if key=='independent':return
    item=lib[key]
    if item['group'] not in GROUPS:raise ValueError('Invalid pose group')
    if anatomy and (anatomy['form']!='cyborg' or anatomy['arms']!=2 or anatomy['legs']!=2 or anatomy['head']=='absent'):
        pos.append('dynamic mechanical chassis orientation' if item['group']=='combat' else 'stable mechanical chassis orientation')
        return
    pos.append(item['prompt'])
