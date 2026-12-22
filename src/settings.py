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
    return read(local if local.is_file() else Path(defaults)/rel)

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
