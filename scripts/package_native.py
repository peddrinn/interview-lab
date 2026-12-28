"""Package one native release worker and its upstream license."""
import argparse
from pathlib import Path
import zipfile
from install_native import platform_id, exe_name, sha256


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--backend',choices=('cpu','vulkan'),required=True)
    p.add_argument('--input',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    archive=args.output/f'interview-lab-{platform_id()}-{args.backend}.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in (exe_name(args.backend),'LICENSE-whisper.txt'):
            z.write(args.input/name,arcname=name)
    archive.with_name(archive.name+'.sha256').write_text(sha256(archive)+'  '+archive.name+'\n',encoding='ascii')
    print(archive)

if __name__=='__main__':
    main()
