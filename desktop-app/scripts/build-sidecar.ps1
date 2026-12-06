<#
  Builds the Python runtime (desktop_runtime/main.py) into the Tauri sidecar binary:
    desktop-app/src-tauri/binaries/causly-analyst-runtime-<target-triple>.exe

  Run it before `npx tauri dev` / `npx tauri build`, and again whenever the Python side changes.
  Needs the repo's .venv with PyInstaller, and Rust (for the target triple).

  PyInstaller's work files go to a temp folder, not into the repo.
#>
$ErrorActionPreference = "Stop"

$repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$python = Join-Path $repo ".venv\Scripts\python.exe"
$triple = ((& rustc -vV) | Select-String -Pattern "^host: (.+)$").Matches[0].Groups[1].Value
$work = Join-Path ([IO.Path]::GetTempPath()) "causly-sidecar-build"
$binaries = Join-Path $repo "desktop-app\src-tauri\binaries"

New-Item -ItemType Directory -Force $binaries | Out-Null

Push-Location $repo
try {
  # connectors and keyring backends are imported by name at runtime (the connection
  # catalog, the OS credential store), which PyInstaller cannot see by itself.
  & $python -m PyInstaller --noconfirm --clean --onefile --name causly-analyst-runtime `
    --workpath (Join-Path $work "build") `
    --distpath (Join-Path $work "dist") `
    --specpath $work `
    --paths $repo `
    --collect-submodules connectors `
    --collect-submodules keyring.backends `
    desktop_runtime/main.py
  if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }

  $target = Join-Path $binaries "causly-analyst-runtime-$triple.exe"
  Copy-Item (Join-Path $work "dist\causly-analyst-runtime.exe") $target -Force
  Write-Host "Sidecar written to $target"
}
finally {
  Pop-Location
}
