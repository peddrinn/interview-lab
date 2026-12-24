import json, tomllib
from pathlib import Path
ROOT = Path.cwd()

def settings():
    with (ROOT / 'config.toml').open('rb') as f:
        return tomllib.load(f)

def load_plan(path):
    p = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(p, dict) or not isinstance(p.get('role'), str) or not p['role'].strip():
        raise ValueError('JSON precisa conter role (texto).')
    if not isinstance(p.get('core_questions'), list) or not p['core_questions']:
        raise ValueError('JSON precisa conter core_questions (lista não vazia).')
    return p
