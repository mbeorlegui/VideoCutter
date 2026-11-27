$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BinDir = Join-Path $ProjectRoot "bin"
$FfmpegExe = Join-Path $BinDir "ffmpeg.exe"
$FfprobeExe = Join-Path $BinDir "ffprobe.exe"

if ((Test-Path $FfmpegExe) -and (Test-Path $FfprobeExe)) {
    Write-Host "FFmpeg and FFprobe are already present in $BinDir"
    exit 0
}

New-Item -ItemType Directory -Force -Path $BinDir | Out-Null

$ZipUrl = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
$TempDir = Join-Path ([System.IO.Path]::GetTempPath()) ("videocutter_ffmpeg_" + [Guid]::NewGuid().ToString("N"))
$ZipPath = Join-Path $TempDir "ffmpeg.zip"

try {
    New-Item -ItemType Directory -Force -Path $TempDir | Out-Null
    Write-Host "Downloading FFmpeg essentials (Windows x64)..."
    $ProgressPreference = "SilentlyContinue"
    if (Get-Command curl.exe -ErrorAction SilentlyContinue) {
        & curl.exe -L --fail --retry 3 -o $ZipPath $ZipUrl
        if ($LASTEXITCODE -ne 0) {
            throw "curl.exe failed with exit code $LASTEXITCODE"
        }
    } else {
        Invoke-WebRequest -Uri $ZipUrl -OutFile $ZipPath -UseBasicParsing
    }

    Write-Host "Extracting ffmpeg.exe and ffprobe.exe..."
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $Zip = [System.IO.Compression.ZipFile]::OpenRead($ZipPath)
    try {
        foreach ($Entry in $Zip.Entries) {
            if ($Entry.Name -eq "ffmpeg.exe") {
                [System.IO.Compression.ZipFileExtensions]::ExtractToFile($Entry, $FfmpegExe, $true)
            } elseif ($Entry.Name -eq "ffprobe.exe") {
                [System.IO.Compression.ZipFileExtensions]::ExtractToFile($Entry, $FfprobeExe, $true)
            }
        }
    } finally {
        $Zip.Dispose()
    }

    if (-not ((Test-Path $FfmpegExe) -and (Test-Path $FfprobeExe))) {
        throw "Failed to locate ffmpeg.exe or ffprobe.exe inside archive."
    }

    Write-Host "Successfully installed ffmpeg.exe and ffprobe.exe into $BinDir"
} finally {
    if (Test-Path $TempDir) {
        Remove-Item -Recurse -Force $TempDir -ErrorAction SilentlyContinue
    }
}
