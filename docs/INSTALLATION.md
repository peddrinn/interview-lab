# Installation, troubleshooting and development

The beta release installer targets Windows and Linux x86-64. It installs the pinned uv environment and uses native worker ZIPs from the GitHub Release matching the project version. CPU and Vulkan are separate workers, so missing Vulkan drivers never prevent an installed CPU runner from working. The CPU runner is built with conservative portable x86-64 flags; for maximum speed build a host-optimized binary locally. The Vulkan job is optional, and a release can include CPU packages only. GPU compatibility is not guaranteed by CI.

## Fresh install and repair

From a matching source release, run `bash install.sh` or `install.cmd`. Existing valid model files and runners are reused. First-run downloads require working internet access. Installer steps are repeatable. Select CPU to avoid GPU probing when needed:

```bash
bash install.sh --backend cpu
```

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Backend cpu
```

To replace an existing native worker intentionally, add `--force` (Linux) or `-Force` (PowerShell). Close the app first. A missing release asset is not evidence of a local driver problem; check the corresponding Release. Automatic Vulkan downloads are optional and fail without preventing CPU setup. For GPU-only installation, use the explicit Vulkan backend; prefer Auto to keep an installed CPU fallback.

The installer checks Python/Tk/PortAudio imports. If tkinter cannot import, use a Python 3.11/3.12 installation containing Tcl/Tk. On Windows allow desktop apps to access the microphone and install the VC++ x64 runtime if required by Python/ONNX Runtime. On Linux verify the desktop audio server, PortAudio and eSpeak packages. Device listing:

```bash
uv run python -c "import sounddevice as sd; print(sd.query_devices())"
```

Set `device` in `config.toml [stt]` to the default empty string, or the index/name for the correct input. For independent local testing, record a PCM16 mono 16 kHz WAV; this command does not call Maritaca:

```bash
uv run python scripts/check_stt.py sample.wav --language pt
```

## Native source build (developer)

Required: Git, CMake 3.20+, C++17 toolchain. For Windows use Visual Studio Build Tools 2022 or newer with Desktop development with C++, MSVC and CMake (run from Developer PowerShell if needed). For Linux install a C++ compiler and build tools. Examples for openSUSE: `sudo zypper install git cmake gcc-c++ make`; for Ubuntu: `sudo apt install git cmake build-essential`. Vulkan build additionally requires a compatible Vulkan SDK, glslc and SPIRV-Headers CMake package. On openSUSE: `vulkan-devel shaderc spirv-headers vulkan-tools`; on other distros names/SDK versions differ. On Windows install the [LunarG Vulkan SDK](https://vulkan.lunarg.com/sdk/home) and SPIRV-Headers CMake package.

Use a fresh checkout without release assets, or add --force to replace them:

```bash
bash install.sh --backend cpu --build
# Optional Vulkan (after installing SDK/development dependencies):
bash install.sh --backend vulkan --build
```

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Backend cpu -Build
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Backend vulkan -Build
```

`scripts/build_native.py` uses CMake FetchContent to build the pinned whisper.cpp commit c331e9ca30b539cb5104150cabd654b6d6cd011c. Builds are under ignored `.stt-build/`. Native development builds can use host instruction optimizations (do not distribute them as portable packages):

```bash
uv run python scripts/build_native.py --backend cpu --native-cpu --jobs 2
```

If the SDK lacks SPIRV-Headers CMake config, build/install the Khronos package into a private prefix and set CMAKE_PREFIX_PATH to that prefix for the build. CI uses SDK 1.4.341.1 and SPIRV-Headers tag vulkan-sdk-1.4.341.0. Older SDKs may fail to compile this pinned Whisper revision.

## Upgrade a v0.2 benchmark installation (Pedro's workflow)

Keep the existing models, uv environment, .env and sessions. After applying v0.3 changes:

```bash
uv sync --locked
# Rebuild only the small worker, against the already-tested build:
bash scripts/setup_stt.sh "/run/media/pedro/Dados/Projetos/stt-bench"
uv run interview-lab
```

This reuses the old shared libraries and model symlinks; no extra compile of Whisper required. Auto mode now enumerates GPUs via the new worker. If desired, pin your previously tested physical index using `vulkan_device = "1"` and `gpu_name = "NVIDIA GeForce 930MX"` in your local config, then select Vulkan in Settings. Do not commit personal hardware overrides. To add a CPU fallback, install the released CPU worker with `uv run python scripts/install_native.py --backend cpu` after publication or build locally.

The old native runner lacks the new probe and may not be detected in Auto; rebuild just the worker with the command above. Legacy `.env` remains functional; changes in Settings are stored privately. The environment variable has highest priority, followed by Settings and then the legacy .env. Linux session location is unchanged.

## Advanced STT configuration

| Field | Default | Explanation |
|---|---|---|
| backend | auto | UI choice in private preferences overrides TOML |
| model | models/ggml-small-q5_1.bin | Multilingual quantized Whisper weights |
| vulkan_device | auto | Auto enumerates actual GGML Vulkan devices. A numeric string activates explicit legacy physical filtering (GGML_VK_VISIBLE_DEVICES). |
| gpu_name | empty | Optional case-insensitive match to GPU description; explicit physical selection validates expected name |
| threads | 2 | Number of Whisper CPU threads; tune after observing performance |
| timeout | 600 | Native timeout per request, seconds |
| max_record_seconds | 300 | One response buffer limit in seconds (1–600) |
| device | empty | Default microphone; supply sounddevice index/name if needed |
| runner | optional | Advanced custom runner for explicit CPU/Vulkan modes |

Auto mode probes only an installed Vulkan runner, selects a dedicated GPU when available, otherwise an integrated GPU, and prioritizes usable memory between same-type devices. A GPU may still fail during real inference. Auto retries once with an installed CPU runner and indicates the backend. Explicit GPU mode never silently falls back.

## Maintainer release checklist

1. Change the application version in pyproject.toml and uv.lock together.
2. Run tests, inspect diffs, commit, push and wait for the main CI checks to pass.
3. Push a matching tag (e.g. `git tag v0.3.0; git push origin v0.3.0`). `.github/workflows/release.yml` builds on Ubuntu 24.04 and Windows 2022, requires the two CPU workers to pass a real native PCM/model smoke test, packages licenses and SHA-256 files, and publishes a prerelease. Vulkan attempts are optional because the SDK build may fail on CI; inspect their logs before promising GPU assets.
4. Check both CPU ZIPs and their SHA-256 assets are present under Releases; optional Vulkan ZIPs may also appear. Try a clean Windows installation and clean Linux install before recommending broadly. Share the source ZIP of this tag (not the current main ZIP if its project version differs from the released binaries). Release runners are not committed to Git. No API key is needed to build or test the native worker.

If publishing is blocked, inspect Actions permissions and errors; do not bypass failed CPU tests. The workflow builds/publishes on your repository only after a tag is pushed.

## Test

```bash
uv sync --locked
uv run python -m unittest discover -s tests -v
```

CI performs unit tests and a separate real CPU runner smoke test on release tags. Unit tests use simulated inference and no microphone, API or paid credentials.
