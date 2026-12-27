"""Check local STT without Maritaca or microphone. Run from repo root."""
import argparse
import wave

from interview_lab.config import settings
from interview_lab.stt import SttEngine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav', help='WAV PCM 16-bit mono 16 kHz (ex. amostra do benchmark)')
    parser.add_argument('--language', choices=['en','pt'], default='pt')
    args = parser.parse_args()
    with wave.open(args.wav, 'rb') as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getcomptype()) != (1,2,16000,'NONE'):
            parser.error('Use WAV PCM16 mono 16 kHz.')
        pcm = f.readframes(f.getnframes())
    engine = SttEngine(settings()['stt'])
    try:
        result = engine.transcribe(pcm,args.language)
        print(f'Backend: {engine.backend} | modelo carregado em {engine.load_s:.2f} s')
        print(f'Inferência: {result.infer_s:.2f} s | áudio: {len(pcm)/32000:.2f} s')
        print(result.text)
    finally:
        engine.close()


if __name__ == '__main__':
    main()
