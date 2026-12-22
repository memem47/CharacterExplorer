"""All runtime data lives outside tracked source."""
from pathlib import Path
REPO = Path(__file__).resolve().parents[1]
ROOT = REPO / 'local'


def workflow_path(root, value):
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('Workflow must be inside local/. Run the migration tool.')
    return path
