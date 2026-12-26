"""Non-destructive defaults resolution and explicit differences."""
import copy
import json
from pathlib import Path
from paths import REPO

def read(path):
    path=Path(path)
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except json.JSONDecodeError as e:
        raise ValueError(f'JSON syntax error: {path.resolve()} | line {e.lineno}, column {e.colno}: {e.msg}') from None
    except UnicodeDecodeError as e:
        raise ValueError(f'JSON encoding error: {path.resolve()} | UTF-8 required') from e

def merge(default, local):
    # A gene selector is atomic: never mix fixed and random fields.
    if isinstance(default, dict) and isinstance(local, dict) and 'mode' not in default and 'mode' not in local:
        result = copy.deepcopy(default)
        for key, value in local.items():
            result[key] = merge(default[key], value) if key in default else copy.deepcopy(value)
        return result
    return copy.deepcopy(local)

def resolve(root, defaults=REPO/'defaults'):
    root, defaults = Path(root), Path(defaults)
    config = root/'config.json'
    if not config.is_file():
        raise FileNotFoundError('local/config.json not found. Run python tools/init_local.py --checkpoint MODEL')
    local=read(config);result=merge(read(defaults/'config.json'),local)
    if 'clothing_mode' not in local:
        from clothing import mode
        result.pop('clothing_mode',None);result['clothing_mode']=mode(result)
    import temp_cleanup
    return temp_cleanup.resolved(result,root)

def prompt_path(root,key,defaults=REPO/'defaults'):
    rel=Path('prompts')/(key+'.json')
    local=Path(root)/rel
    return local if local.is_file() else Path(defaults)/rel

def prompt_definition(root,key,defaults=REPO/'defaults'):
    path=prompt_path(root,key,defaults)
    rule=read(path)
    if key=='render_style' and Path(root).resolve()!=Path(defaults).resolve():
        # Add promoted experiment styles without overwriting existing local choices.
        promoted=read(Path(defaults)/'prompts'/'preferred_style.json')
        rule={**promoted,**rule}
    if key=='mechanical':
        import bands
        return bands.upgrade_mechanical(rule,read(Path(defaults)/'prompts'/'mechanical.json'))
    if key=='safety':
        return safety_definition(read(Path(defaults)/'prompts'/'safety.json'),rule)
    return rule

def safety_definition(standard,local):
    """Merge standard and local additions in order, without modifying either file."""
    if not isinstance(standard,dict) or not isinstance(local,dict):
        raise ValueError('safety.json: object required')
    result=copy.deepcopy(local)
    result.pop('optional_tags',None)  # Ignore obsolete metadata in older local files.
    for key in ('positive_add','negative_add'):
        base=standard.get(key,[])
        extra=local.get(key,[])
        for values in (base,extra):
            if not isinstance(values,list) or any(not isinstance(t,str) or not t.strip() for t in values):
                raise ValueError('safety.json: invalid '+key)
        result[key]=list(dict.fromkeys([*base,*extra]))
    return result

def changed_prompts(current,baseline):
    return {k:v for k,v in current.items() if k not in baseline or v!=baseline[k]}

def differences(default, effective, prefix=''):
    if isinstance(default, dict) and isinstance(effective, dict):
        result = []
        for k in sorted(default.keys() | effective.keys()):
            p = prefix+'.'+k if prefix else k
            if k not in default: result.append((p, 'local-only'))
            elif k not in effective: result.append((p, 'missing'))
            else: result.extend(differences(default[k], effective[k], p))
        return result
    return [] if default == effective else [(prefix, 'changed')]
