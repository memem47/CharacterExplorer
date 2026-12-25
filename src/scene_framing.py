"""Independent framing axes and non-destructive legacy selection migration."""
import copy
import settings
from paths import ROOT, REPO

def load(scene,root=ROOT):
    rule=settings.prompt_definition(root,'scene_framing')
    standard=settings.read(REPO/'defaults'/'prompts'/'scene_framing.json')
    result=copy.deepcopy(rule)
    for key in ('camera_angle','composition','legacy_composition','legacy_selection'):
        if not isinstance(result.get(key),dict):raise ValueError('scene_framing.json: '+key)
    # Old local scene_explorer.json may contain custom compositions.
    # New dedicated local framing file is authoritative for modern keys.
    old=scene.get('composition',{})
    if not isinstance(old,dict):raise ValueError('scene_explorer.json: composition')
    for key,text in old.items():
        if key in standard['legacy_composition'] and text==standard['legacy_composition'][key]:
            continue
        if key not in result['composition']:
            result['composition'][key]=text
        elif not (root/'prompts'/'scene_framing.json').is_file():
            result['composition'][key]=text
    for axis in ('camera_angle','composition'):
        vals=result[axis]
        if 'unspecified' not in vals or vals['unspecified']!='' or any(not isinstance(v,str) for v in vals.values()):
            raise ValueError('scene_framing.json: '+axis+' requires unspecified empty string and string values')
    return result

def migrate(state,lib):
    s=copy.deepcopy(state)
    rule=lib['framing']
    values=s.get('composition',[])
    if not isinstance(values,list):values=[]
    selected=[];angles=[];distances=[]
    for label in values:
        if not isinstance(label,str):continue
        # Custom definitions take precedence over standard legacy labels.
        if label in lib['composition']:
            selected.append(label);continue
        m=rule['legacy_selection'].get(label)
        if m:
            selected.append(m['composition']);angles.append(m['camera_angle'])
            if m.get('camera_distance'):distances.append(m['camera_distance'])
        else:selected.append(label)
    s['composition']=list(dict.fromkeys(selected))
    if 'camera_angle' not in s:s['camera_angle']=list(dict.fromkeys(angles)) or ['unspecified']
    if not s.get('camera_distance') and distances:s['camera_distance']=distances[0]
    return s
