#!/usr/bin/env bash
# Reuse the existing STT laboratory (including its shared libraries).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [[ $# -lt 1 || $# -gt 2 ]]; then
  echo "Uso: bash scripts/setup_stt.sh /caminho/stt-bench [vulkan|cpu]" >&2
  exit 2
fi
LAB="$(cd "$1" && pwd)"
BACKEND="${2:-vulkan}"
[[ "$BACKEND" == vulkan || "$BACKEND" == cpu ]] || { echo "Backend inválido" >&2; exit 2; }
BUILD="$LAB/build-$BACKEND"
SRC="$LAB/whisper.cpp"
[[ -f "$SRC/include/whisper.h" && -d "$BUILD" ]] || {
  echo "Não encontrei whisper.cpp ou build-$BACKEND no laboratório $LAB." >&2; exit 2;
}
# Refuse compiling against the wrong backend directory.
if [[ "$BACKEND" == vulkan ]] && ! grep -q '^GGML_VULKAN:BOOL=ON$' "$BUILD/CMakeCache.txt"; then
  echo "build-vulkan não foi configurado com GGML_VULKAN=ON." >&2; exit 2
fi
LIB="$(find -L "$BUILD" -type f -name libwhisper.so -print -quit)"
[[ -n "$LIB" ]] || {
  echo "libwhisper.so não encontrada; compile o laboratório com BUILD_SHARED_LIBS=ON." >&2; exit 2;
}
GGML="$(find -L "$BUILD" -type f -name libggml.so -print -quit)"
BASE="$(find -L "$BUILD" -type f -name libggml-base.so -print -quit)"
[[ -n "$GGML" && -n "$BASE" ]] || { echo "libggml.so/libggml-base.so ausentes." >&2; exit 2; }
mkdir -p "$ROOT/native/bin" "$ROOT/models"
args=()
while IFS= read -r dir; do
  args+=("-Wl,-rpath,$dir" "-Wl,-rpath-link,$dir")
done < <(find "$BUILD" -name '*.so*' -printf '%h\n' | sort -u)
# Build atomically so a failure does not destroy an existing working runner.
BIN="$ROOT/native/bin/stt-runner-$BACKEND"
TMP="$(mktemp "$ROOT/native/bin/.stt-runner-XXXXXX")"
trap 'rm -f "$TMP"' EXIT
"${CXX:-g++}" -O2 -std=c++17 -I"$SRC/include" -I"$SRC/ggml/include" \
  "$ROOT/native/stt_runner.cpp" "$LIB" "$GGML" "$BASE" "${args[@]}" -pthread -o "$TMP"
chmod +x "$TMP"
if ldd "$TMP" | grep -q 'not found'; then
  ldd "$TMP" >&2; echo "Há bibliotecas compartilhadas ausentes." >&2; exit 3
fi
mv -f "$TMP" "$BIN"
# Reuse the existing model(s) without duplicating GBs. Never overwrite files.
shopt -s nullglob
for model in "$LAB"/models/ggml-*.bin; do
  [[ -f "$model" ]] || continue
  dest="$ROOT/models/$(basename "$model")"
  if [[ ! -e "$dest" && ! -L "$dest" ]]; then ln -s "$model" "$dest"; fi
done
echo "STT configurado: $BIN"
echo "Modelos disponíveis:"; find "$ROOT/models" -maxdepth 1 -name 'ggml-*.bin' -print
if [[ ! -f "$ROOT/models/ggml-small-q5_1.bin" ]]; then
  echo "Atenção: modelo padrão ausente. Copie ou vincule ggml-small-q5_1.bin em models/." >&2
fi
