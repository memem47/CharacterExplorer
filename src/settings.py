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

def prompt_path(root,key,defaults=REPO/'defaults'):
    rel=Path('prompts')/(key+'.json')
    local=Path(root)/rel
    return local if local.is_file() else Path(defaults)/rel

def prompt_definition(root,key,defaults=REPO/'defaults'):
    return read(prompt_path(root,key,defaults))

def safety_tag_lists(rule):
    if not isinstance(rule,dict):raise ValueError('safety.json: object required')
    result={}
    for key in ('positive_add','negative_add'):
        values=rule.get(key,[])
        if not isinstance(values,list) or any(not isinstance(v,str) or not v.strip() for v in values):
            raise ValueError('safety.json: invalid '+key)
        result[key]=set(values)
    return result

def required_safety_tags(defaults=REPO/'defaults'):
    # Only the tracked standard definition determines the required tags.
    # Metadata in a local override cannot change the validation criteria.
    standard=read(Path(defaults)/'prompts'/'safety.json')
    tags=safety_tag_lists(standard)
    optional=safety_tag_lists(standard.get('optional_tags',{}))
    required={}
    for key,values in tags.items():
        if not optional[key]<=values:
            raise ValueError('defaults/prompts/safety.json: optional_tags must be a subset of '+key)
        required[key]=values-optional[key]
        if not required[key]:
            raise ValueError('defaults/prompts/safety.json: missing required '+key)
    return required

def validate_safety(rule,defaults=REPO/'defaults'):
    # Validate the entire local definition without merging or changing it.
    tags=safety_tag_lists(rule)
    for key,minimum in required_safety_tags(defaults).items():
        missing=minimum-tags[key]
        if missing:raise ValueError('safety.json: 必須共通制約が不足: '+', '.join(sorted(missing)))
    return rule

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
