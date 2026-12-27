"""Persistent native whisper.cpp worker. Called on a background thread."""
from collections import deque
from dataclasses import dataclass
from pathlib import Path
import json
import os
import queue
import re
import subprocess
import threading


class SttError(RuntimeError):
    pass


@dataclass(frozen=True)
class SttResult:
    text: str
    infer_s: float


def verified_vulkan(lines, expected_gpu):
    text = "\n".join(lines)
    backend = bool(re.search(r"whisper_backend_init_gpu:.*using Vulkan", text, re.I))
    if not backend:
        return False
    if expected_gpu:
        # The configured filter exposes one physical device. Do not silently
        # treat e.g. Intel or a CPU fallback as NVIDIA acceleration.
        device_lines = [line for line in lines if re.search(r"ggml_vulkan:\s+\d+\s*=", line)]
        return len(device_lines) == 1 and expected_gpu.casefold() in device_lines[0].casefold()
    return True


class SttEngine:
    def __init__(self, config):
        self.config = dict(config)
        self.backend = self.config.get("backend", "vulkan")
        if self.backend not in ("vulkan", "cpu"):
            raise SttError("backend STT deve ser vulkan ou cpu.")
        self.runner = Path(self.config.get("runner") or f"native/bin/stt-runner-{self.backend}").expanduser().resolve()
        self.model = Path(self.config["model"]).expanduser().resolve()
        self.threads = int(self.config.get("threads", 2))
        self.timeout = float(self.config.get("timeout", 600))
        if self.threads < 1 or self.timeout <= 0:
            raise SttError("threads e timeout do STT devem ser positivos.")
        self._closed = threading.Event()
        self._lock = threading.Lock()
        self._request_lock = threading.Lock()
        self._proc = None
        self._stderr = deque(maxlen=100)
        self._gpu_notice = threading.Event()
        self._threads = []
        self._output_queue = None
        self.load_s = None

    def available(self):
        return self.runner.is_file() and os.access(self.runner, os.X_OK) and self.model.is_file()

    def _stdout_reader(self, proc, output):
        try:
            for line in proc.stdout:
                output.put(line)
        finally:
            output.put(None)

    def _stderr_reader(self, proc, logs, notice):
        for line in proc.stderr:
            text = line.decode("utf-8", errors="replace").strip()
            logs.append(text)
            if "whisper_backend_init_gpu:" in text and ("using Vulkan" in text or "no GPU found" in text):
                notice.set()

    def _receive(self, output=None):
        output = output if output is not None else self._output_queue
        if output is None:
            raise SttError("Motor de transcrição não iniciado.")
        try:
            line = output.get(timeout=self.timeout)
        except queue.Empty as exc:
            raise SttError("Tempo limite do Whisper atingido.") from exc
        if line is None:
            raise SttError("Motor Whisper encerrou inesperadamente.")
        try:
            return json.loads(line)
        except (ValueError, UnicodeError) as exc:
            raise SttError("Resposta inválida do motor Whisper.") from exc

    def _start(self):
        if self._closed.is_set():
            raise SttError("Motor de transcrição encerrado.")
        if not self.available():
            raise SttError("Motor/modelo STT ausente. Execute scripts/setup_stt.sh (README).")
        env = os.environ.copy()
        if self.backend == "vulkan":
            env["GGML_VK_VISIBLE_DEVICES"] = str(self.config.get("vulkan_device", "1"))
        output, logs, notice = queue.Queue(), deque(maxlen=100), threading.Event()
        with self._lock:
            if self._closed.is_set():
                raise SttError("Motor de transcrição encerrado.")
            proc = subprocess.Popen([str(self.runner), str(self.model), str(self.threads), self.backend],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, env=env)
            self._proc = proc
            self._output_queue = output
            self._stderr = logs
            self._gpu_notice = notice
            self._threads = [
                threading.Thread(target=self._stdout_reader, args=(proc, output), daemon=True),
                threading.Thread(target=self._stderr_reader, args=(proc, logs, notice), daemon=True),
            ]
            for t in self._threads:
                t.start()
        msg = self._receive(output)
        if msg.get("event") != "ready":
            raise SttError("Falha ao carregar o Whisper.")
        self.load_s = msg.get("load_s")
        if self.backend == "vulkan":
            notice.wait(timeout=3)
            expected = str(self.config.get("gpu_name", "NVIDIA GeForce 930MX"))
            if not verified_vulkan(list(logs), expected):
                raise SttError("GPU Vulkan não confirmada no log nativo. Verifique vulkan_device/gpu_name no config.toml.")
        return proc, output

    def transcribe(self, pcm, language):
        if not pcm or len(pcm) % 2 or len(pcm) > 600 * 32000:
            raise SttError("Áudio PCM inválido ou longo demais (limite 600 s).")
        lang = {"pt-BR": "pt", "pt": "pt", "en": "en"}.get(language)
        if not lang:
            raise SttError("Idioma não suportado.")
        with self._request_lock:
            if self._closed.is_set():
                raise SttError("Motor de transcrição encerrado.")
            try:
                with self._lock:
                    proc, output = self._proc, self._output_queue
                if proc is None or proc.poll() is not None:
                    self._stop_process()
                    proc, output = self._start()
                proc.stdin.write(f"{lang} 0 {len(pcm)//2}\n".encode("ascii"))
                proc.stdin.write(pcm)
                proc.stdin.flush()
                msg = self._receive(output)
                if msg.get("event") != "result" or msg.get("rc") != 0:
                    raise SttError("Falha na inferência do Whisper.")
                return SttResult(str(msg.get("text", "")).strip(), float(msg["infer_s"]))
            except Exception as exc:
                # A broken native context is not reused. The next retry reloads it.
                self._stop_process()
                if isinstance(exc, SttError):
                    raise
                raise SttError(f"Erro do motor local: {exc}") from exc

    def _stop_process(self):
        with self._lock:
            proc, self._proc = self._proc, None
            threads, self._threads = self._threads, []
            self._output_queue = None
        if proc is None:
            return
        if proc.poll() is None:
            # Kill rather than enqueue quit into a potentially blocked inference.
            # After the process exits, native allocations are reclaimed.
            try:
                proc.terminate()
                proc.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            except ProcessLookupError:
                pass
        for t in threads:
            t.join(timeout=1)
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            if stream:
                try:
                    stream.close()
                except OSError:
                    pass

    def close(self):
        self._closed.set()
        self._stop_process()
