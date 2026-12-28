# Interview Lab

**Practice speaking for your next job interview — in English or Brazilian Portuguese.**

Interview Lab is an open-source desktop interview simulator. An AI interviewer adapts its next question to your target role and previous answers. You respond aloud, review the local transcription and send it when ready. Sessions are saved on your own computer for later review.

[Português 🇧🇷](docs/README.pt-BR.md) · [Releases](https://github.com/peddrinn/interview-lab/releases) · [Report a problem](https://github.com/peddrinn/interview-lab/issues) · [Technical documentation](docs/ARCHITECTURE.md)

> **Beta (v0.3).** The original Vulkan workflow has been tested on a low-end Linux laptop. Windows and portable installation support are new. Hardware and driver compatibility still need community testing. Wait until the corresponding beta release and CPU assets are published before using the standard installer.

## Features

- Adaptive, one-question-at-a-time interviews using Maritaca's Sabiá-5 API.
- English and Brazilian Portuguese questions and answers; choose your voice and session duration.
- Local speech recognition with quantized Whisper.cpp and a persistent worker. Local speech synthesis with Kokoro ONNX.
- Automatic selection of an available Vulkan GPU, with CPU fallback in Auto mode. CPU and Vulkan can also be selected explicitly.
- Record with one button or **F8** inside the application. Review or edit the transcript before submitting.
- Import interview plans tailored to a job description; built-in example plans included.
- Private local JSON and Markdown session history. No recording files, Arara, or additional cloud speech service required.

## Requirements

| | Recommended for beta testing |
|---|---|
| System | Windows 10/11 x64 (native, not WSL) or modern 64-bit Linux (release build targets Ubuntu 24.04 or newer glibc-compatible systems) |
| CPU / RAM | 64-bit x86 CPU; 8 GB RAM recommended, more is helpful. CPU transcription can be slow on older systems. |
| Storage | Allow about 2 GB free for Python, dependencies, models and runtime (more for source builds) |
| Audio | Working microphone and speakers or headset; allow microphone access in system settings |
| Network | Initial downloads and interview questions require internet |
| Account | Your own [Maritaca API key](https://docs.maritaca.ai/); API usage may incur charges. Speech processing does not consume API credits. |
| GPU | Optional Vulkan-capable device and current compatible driver. No CUDA SDK needed. |
| Tool | [uv](https://docs.astral.sh/uv/getting-started/installation/) for the source-based installer |

The models and executables are downloaded on first installation. No Python installation or compiler is required for the normal **published-release** path. On Linux you may need system audio libraries; on Windows you may need the [Microsoft Visual C++ Redistributable (x64)](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist). ARM, macOS and Flatpak/Snap packaging are not part of this beta.

## Quick start

### Windows

1. On the [Releases page](https://github.com/peddrinn/interview-lab/releases), select the v0.3.0 beta and download **Source code (zip)**. Extract it to a writable folder (for example Downloads or Documents), outside Program Files.
2. Install uv once. In PowerShell or Windows Terminal:

   ```powershell
   winget install --id astral-sh.uv -e
   ```

   Close and reopen the terminal after installation. Alternatively use the official uv installation guide.
3. Open the extracted folder and double-click **install.cmd**. This runs the local setup PowerShell script and downloads Python, the application dependencies and models, plus the published CPU runner and the optional Vulkan runner if available.
4. Double-click **start.cmd**.

If you prefer PowerShell, from the extracted folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
.\start.cmd
```

The execution-policy option applies only to this process; it does not change your system policy permanently. Inspect scripts before running them. If the installer reports a missing DLL, install the x64 Visual C++ Redistributable and retry.

### Linux

Download and extract the matching source ZIP from [Releases](https://github.com/peddrinn/interview-lab/releases), or clone the tagged version if you have Git:

```bash
git clone --branch v0.3.0 https://github.com/peddrinn/interview-lab.git
cd interview-lab
```

Install uv using its [official instructions](https://docs.astral.sh/uv/getting-started/installation/) (if not already installed).

If the audio dependencies are absent, install them using your distribution:

| Distribution | Command |
|---|---|
| Ubuntu / Debian | `sudo apt install libportaudio2 espeak-ng` |
| Fedora | `sudo dnf install portaudio espeak-ng` |
| openSUSE Tumbleweed | `sudo zypper install libportaudio2 espeak-ng` |

Use the distro's Tk package if the selected Python build has no Tkinter support, or choose a supported uv-managed Python with Tk. The installer does not modify your drivers or request root privileges.

From the extracted folder:

```bash
bash install.sh
bash start.sh
```

If the Vulkan loader and a published GPU runner are available, setup installs GPU support in addition to CPU. Auto mode probes actual devices, prefers a discrete GPU and falls back to CPU if the GPU cannot be used. The actual backend is displayed after each transcription.

Source installation before the release exists, on other modern Linux systems with incompatible binaries, or for custom optimization is described in [Developer installation](docs/INSTALLATION.md).

## First interview

1. Open **Configurações** (Settings). Paste your Maritaca API key and select **Automático** (recommended), CPU or GPU Vulkan. Save.
2. Choose an interview JSON file, language, voice and duration. Try `interviews/example_en.json` or `interviews/example_pt.json` first.
3. Click **Iniciar entrevista**. Listen to the interviewer. Wait for playback to finish.
4. Click **Gravar resposta** or press and release **F8**. Speak, then click again or press F8 to finish.
5. Review the transcript. Edit it freely or type your response if the microphone/STT is unavailable. Click **Enviar resposta** to request the next question.
6. Click **Encerrar** when done. Use **Abrir sessões** to open the folder containing your JSON and Markdown files.

The application interface is currently in Portuguese; the interview itself supports English and Brazilian Portuguese.

### Prepare a custom interview

Copy [interviews/template.json](interviews/template.json) to a private folder and adapt it to a role. You can use a chatbot to prepare the JSON based on a job description, following [the schema](docs/INTERVIEW_SCHEMA.md) and [the prompt](prompts/interview_generator.md). Import the file in the app. Do not replace the tracked public examples with personal information.

## Privacy and cost

- Microphone audio is kept temporarily in RAM and transcribed on-device. Kokoro generates the interviewer's voice locally.
- The job plan, conversation history and submitted answer text are sent to Maritaca to generate questions. This is **not a fully offline app**. Do not enter confidential material.
- The API key is stored locally outside the repository in a private preferences file, not encrypted. The operating system account must be trusted. An existing environment variable or legacy `.env` is also supported. The API key is not included in session files.
- Sessions: Linux `$XDG_DATA_HOME/interview-lab/sessions/` (default `~/.local/share/interview-lab/sessions/`); Windows `%LOCALAPPDATA%\interview-lab\sessions\`. No automatic uploads or analytics.
- Models, native binaries, secrets and private interview plans are excluded from Git. If you contribute, inspect staged files before committing.

## Need help?

| Symptom | Try |
|---|---|
| Installer cannot find a release runner | Use the matching published tag and check that its CPU asset exists. Or build from source as a developer. |
| Vulkan fails / GPU option unavailable | Select CPU or Auto, check your graphics driver and run the installer again. GPU support is optional in this beta. |
| Microphone not detected | Check OS privacy permissions and default input device. Close other apps using exclusive audio access. |
| Slow recognition | Prefer Vulkan when compatible. CPU works without a GPU, but is not guaranteed to be real time. |
| API error | Check your key, balance, connection and Maritaca's service availability. |
| Missing session files | Click **Abrir sessões**; they are deliberately stored outside the Git checkout. |

See [installation and troubleshooting](docs/INSTALLATION.md) for more details.

## Feedback and contributing

This project is in beta, and real interview practice is the most valuable test. Share feedback through [GitHub Issues](https://github.com/peddrinn/interview-lab/issues/new), including OS/version, CPU/GPU, selected backend, the steps to reproduce and any non-sensitive error message. Never attach your API key, private session, interview plan or audio unless you explicitly intend to share it.

See [architecture](docs/ARCHITECTURE.md) for the design and [developer setup](docs/INSTALLATION.md) for builds and releases.

## License and credits

Interview Lab is distributed under the [MIT License](LICENSE). Speech dependencies and model weights are distributed separately under their own licenses and terms. See [whisper.cpp](https://github.com/ggml-org/whisper.cpp), [Whisper models](https://huggingface.co/ggerganov/whisper.cpp), [Kokoro ONNX](https://github.com/thewh1teagle/kokoro-onnx), [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), and [Maritaca AI](https://www.maritaca.ai/).
