"""Reset prompt definitions and genetic selectors, preserving generated data and model settings."""
import copy
import datetime
import json
import os
import shutil
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
KEYS=('color','material','pose','face','hairstyle','haircolor','skincolor','eyecolor','bodytype','outfit','age','head_ratio','injury','exposure','mechanical','gender','gearquality','anatomy','action_pose','asset_profiles','details','render_style','body_preset','muscle','chest_size','waist_size','hip_size','thigh_size','shoulder_width','arm_size','calf_size','abdomen','leg_length','body_mass')
def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))
def reset(root,defaults):
    root,defaults=Path(root),Path(defaults)
    path=root/'config.json'
    current=read(path);standard=read(defaults/'config.json')
    result=copy.deepcopy(current)
    for key in (*KEYS,'pose_control','gui_whole_pose'):
        result.pop(key,None)
        if key in standard:result[key]=copy.deepcopy(standard[key])
    backup=root/'settings_backups'/('prompt_reset_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    backup.mkdir(parents=True)
    shutil.copy2(path,backup/'config.json')
    if (root/'prompts').exists():shutil.move(str(root/'prompts'),str(backup/'prompts'))
    if (root/'pose_presets.json').exists():shutil.move(str(root/'pose_presets.json'),str(backup/'pose_presets.json'))
    tmp=path.with_suffix('.reset.tmp')
    tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    os.replace(tmp,path)
    return backup
if __name__=='__main__':
    print('Backup:',reset(REPO/'local',REPO/'defaults'))
    print('Prompt definitions and genetic selections reset. Existing images and workflows kept.')
