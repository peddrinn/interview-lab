"""Hold one answer as PCM in memory. No audio files or background listening."""
from dataclasses import dataclass
import threading
import time


@dataclass(frozen=True)
class Recording:
    pcm: bytes
    seconds: float
    warning: str = ""


class Recorder:
    def __init__(self, device=None, max_seconds=300):
        self.device = device if device not in ("", None) else None
        self.max_seconds = int(max_seconds)
        if not 1 <= self.max_seconds <= 600:
            raise ValueError("max_record_seconds deve estar entre 1 e 600.")
        self._lock = threading.Lock()
        self._stream = None
        self._chunks = []
        self._frames = 0
        self._rate = 16000
        self._warnings = set()
        self._started = 0.

    @property
    def active(self):
        return self._stream is not None

    @property
    def elapsed(self):
        return time.monotonic() - self._started if self.active else 0.

    @property
    def limit_reached(self):
        with self._lock:
            return self._frames >= self._rate * self.max_seconds

    def _callback(self, indata, frames, timing, status):
        with self._lock:
            if status:
                self._warnings.add(str(status))
            remaining = self._rate * self.max_seconds - self._frames
            take = min(frames, max(0, remaining))
            if take:
                self._chunks.append(bytes(indata)[:take * 2])
                self._frames += take

    def start(self):
        if self.active:
            raise RuntimeError("Já existe uma gravação.")
        import sounddevice as sd
        with self._lock:
            self._chunks.clear()
            self._frames = 0
            self._warnings.clear()
        self._rate = 16000
        # PipeWire usually accepts 16 kHz; fallback to device native rate.
        try:
            sd.check_input_settings(device=self.device, channels=1, dtype="int16", samplerate=16000)
        except Exception:
            self._rate = int(round(sd.query_devices(self.device, "input")["default_samplerate"]))
        stream = sd.RawInputStream(device=self.device, channels=1, dtype="int16",
                                   samplerate=self._rate, callback=self._callback)
        try:
            stream.start()
        except BaseException:
            stream.close()
            raise
        self._stream = stream
        self._started = time.monotonic()

    def stop(self):
        if not self.active:
            raise RuntimeError("Nenhuma gravação em andamento.")
        stream, self._stream = self._stream, None
        error = None
        try:
            stream.stop()
        except Exception as exc:
            error = exc
        finally:
            try:
                stream.close()
            except Exception as exc:
                error = error or exc
        with self._lock:
            pcm = b"".join(self._chunks)
            self._chunks.clear()
            warnings = set(self._warnings)
            self._warnings.clear()
            self._frames = 0
        if error:
            warnings.add(f"microfone: {error}")
        if self._rate != 16000 and pcm:
            # audioop is part of Python 3.11/3.12 (project's supported versions).
            import audioop
            pcm, _ = audioop.ratecv(pcm, 2, 1, self._rate, 16000, None)
        return Recording(pcm, len(pcm)/32000, "; ".join(sorted(warnings)))

    def cancel(self):
        try:
            if self.active:
                stream, self._stream = self._stream, None
                try:
                    stream.abort()
                finally:
                    stream.close()
        finally:
            with self._lock:
                self._chunks.clear()
                self._frames = 0
                self._warnings.clear()
