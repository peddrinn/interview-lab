import json, tomllib
from pathlib import Path
# Editable uv install points to the repository, even when launched elsewhere.
ROOT = Path(__file__).resolve().parents[2]

def settings():
    with (ROOT / 'config.toml').open('rb') as f:
        cfg = tomllib.load(f)
    for key in ('model', 'voices'):
        p = Path(cfg['tts'][key]).expanduser()
        cfg['tts'][key] = str(ROOT / p) if not p.is_absolute() else str(p)
    for key in ('model', 'runner'):
        if cfg.get('stt', {}).get(key):
            p = Path(cfg['stt'][key]).expanduser()
            cfg['stt'][key] = str(ROOT / p) if not p.is_absolute() else str(p)
    return cfg

def load_plan(path):
    p = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(p, dict) or not isinstance(p.get('role'), str) or not p['role'].strip():
        raise ValueError('JSON precisa conter role (texto).')
    if not isinstance(p.get('core_questions'), list) or not p['core_questions']:
        raise ValueError('JSON precisa conter core_questions (lista não vazia).')
    return p
