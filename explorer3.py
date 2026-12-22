"""Compatibility launcher: python explorer.py [options]."""
import runpy
import sys
from pathlib import Path
src = Path(__file__).resolve().parent / 'src'
sys.path.insert(0, str(src))
if __name__ == '__main__':
    runpy.run_path(str(src / 'explorer.py'), run_name='__main__')
