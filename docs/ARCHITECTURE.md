# Architecture

Interview Lab is a source-distributed desktop beta. It uses Python 3.11/3.12, Tkinter, SoundDevice, Kokoro ONNX, a native local Whisper.cpp subprocess, and Maritaca's chat API.

## Interview loop

Maritaca (API) → question → Kokoro ONNX (CPU) → playback completes → PCM16 mono microphone capture in RAM → user ends capture → Whisper.cpp → editable text → explicit submission → next question.

Tkinter manages state, input and time. STT, TTS and remote API requests run in background threads and return events through a queue with session-generation identifiers. Recording and audio playback do not overlap. There is no continuous streaming, automatic submission, cloud speech processing or audio storage.

## Native runtime

`native/stt_runner.cpp` uses Whisper's C API. The worker loads the model once per interview on demand and receives a text header followed by PCM bytes. It emits line-delimited JSON results; native logs stay on stderr. The Windows runner uses binary-mode stdin/stdout to prevent byte translation and UTF-8 paths. Terminating the interview destroys the worker and releases resources.

Separate CPU/Vulkan builds use the same C++ source and pinned upstream commit. `native/CMakeLists.txt` supports portable static builds with conservative CPU flags, or local builds with native optimizations. The older Linux benchmark integration can compile just the worker against an existing shared whisper/ggml build. No executable/model is tracked in Git.

STT defaults to Auto. It probes installed Vulkan runners for supported GGML device ordinals (avoiding assumptions about physical GPU order), prefers discrete GPUs, and verifies the selected backend in native logs. Auto falls back to the installed CPU worker on Vulkan failure, preserving the response in RAM; the actual backend is shown with the transcript. Explicit GPU mode rejects fallback. CPU and GPU use multilingual Small Q5_1 by default, full audio context, greedy best_of=1, explicit language and no text context from previous answers.

In the original i5-7200U + 930MX 2 GiB benchmark, full-answer Small resident processing averaged 10.36 s with WER 14.72% on two samples. Reduced-context 10 s windowing had 1.49 s simulated tail latency but WER 33.72%. We therefore did not implement streaming/reduced context. These figures are specific to those samples/hardware and do not establish portable beta performance.

## Configuration and storage

Tracked config.toml contains defaults and paths. The Settings dialog writes per-user preferences (including API key, not encrypted) outside the repository. Credential precedence: process environment → private preferences → legacy .env. Linux uses XDG data home, Windows LocalAppData. JSON/Markdown session snapshots are saved after each turn; old Linux sessions keep the same location. On POSIX private files are written with mode 0600, folders with 0700; Windows uses the user's inherited directory access controls. The full submitted text history and job plan are sent to Maritaca for question generation. No additional remote service, analytics, or recording persistence is used.

## Distribution

The shell and PowerShell installers use uv's locked environment; the first setup downloads Kokoro weights and Whisper Small Q5_1 from their upstream locations. The app's own versioned CPU/Vulkan worker assets ship with licenses and SHA-256 checksums. The tag-triggered GitHub Actions workflow builds Windows and Linux CPU packages, tests each with a real model and two PCM requests, attempts GPU builds, and publishes a beta release only if both CPU packages exist. GPU compatibility remains a real-hardware test. See [installation](INSTALLATION.md).
