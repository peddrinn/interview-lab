from pathlib import Path
from urllib.request import urlretrieve
base='https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'
Path('models').mkdir(exist_ok=True)
for name in ('kokoro-v1.0.onnx','voices-v1.0.bin'):
    dest=Path('models')/name
    if not dest.exists():
        tmp=dest.with_suffix('.part'); print('Downloading',name,flush=True); urlretrieve(base+name,tmp); tmp.replace(dest)
