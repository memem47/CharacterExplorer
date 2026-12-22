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
    return merge(read(defaults/'config.json'), read(config))

def prompt_definition(root, key, defaults=REPO/'defaults'):
    rel = Path('prompts')/(key+'.json')
    local = Path(root)/rel
    # Whole-file replacement: preserve ordered rules and user deletions.
    standard=Path(defaults)/rel
    if key!='safety' or not local.is_file():return read(local if local.is_file() else standard)
    return safety_definition(read(standard),read(local))

def safety_definition(standard,local):
    # Keep the common baseline; local additions may extend it, never silently weaken it.
    result=copy.deepcopy(local)
    for key in ('positive_add','negative_add'):
        values=local.get(key,[])
        if not isinstance(values,list) or not all(isinstance(x,str) for x in values):raise ValueError('safety.json: '+key+' must be a list of strings')
        result[key]=list(dict.fromkeys([*standard[key],*values]))
    return result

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
