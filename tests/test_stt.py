from pathlib import Path
import tempfile
import unittest
import os
import sys
import subprocess
from unittest.mock import patch

from interview_lab.stt import SttEngine, SttError, verified_vulkan
from interview_lab.session import Session
from interview_lab.paths import data_dir
from interview_lab.recorder import Recorder


MOCK_RUNNER = """#!/usr/bin/env python3
import sys, json, os, time
model=sys.argv[1]
backend=sys.argv[3]
if backend=='vulkan':
    print('ggml_vulkan: 0 = '+('Intel HD' if 'wrong' in model else 'NVIDIA GeForce 930MX')+' (NVIDIA)', file=sys.stderr, flush=True)
    print('whisper_backend_init_gpu: using Vulkan0 backend', file=sys.stderr, flush=True)
print(json.dumps({'event':'ready','load_s':.2}),flush=True)
while True:
    line=sys.stdin.buffer.readline()
    if not line or line.strip()==b'quit': break
    lang,ctx,n=line.decode().strip().split()
    raw=sys.stdin.buffer.read(int(n)*2)
    assert len(raw)==int(n)*2 and ctx=='0'
    if 'fail' in model:
        print(json.dumps({'event':'result','rc':-1}),flush=True); break
    print(json.dumps({'event':'result','rc':0,'infer_s':.01,
                      'text':lang+':'+str(os.getpid())}),flush=True)
"""


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.runner = self.root/'mock-runner'
        self.runner.write_text(MOCK_RUNNER, encoding='utf-8')
        self.runner.chmod(0o700)
        self.engines = []
        # Run the fixture as Python explicitly, not via a Unix shebang.
        real_popen = subprocess.Popen
        def launch(args, **kwargs):
            if Path(args[0]) == self.runner:
                args = [sys.executable, *args]
            return real_popen(args, **kwargs)
        self.patcher = patch('interview_lab.stt.subprocess.Popen', side_effect=launch)
        self.patcher.start()

    def tearDown(self):
        for engine in self.engines:
            engine.close()
        self.patcher.stop()
        self.temp.cleanup()

    def engine(self, model='model.bin', **kw):
        model_path=self.root/model
        model_path.touch()
        cfg={'runner':str(self.runner), 'model':str(model_path), 'timeout':5, **kw}
        e=SttEngine(cfg)
        self.engines.append(e)
        return e

    def test_resident_model_and_language(self):
        engine=self.engine()
        a=engine.transcribe(b'\0\0'*16000,'pt-BR')
        b=engine.transcribe(b'\0\0'*16000,'en')
        self.assertTrue(a.text.startswith('pt:'))
        self.assertTrue(b.text.startswith('en:'))
        self.assertEqual(a.text.split(':')[1],b.text.split(':')[1])
        self.assertEqual(engine.load_s,.2)
        engine.close()
        with self.assertRaises(SttError):
            engine.transcribe(b'\0\0','en')

    def test_wrong_gpu_rejected(self):
        engine=self.engine('wrong.bin')
        with self.assertRaisesRegex(SttError,'GPU Vulkan não confirmada'):
            engine.transcribe(b'\0\0','en')
        self.assertIsNone(engine._proc)

    def test_native_failure_does_not_reuse_context(self):
        engine=self.engine('fail.bin')
        with self.assertRaisesRegex(SttError,'Falha na inferência'):
            engine.transcribe(b'\0\0','pt')
        self.assertIsNone(engine._proc)

    def test_cpu_only_when_explicit(self):
        engine=self.engine(backend='cpu')
        self.assertTrue(engine.transcribe(b'\0\0','en').text.startswith('en:'))

    def test_invalid_audio(self):
        engine=self.engine()
        for audio in (b'',b'\0'):
            with self.assertRaises(SttError):
                engine.transcribe(audio,'en')

    def test_backend_log_validation(self):
        self.assertFalse(verified_vulkan(['use gpu = 1'],'NVIDIA'))
        self.assertTrue(verified_vulkan(['ggml_vulkan: 0 = NVIDIA GeForce 930MX',
                          'whisper_backend_init_gpu: using Vulkan0 backend'],'NVIDIA'))
        self.assertFalse(verified_vulkan(['ggml_vulkan: 0 = Intel HD',
                          'whisper_backend_init_gpu: using Vulkan0 backend'],'NVIDIA'))


class RecorderTests(unittest.TestCase):
    def test_cap_buffer(self):
        recorder=Recorder(max_seconds=1)
        recorder._callback(b'\0\0'*20000,20000,None,'')
        self.assertTrue(recorder.limit_reached)
        self.assertEqual(len(b''.join(recorder._chunks)),32000)
        recorder.cancel()
        self.assertFalse(recorder._chunks)


class PrivacyTests(unittest.TestCase):
    def test_default_sessions_outside_repository(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'XDG_DATA_HOME':d,'LOCALAPPDATA':d}):
            session=Session({'role':'PM'},'en',20)
            self.assertEqual(session.path.parent,Path(d)/'interview-lab'/'sessions')
            session.add('assistant','Q')
            session.add('user','A')
            session.finish()
            for ext in ('.json','.md'):
                p=session.path.with_suffix(ext)
                if os.name != 'nt':
                    self.assertEqual(p.stat().st_mode & 0o777,0o600)
            self.assertEqual(data_dir(),Path(d)/'interview-lab')
