import unittest, tempfile, json
from pathlib import Path
from interview_lab.config import load_plan
from interview_lab.interviewer import messages
from interview_lab.session import Session
class Core(unittest.TestCase):
    def test_plan(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'plan.json'; p.write_text('{}'); self.assertRaises(ValueError,load_plan,p)
            p.write_text('{"role":"PM","core_questions":["Q"]}'); self.assertEqual(load_plan(p)['role'],'PM')
    def test_context(self):
        turns=[{'role':'assistant','content':'Q'},{'role':'user','content':'A'}]; m=messages({'role':'PM'},'pt-BR',turns,10); self.assertEqual(m[1:],turns); self.assertIn('Português brasileiro',m[0]['content'])
    def test_session(self):
        with tempfile.TemporaryDirectory() as d:
            s=Session({'role':'PM'},'en',20,d); s.add('assistant','Q'); s.add('user','A'); s.finish(); self.assertEqual(json.loads(s.path.with_suffix('.json').read_text())['status'],'finished'); self.assertIn('A',s.path.with_suffix('.md').read_text())
