import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch, Mock

from interview_lab.preferences import get_api_key, load_preferences, save_preferences, stt_preferences
from interview_lab.paths import data_dir
from interview_lab.stt import AdaptiveStt, select_gpu, SttError, SttResult, probe_vulkan


class PreferencesTests(unittest.TestCase):
    def test_platform_paths(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'XDG_DATA_HOME':d,'LOCALAPPDATA':d}):
            for platform in ('linux','win32'):
                with patch('interview_lab.paths.sys.platform',platform):
                    self.assertEqual(data_dir(), Path(d)/'interview-lab')

    def test_preferences_preserve_secret_and_stt(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'XDG_DATA_HOME':d,'LOCALAPPDATA':d},clear=False):
            save_preferences({'api_key':'test-only','backend':'cpu'})
            save_preferences({'backend':'auto'})
            self.assertEqual(load_preferences(),{'api_key':'test-only','backend':'auto'})
            self.assertEqual(stt_preferences({'backend':'vulkan','model':'model.bin'}),{'backend':'auto','model':'model.bin'})
            path=data_dir()/'preferences.json'
            if os.name!='nt':
                self.assertEqual(path.stat().st_mode & 0o777,0o600)
            with patch.dict(os.environ,{'MARITACA_API_KEY':''}):
                self.assertEqual(get_api_key(d),'test-only')
            with patch.dict(os.environ,{'MARITACA_API_KEY':'environment'}):
                self.assertEqual(get_api_key(d),'environment')

    def test_legacy_dotenv_fallback(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{'XDG_DATA_HOME':d,'LOCALAPPDATA':d,'MARITACA_API_KEY':''}):
            with patch.dict(sys.modules,{'dotenv':SimpleNamespace(dotenv_values=lambda path:{'MARITACA_API_KEY':'old'})}):
                self.assertEqual(get_api_key(d),'old')


GPUS = [
    {'index':0,'name':'Vulkan0','description':'Integrated','discrete':False,'free':8_000_000_000},
    {'index':1,'name':'Vulkan1','description':'Discrete','discrete':True,'free':1_500_000_000},
]


class AdaptiveTests(unittest.TestCase):
    def test_prefer_dedicated_and_allow_name(self):
        self.assertEqual(select_gpu(GPUS)['index'],1)
        self.assertEqual(select_gpu(GPUS,'integrated')['index'],0)
        self.assertIsNone(select_gpu(GPUS,'absent'))

    def test_probe_filters_software_and_clears_legacy_filter(self):
        entries=GPUS+[{'index':2,'name':'Vulkan2','description':'llvmpipe','discrete':False}]
        with patch('interview_lab.stt.subprocess.run',return_value=SimpleNamespace(stdout=json.dumps(entries))) as run:
            with patch.dict(os.environ,{'GGML_VK_VISIBLE_DEVICES':'4'}):
                self.assertEqual(probe_vulkan('runner'),GPUS)
            self.assertNotIn('GGML_VK_VISIBLE_DEVICES',run.call_args.kwargs['env'])

    def engine(self, backend, available=True, fail=False):
        engine=Mock()
        engine.backend=backend
        engine.config={'backend':backend}
        engine.runner=Path('runner')
        engine.available.return_value=available
        if fail:
            engine.transcribe.side_effect=SttError('GPU failure')
        else:
            engine.transcribe.return_value=SttResult('text',.1,backend.upper())
        return engine

    def test_auto_uses_cpu_if_gpu_runner_missing(self):
        e=AdaptiveStt({'backend':'auto'})
        cpu=self.engine('cpu')
        with patch.object(e,'_candidate',side_effect=lambda b: cpu if b=='cpu' else self.engine('vulkan',False)):
            self.assertEqual(e.transcribe(b'\0\0','pt').backend,'CPU')
        e.close()

    def test_auto_fallback_once_and_keeps_cpu(self):
        e=AdaptiveStt({'backend':'auto','vulkan_device':'1'})
        cpu=self.engine('cpu')
        gpu=self.engine('vulkan',fail=True)
        with patch.object(e,'_candidate',side_effect=lambda b: cpu if b=='cpu' else gpu):
            r=e.transcribe(b'\0\0','en')
            self.assertIn('Vulkan falhou',r.backend)
            self.assertEqual(e.transcribe(b'\0\0','pt').text,'text')
        gpu.transcribe.assert_called_once()
        gpu.close.assert_called_once()
        self.assertEqual(cpu.transcribe.call_count,2)
        e.close()

    def test_explicit_gpu_never_falls_back(self):
        e=AdaptiveStt({'backend':'vulkan','vulkan_device':'1'})
        gpu=self.engine('vulkan',fail=True)
        with patch.object(e,'_candidate',return_value=gpu) as candidate:
            with self.assertRaises(SttError):
                e.transcribe(b'\0\0','en')
            candidate.assert_called_once_with('vulkan')
        e.close()

    def test_auto_selected_ordinal_matches_probe(self):
        e=AdaptiveStt({'backend':'auto','vulkan_device':'auto'})
        gpu=self.engine('vulkan')
        with patch.object(e,'_candidate',return_value=gpu), patch('interview_lab.stt.probe_vulkan',return_value=GPUS), patch('interview_lab.stt.SttEngine') as stt:
            selected=e._choose()
            self.assertEqual(stt.call_args.args[0]['gpu_ordinal'],1)
            self.assertEqual(stt.call_args.args[0]['gpu_backend_name'],'Vulkan1')
            self.assertIs(selected,stt.return_value)


class InstallerTests(unittest.TestCase):
    def test_asset_mapping(self):
        script_dir=Path(__file__).resolve().parents[1]/'scripts'
        with patch.object(sys,'path',[str(script_dir),*sys.path]):
            import install_native
        for arch in ('AMD64','x86_64'):
            with patch.object(install_native.platform,'machine',return_value=arch), patch.object(install_native.platform,'system',return_value='Windows'):
                self.assertEqual(install_native.platform_id(),'windows-x86_64')
        with patch.object(install_native.platform,'machine',return_value='aarch64'):
            with self.assertRaises(RuntimeError):
                install_native.platform_id()

    def test_release_install_verifies_checksum_before_replacement(self):
        import hashlib
        import shutil
        import zipfile
        script_dir=Path(__file__).resolve().parents[1]/'scripts'
        with patch.object(sys,'path',[str(script_dir),*sys.path]):
            import install_native as installer
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            asset='interview-lab-'+installer.platform_id()+'-cpu.zip'
            archive=root/asset
            name=installer.exe_name('cpu')
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr(name,'test-binary')
                z.writestr('LICENSE-whisper.txt','test-license')
                z.writestr('../unwanted.txt','not extracted')
            checksum=root/(asset+'.sha256')
            def mocked_download(url,dest):
                src=checksum if url.endswith('.sha256') else archive
                shutil.copyfile(src,dest)
                return Path(dest)
            checksum.write_text('0'*64)
            dest=root/'bin'
            with patch.object(installer,'download',side_effect=mocked_download), patch.object(installer.subprocess,'run',return_value=SimpleNamespace(stdout=b'[]')):
                with self.assertRaisesRegex(RuntimeError,'checksum'):
                    installer.install_release('cpu',dest)
                self.assertFalse((dest/name).exists())
                checksum.write_text(hashlib.sha256(archive.read_bytes()).hexdigest())
                installer.install_release('cpu',dest)
                self.assertEqual((dest/name).read_text(),'test-binary')
                self.assertFalse((root/'unwanted.txt').exists())
