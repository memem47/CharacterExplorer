"""Report local overrides and inherited definitions without writing files."""
import sys
from pathlib import Path
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO/'src'))
from settings import read, resolve, differences

def main():
    root = REPO/'local'
    config = resolve(root)
    for key, status in differences(read(REPO/'defaults/config.json'), config):
        print(f'{status}: {key}')
    for p in sorted((REPO/'defaults/prompts').glob('*.json')):
        local = root/'prompts'/p.name
        print(f'{p.name}: '+('local' if local.exists() else 'inherited default'))

if __name__ == '__main__': main()
