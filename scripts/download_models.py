"""Download official model files, without replacing existing valid local files."""
import argparse
from pathlib import Path
from urllib.request import Request, urlopen
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TTS = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'
STT = 'https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small-q5_1.bin'


def download(url, dest, minimum=1):
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size >= minimum:
        print(f'Already present: {dest.name}', flush=True)
        return dest
    if dest.is_symlink():
        raise RuntimeError(f'Broken or incomplete existing model link: {dest}; fix it before downloading.')
    tmp = None
    print(f'Downloading {dest.name} ...', flush=True)
    try:
        with urlopen(Request(url, headers={'User-Agent': 'Interview-Lab/0.3'}), timeout=120) as response:
            with tempfile.NamedTemporaryFile(dir=dest.parent, prefix=dest.name+'.', suffix='.part',
                                             delete=False) as f:
                tmp = Path(f.name)
                shutil.copyfileobj(response, f, 1024*1024)
            expected = response.headers.get('Content-Length')
        size = tmp.stat().st_size
        if size < minimum or (expected and size != int(expected)):
            raise RuntimeError(f'Incomplete download: {dest.name}')
        tmp.replace(dest)
    finally:
        if tmp and tmp.exists():
            tmp.unlink()
    return dest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tts-only', action='store_true')
    args = p.parse_args()
    models = ROOT / 'models'
    for name in ('kokoro-v1.0.onnx','voices-v1.0.bin'):
        download(TTS+name, models/name, minimum=1024)
    if not args.tts_only:
        download(STT, models/'ggml-small-q5_1.bin', minimum=1024*1024)


if __name__ == '__main__':
    main()
