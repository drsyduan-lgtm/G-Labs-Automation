# Cài story-studio + giọng Việt offline trên Windows. Chạy lại nhiều lần được.
param([string]$ThuMuc = (Join-Path ([Environment]::GetFolderPath('UserProfile')) 'StoryStudio'))
$ErrorActionPreference = 'Stop'
$commit = '8bc25dd'
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Chưa có Git. Cài tại https://git-scm.com rồi chạy lại.' }

New-Item -ItemType Directory -Force -Path $ThuMuc, (Join-Path $ThuMuc 'du_an') | Out-Null
if ($PSScriptRoot -ne $ThuMuc) { Copy-Item (Join-Path $PSScriptRoot '*.py'), (Join-Path $PSScriptRoot 'lam-video.*') $ThuMuc -Force }

$skills = Join-Path ([Environment]::GetFolderPath('UserProfile')) '.claude\skills'
$skill = Join-Path $skills 'story-studio'
if (-not (Test-Path -LiteralPath $skill)) {
    New-Item -ItemType Directory -Force -Path $skills | Out-Null
    git clone https://github.com/konlu/story-studio.git $skill
    if ($LASTEXITCODE) { throw 'Không tải được story-studio.' }
    git -C $skill checkout --quiet $commit
    if ($LASTEXITCODE) { throw 'Không chuyển được về bản đã kiểm tra.' }
}

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $skill 'scripts\bootstrap.ps1') -Action install -Features 'draft,asr,images,tts'
if ($LASTEXITCODE) { throw 'Cài thư viện chưa xong, xem thông báo phía trên.' }

$python = (Get-Content -LiteralPath (Join-Path $env:LOCALAPPDATA 'story-studio\runtime.json') -Raw -Encoding UTF8 | ConvertFrom-Json).python
$venv = Join-Path $ThuMuc 'venv'
if (-not (Test-Path -LiteralPath $venv)) { & $python -m venv $venv }
& (Join-Path $venv 'Scripts\python.exe') -m pip install --quiet 'sherpa-onnx==1.12.40' 'numpy<3'
if ($LASTEXITCODE) { throw 'Cài giọng Việt chưa xong.' }
Write-Host "Xong. Thư mục làm việc: $ThuMuc" -ForegroundColor Green
