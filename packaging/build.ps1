$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

Write-Host "1/3 Ensuring FFmpeg & FFprobe are available..."
& powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "fetch_ffmpeg.ps1")

Write-Host "2/3 Building standalone VideoCutter.exe with PyInstaller..."
& uv run pyinstaller --noconfirm --clean (Join-Path $PSScriptRoot "videocutter.spec")
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

$DistExe = Join-Path $ProjectRoot "dist\VideoCutter.exe"
$RootExe = Join-Path $ProjectRoot "VideoCutter.exe"
if (Test-Path $DistExe) {
    Copy-Item -Path $DistExe -Destination $RootExe -Force
    Write-Host "Standalone executable ready at: $RootExe"
} else {
    throw "Expected executable not found at $DistExe"
}

Write-Host "3/3 Looking for Inno Setup Compiler (ISCC.exe)..."
$IsccCandidates = @(
    (Get-Command iscc -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { $_ -and (Test-Path $_) }

if ($IsccCandidates.Count -gt 0) {
    $Iscc = $IsccCandidates[0]
    Write-Host "Building Windows installer with $Iscc..."
    & $Iscc (Join-Path $PSScriptRoot "installer.iss")
    if ($LASTEXITCODE -ne 0) {
        throw "Inno Setup compilation failed."
    }
    Write-Host "Installer created in: $PSScriptRoot\output\"
} else {
    Write-Warning "Inno Setup 6 (ISCC.exe) is not installed. Portable build succeeded; install Inno Setup 6 (e.g. 'winget install JRSoftware.InnoSetup') to generate VideoCutter-Setup.exe."
}
