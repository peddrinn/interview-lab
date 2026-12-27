"""Headless checks of the UI event state machine, without creating Tk windows."""
import queue
import time
import unittest
from types import SimpleNamespace
from interview_lab.ui import App
from interview_lab.recorder import Recording
from interview_lab.stt import SttResult


class Var:
    def __init__(self, v=''): self.value=v
    def set(self, v): self.value=v
    def get(self): return self.value


class Draft:
    def __init__(self, value=''): self.value=value
    def get(self,*_): return self.value+'\n'
    def insert(self,where,text): self.value+=text
    def focus_set(self): pass


class UITests(unittest.TestCase):
    def app(self):
        app=App.__new__(App)
        app.session=SimpleNamespace(turns=[{'role':'assistant','content':'Q'}])
        app.root=SimpleNamespace(after=lambda *args:None)
        app.recorder=None
        app.engine=None
        app.events=queue.Queue()
        app.generation=3
        app.busy=False
        app.audio=False
        app.transcribing=True
        app.status=Var()
        app.clock=Var()
        app.answer=Draft('existing draft')
        app.started=time.monotonic()
        app.limit=1200
        app.last_recording=Recording(b'\0\0'*16000,1.)
        app.refresh=lambda:None
        return app

    def test_stt_success_only_edits_draft(self):
        app=self.app()
        app.events.put(('stt',3,(SttResult('hello',.2),'')))
        app.poll()
        self.assertEqual(app.answer.value,'existing draft hello')
        self.assertFalse(app.transcribing)
        self.assertIsNone(app.last_recording)
        # No user turn is sent automatically.
        self.assertEqual(len(app.session.turns),1)

    def test_stt_failure_preserves_recording_and_text(self):
        app=self.app()
        app.events.put(('stt_error',3,'failure'))
        app.poll()
        self.assertIsNotNone(app.last_recording)
        self.assertEqual(app.answer.value,'existing draft')
        self.assertFalse(app.transcribing)
        self.assertIn('failure',app.status.value)

    def test_stale_event_ignored(self):
        app=self.app()
        app.events.put(('stt',2,(SttResult('old answer',.2),'')))
        app.poll()
        self.assertEqual(app.answer.value,'existing draft')
        self.assertTrue(app.transcribing)

    def test_busy_transcription_blocks_sending(self):
        app=self.app()
        app.send()
        self.assertEqual(len(app.session.turns),1)
        self.assertEqual(app.answer.value,'existing draft')
