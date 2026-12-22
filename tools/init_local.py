"""Initialize a clean local profile from public, generic examples."""
import argparse
import json
from pathlib import Path
from shutil import copyfileobj

REPO = Path(__file__).resolve().parents[1]


def initialize(defaults, dest, checkpoint=None):
    defaults, dest = Path(defaults).resolve(), Path(dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    if (dest / 'config.json').exists():
        raise FileExistsError('local/config.json already exists; use existing profile or migrate instead')
    copied, skipped = [], []
    for source in sorted(defaults.rglob('*.json')):
        target = dest / source.relative_to(defaults)
        if target.exists():
            skipped.append(str(target.relative_to(dest)))
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.relative_to(defaults).as_posix() == 'workflows/sdxl_api.json' and checkpoint:
            obj = json.loads(source.read_text(encoding='utf-8'))
            obj['17']['inputs']['ckpt_name'] = checkpoint
            with target.open('x', encoding='utf-8') as f:
                json.dump(obj, f, ensure_ascii=False, indent=2)
        else:
            with source.open('rb') as a, target.open('xb') as b:
                copyfileobj(a, b)
        copied.append(str(target.relative_to(dest)))
    return copied, skipped


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--checkpoint', help='Installed ComfyUI checkpoint filename')
    a = p.parse_args()
    copied, skipped = initialize(REPO/'defaults', REPO/'local', a.checkpoint)
    print(f'Initialized {len(copied)} files; skipped {len(skipped)}. Set checkpoint in GUI before generating.')


if __name__ == '__main__':
    main()
