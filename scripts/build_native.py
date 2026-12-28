"""Build the pinned native runner and install it to a staging directory (no admin)."""
import argparse
from pathlib import Path
import subprocess
import os
import platform

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--backend', choices=('cpu', 'vulkan'), default='cpu')
    p.add_argument('--output', type=Path, default=ROOT / 'native' / 'bin')
    p.add_argument('--jobs', type=int, default=min(4, os.cpu_count() or 2))
    p.add_argument('--native-cpu', action='store_true', help='Enable AVX2/FMA on known compatible x64 (not for release)')
    args = p.parse_args()
    if args.jobs < 1:
        p.error('--jobs must be positive')
    if platform.system() not in ('Linux','Windows'):
        p.error('Supported build hosts: Linux and Windows.')
    build = ROOT / '.stt-build' / (args.backend + ('-optimized' if args.native_cpu else ''))
    extra = ['-DINTERVIEW_NATIVE_CPU=ON'] if args.native_cpu else []
    subprocess.run(['cmake','-S',str(ROOT/'native'),'-B',str(build),
                    '-DCMAKE_BUILD_TYPE=Release',
                    f'-DINTERVIEW_VULKAN={"ON" if args.backend=="vulkan" else "OFF"}', *extra],check=True)
    subprocess.run(['cmake','--build',str(build),'--config','Release','--target','stt-runner',
                    '--parallel',str(args.jobs)],check=True)
    # Build just the runner then install only that component, avoiding upstream
    # examples/unused parakeet install targets.
    subprocess.run(['cmake','--install',str(build),'--config','Release',
                    '--prefix',str(args.output.resolve()),'--component','interview-runner'],check=True)

if __name__ == '__main__':
    main()
