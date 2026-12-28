# Run from Windows PowerShell or double-click install.cmd.
param(
    [ValidateSet("auto","cpu","vulkan")][string]$Backend = "auto",
    [switch]$Build,
    [switch]$Force
)
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + $env:Path
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw "Install uv first (winget install --id astral-sh.uv -e), then reopen this window. https://docs.astral.sh/uv/getting-started/installation/"
}
function Invoke-Uv {
    & uv @args
    if ($LASTEXITCODE -ne 0) { throw "uv command failed (exit $LASTEXITCODE)." }
}
Invoke-Uv python install 3.11
Invoke-Uv sync --locked --python 3.11
Invoke-Uv run --no-sync python -c 'import tkinter, sounddevice, kokoro_onnx; print(tkinter.Tcl().tk)'
$nativeArgs = @("--backend", $Backend)
if ($Build) { $nativeArgs += "--build" }
if ($Force) { $nativeArgs += "--force" }
Invoke-Uv run --no-sync python scripts/install_native.py @nativeArgs
Invoke-Uv run --no-sync python scripts/download_models.py
Write-Host "Installation finished. Open start.cmd."
