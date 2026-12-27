import json
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from .paths import private_sessions_dir


class Session:
    def __init__(self, plan, language, duration, directory=None):
        directory = Path(directory) if directory is not None else private_sessions_dir()
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = directory / (datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
        self.data = dict(plan=plan, language=language, duration=duration,
                         started=datetime.now(timezone.utc).isoformat(),
                         status='in_progress', turns=[])
        self.save()

    @property
    def turns(self):
        return self.data['turns']

    def add(self, role, content):
        self.turns.append(dict(role=role, content=content))
        try:
            self.save()
        except Exception:
            self.turns.pop()
            raise

    def finish(self):
        self.data.update(status='finished', ended=datetime.now(timezone.utc).isoformat())
        self.save()

    def save(self):
        md = '# '+self.data['plan']['role']+'\n\nStatus: '+self.data['status']+'\n\n'
        md += '\n\n'.join('### '+('Interviewer' if t['role']=='assistant' else 'Candidate')+'\n\n'+t['content'] for t in self.turns)
        for suffix, content in [('json',json.dumps(self.data,ensure_ascii=False,indent=2)),('md',md)]:
            dest = self.path.with_suffix('.'+suffix)
            # Temporary file and final file are private (0600).
            tmp = None
            try:
                with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=dest.parent,
                                                 prefix='.'+dest.name+'.',delete=False) as f:
                    tmp = Path(f.name)
                    f.write(content)
                os.replace(tmp,dest)
            finally:
                if tmp is not None and tmp.exists():
                    tmp.unlink()
