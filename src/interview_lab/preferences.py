"""Private user settings. API key never belongs to the tracked configuration."""
import json
import os
import tempfile
from pathlib import Path

from .paths import data_dir


def preference_path():
    return data_dir() / 'preferences.json'


def load_preferences():
    path = preference_path()
    if not path.exists():
        return {}
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise ValueError('Arquivo de preferências inválido.')
    return value


def save_preferences(changes):
    old = load_preferences()
    old.update(changes)
    path = preference_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix='.preferences-', delete=False) as f:
            tmp = Path(f.name)
            json.dump(old, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()


def get_api_key(root):
    # Environment remains useful for advanced users. Do not load .env into the
    # process environment: editing the UI key should take effect next interview.
    key = os.environ.get('MARITACA_API_KEY', '').strip()
    if key:
        return key
    key = str(load_preferences().get('api_key', '')).strip()
    if key:
        return key
    from dotenv import dotenv_values
    legacy = dotenv_values(Path(root) / '.env')
    return (legacy.get('MARITACA_API_KEY') or '').strip()


def stt_preferences(cfg):
    merged = dict(cfg)
    prefs = load_preferences()
    backend = prefs.get('backend')
    if backend in ('auto','vulkan','cpu'):
        if backend != merged.get('backend'):
            merged.pop('runner', None)
        merged['backend'] = backend
    return merged
