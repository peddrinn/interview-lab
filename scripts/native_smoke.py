"""Real release CPU runner smoke test (fetches one model, no microphone/API)."""
import argparse
import json
from pathlib import Path
import subprocess
from download_models import download, STT, ROOT


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runner',type=Path)
    args=parser.parse_args()
    model=download(STT,ROOT/'models'/'ggml-small-q5_1.bin',minimum=1024*1024)
    # Contains CR, LF and 0x1a to catch Windows text-mode pipe breakage.
    pcm=b'\x0d\x00\x0a\x00\x1a\x00' * 5334
    input_data=b'en 0 '+str(len(pcm)//2).encode()+b'\n'+pcm
    input_data+=b'pt 0 '+str(len(pcm)//2).encode()+b'\n'+pcm+b'quit\n'
    proc=subprocess.run([str(args.runner.resolve()),str(model.resolve()),'2','cpu'],
                        input=input_data,capture_output=True,timeout=300,check=True)
    events=[json.loads(line) for line in proc.stdout.splitlines()]
    assert [e['event'] for e in events]==['ready','result','result'],events
    assert all(e['rc']==0 for e in events[1:]),events
    print('Real resident CPU runner: two PCM requests OK.')

if __name__=='__main__':
    main()
