"""Install versioned worker binaries from Interview Lab releases, or build locally."""
import argparse
import ctypes
import ctypes.util
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen, Request
import zipfile

from download_models import download, ROOT

import tomllib

VERSION = tomllib.loads((ROOT/'pyproject.toml').read_text(encoding='utf-8'))['project']['version']
RELEASE = f'https://github.com/peddrinn/interview-lab/releases/download/v{VERSION}/'


def platform_id():
    arch = platform.machine().lower()
    system = platform.system().lower()
    if arch not in ('amd64','x86_64') or system not in ('linux','windows'):
        raise RuntimeError('Release binaries support Windows and Linux x86-64 only. Build locally on other supported architectures.')
    return system+'-x86_64'


def exe_name(backend):
    return 'stt-runner-'+backend+('.exe' if os.name=='nt' else '')


def has_vulkan_loader():
    try:
        if os.name == 'nt':
            ctypes.WinDLL('vulkan-1.dll')
        else:
            ctypes.CDLL(ctypes.util.find_library('vulkan') or 'libvulkan.so.1')
        return True
    except OSError:
        return False


def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def install_release(backend, dest):
    asset = f'interview-lab-{platform_id()}-{backend}.zip'
    exe = exe_name(backend)
    with tempfile.TemporaryDirectory() as td:
        folder = Path(td)
        archive = download(RELEASE+asset, folder/asset)
        checksum = download(RELEASE+asset+'.sha256', folder/(asset+'.sha256')).read_text().split()[0]
        if len(checksum)!=64 or sha256(archive)!=checksum.lower():
            raise RuntimeError('Release checksum mismatch.')
        with zipfile.ZipFile(archive) as z:
            # Extract only the two known root files; no arbitrary archive paths.
            for filename in (exe, 'LICENSE-whisper.txt'):
                info = z.getinfo(filename)
                if info.file_size < 1 or info.file_size > 500*1024*1024:
                    raise RuntimeError(f'Unexpected release asset size: {filename}')
                with z.open(info) as source, (folder/filename).open('wb') as target:
                    shutil.copyfileobj(source,target)
        dest.mkdir(parents=True,exist_ok=True)
        staged = folder/exe
        if os.name != 'nt':
            staged.chmod(0o755)
        # Check CPU executable can launch before replacing any installed file.
        if backend == 'cpu':
            result = subprocess.run([str(staged),'--devices'],capture_output=True,timeout=30,check=True)
            if result.stdout.strip() != b'[]':
                raise RuntimeError('Unexpected CPU runner probe response.')
        # Stage on the destination filesystem for atomic replacement (tmp may be a different volume).
        temp = dest/(exe+'.new')
        try:
            shutil.copy2(staged,temp)
            os.replace(temp,dest/exe)
            shutil.copy2(folder/'LICENSE-whisper.txt',dest/'LICENSE-whisper.txt')
        finally:
            temp.unlink(missing_ok=True)


def ensure(backend, build, force):
    dest = ROOT/'native'/'bin'
    target = dest/exe_name(backend)
    if target.is_file() and not force:
        print(f'Reusing {target.name}',flush=True)
        return
    if build:
        subprocess.run([sys.executable,str(ROOT/'scripts'/'build_native.py'),'--backend',backend],check=True)
    else:
        install_release(backend,dest)
    if not target.is_file():
        raise RuntimeError(f'Runner not created: {target}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--backend',choices=('auto','cpu','vulkan'),default='auto')
    p.add_argument('--build',action='store_true',help='Build native runner locally (developer tools required)')
    p.add_argument('--force',action='store_true',help='Replace an existing runner')
    args=p.parse_args()
    try:
        if args.backend in ('auto','cpu'):
            ensure('cpu',args.build,args.force)
        if args.backend=='vulkan':
            ensure('vulkan',args.build,args.force)
        elif args.backend=='auto' and has_vulkan_loader():
            try:
                ensure('vulkan',args.build,args.force)
            except Exception as exc:
                print(f'Vulkan optional install unavailable: {exc}. CPU remains installed.',file=sys.stderr)
    except Exception as exc:
        print(f'Native installation failed: {exc}\\nCheck Releases or use --build with developer tools (see README).',file=sys.stderr)
        return 1
    return 0


if __name__=='__main__':
    raise SystemExit(main())
