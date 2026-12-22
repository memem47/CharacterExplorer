"""Read-only JSON syntax checker for configuration and prompt files."""
import json
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
def check(repo):
    repo=Path(repo)
    files=[]
    for directory in ('defaults','local'):
        root=repo/directory
        files.extend(sorted((root/'prompts').glob('*.json')))
        files.extend(sorted((root/'workflows').glob('*.json')))
        files.extend(p for p in (root/'config.json',root/'pose_presets.json',root/'legacy_bands.json') if p.is_file())
    errors=[]
    for p in files:
        try:json.loads(p.read_text(encoding='utf-8-sig'))
        except json.JSONDecodeError as e:
            errors.append(f'{p.relative_to(repo)}:{e.lineno}:{e.colno}: {e.msg}')
        except (OSError,UnicodeDecodeError) as e:errors.append(f'{p.relative_to(repo)}: {e}')
    return files,errors
if __name__=='__main__':
    files,errors=check(REPO)
    for e in errors:print(e)
    print(f'Checked {len(files)} JSON files; {len(errors)} errors.')
    raise SystemExit(bool(errors))
