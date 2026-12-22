"""Copy existing runtime data without touching the old installation."""
import argparse
import json
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DIRS = ('prompts', 'workflows', 'experiments', 'derived', 'evolution', 'favorites', 'settings_backups')
FILES = ('pose_presets.json', 'GameAsset_SDXL_api.json')


def migrate(source, dest):
    source, dest = Path(source).resolve(), Path(dest).resolve()
    if source == dest or source.is_relative_to(dest) or dest.is_relative_to(source):
        raise ValueError('Source and destination must be separate directories')
    if not (source / 'config.json').is_file():
        raise FileNotFoundError('Source config.json missing')
    config = json.loads((source / 'config.json').read_text(encoding='utf-8-sig'))
    workflow = (source / config['workflow']).resolve()
    if not workflow.is_file():
        raise FileNotFoundError('Source workflow not found: ' + str(workflow))
    if not (source / 'prompts').is_dir():
        raise FileNotFoundError('Source prompts/ missing')
    if workflow.is_relative_to(source):
        relative = workflow.relative_to(source)
    else:
        relative = Path('workflows') / workflow.name
    config['workflow'] = relative.as_posix()
    config.setdefault('quality', 'standard')
    dest.mkdir(parents=True, exist_ok=True)
    copied, skipped = [], []

    def copy_file(src, target):
        if target.exists() or target.is_symlink():
            skipped.append(target.relative_to(dest).as_posix())
            return
        if src.is_symlink() or not src.is_file():
            raise ValueError('Not a regular source file: ' + str(src))
        if not target.parent.resolve().is_relative_to(dest):
            raise ValueError('Destination escapes local directory')
        target.parent.mkdir(parents=True, exist_ok=True)
        # Exclusive creation protects existing data even if another process writes.
        with src.open('rb') as inp, target.open('xb') as out:
            shutil.copyfileobj(inp, out)
        copied.append(target.relative_to(dest).as_posix())

    for name in DIRS:
        folder = source / name
        if folder.is_symlink():
            raise ValueError('Symlink directory: ' + str(folder))
        if folder.is_dir():
            for p in sorted(folder.rglob('*')):
                if p.is_symlink():
                    raise ValueError('Symlink entry: ' + str(p))
                if p.is_file():
                    copy_file(p, dest / p.relative_to(source))
    for name in FILES:
        p = source / name
        if p.is_file():
            copy_file(p, dest / name)
    if not (dest / relative).exists():
        copy_file(workflow, dest / relative)
    target = dest / 'config.json'
    if target.exists() or target.is_symlink():
        skipped.append('config.json')
    else:
        with target.open('x', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        copied.append('config.json')
    return copied, skipped


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path, help='Existing v0.4.4 folder')
    a = p.parse_args()
    copied, skipped = migrate(a.source, REPO / 'local')
    print(f'Copied: {len(copied)}; skipped (not overwritten): {len(skipped)}')
    for name in skipped[:20]: print('Skipped:', name)
    print('Source unchanged. Run python explorer.py --dry-run --count 3')


if __name__ == '__main__':
    main()
