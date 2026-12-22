"""Exclusive GUI pose selection, using the existing engine schema."""
import copy
import pose_genes as pg

def values(s):
    return [s['value']] if s['mode']=='fixed' else list(s['candidates'])

def infer(c):
    selected=values(c['action_pose'])
    if any(k!='independent' for k in selected):return 'whole'
    return 'independent' if pg.settings(c)['mode']=='advanced' else 'legacy'

def whole_settings(c,lib):
    s=c.get('gui_whole_pose',c['action_pose'])
    keys=[k for k in values(s) if k!='independent' and k in lib]
    if not keys:keys=list(lib)
    return {'mode':'fixed','value':keys[0]} if len(keys)==1 and s['mode']=='fixed' else {'mode':'random','candidates':keys}

def apply(c,method,legacy,whole,axes):
    result=copy.deepcopy(c)
    result['pose']=copy.deepcopy(legacy)
    result['gui_whole_pose']=copy.deepcopy(whole)
    result['pose_control']={'mode':'advanced' if method=='independent' else 'legacy','axes':copy.deepcopy(axes)}
    if method=='whole':result['action_pose']=copy.deepcopy(whole)
    elif method in ('legacy','independent'):result['action_pose']={'mode':'fixed','value':'independent'}
    else:raise ValueError('Invalid pose method')
    return result
