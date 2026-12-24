import json, uuid, os
from datetime import datetime, timezone
from pathlib import Path
class Session:
    def __init__(self, plan, language, duration, directory='sessions'):
        self.path = Path(directory) / (datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = dict(plan=plan, language=language, duration=duration, started=datetime.now(timezone.utc).isoformat(), status='in_progress', turns=[])
        self.save()
    @property
    def turns(self): return self.data['turns']
    def add(self, role, content):
        self.turns.append(dict(role=role, content=content)); self.save()
    def finish(self):
        self.data.update(status='finished', ended=datetime.now(timezone.utc).isoformat()); self.save()
    def save(self):
        for suffix, content in [('json',json.dumps(self.data,ensure_ascii=False,indent=2)),('md', '# '+self.data['plan']['role']+'\n\nStatus: '+self.data['status']+'\n\n'+ '\n\n'.join('### '+('Interviewer' if t['role']=='assistant' else 'Candidate')+'\n\n'+t['content'] for t in self.turns))]:
            dest=self.path.with_suffix('.'+suffix); tmp=dest.with_suffix(dest.suffix+'.tmp'); tmp.write_text(content,encoding='utf-8'); os.replace(tmp,dest)
