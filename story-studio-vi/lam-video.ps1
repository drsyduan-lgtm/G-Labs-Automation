# Tạo ảnh qua G-Labs, cho soát, rồi ghép thành MP4 cho mọi tập trong du_an.
param([ValidateSet('openai', 'flow')][string]$Engine = 'openai', [switch]$JianYing)
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$python = (Get-Content -LiteralPath (Join-Path $env:LOCALAPPDATA 'story-studio\runtime.json') -Raw -Encoding UTF8 | ConvertFrom-Json).python
$tap = @(Get-ChildItem (Join-Path $PSScriptRoot 'du_an') -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'STORYBOARD.json') })
if (-not $tap) { throw 'Không thấy tập nào trong du_an.' }
$style = Join-Path ([Environment]::GetFolderPath('UserProfile')) '.claude\skills\story-studio\modules\history-image\assets\body-style-references\historical-comic'
if (-not $env:GLABS_API_KEY) {
    $kin = Read-Host 'Dán API key ở tab Webhook của G-Labs' -AsSecureString
    $env:GLABS_API_KEY = [Net.NetworkCredential]::new('', $kin).Password
}
& $python (Join-Path $PSScriptRoot 'tao_anh.py') @($tap.FullName) --engine $Engine --tham-chieu $style
if ($LASTEXITCODE) { throw 'Chưa đủ ảnh. Chạy lại để làm tiếp phần thiếu.' }
foreach ($t in $tap) {
    & $python (Join-Path $PSScriptRoot 'ghep_video.py') $t.FullName --bang
    if ($LASTEXITCODE) { throw "Lỗi ở $($t.Name)" }
    Get-ChildItem (Join-Path $t.FullName 'edit') -Recurse -Filter soat_anh.html | Sort-Object LastWriteTime | Select-Object -Last 1 | Invoke-Item
}
Write-Host 'Xem các bảng ảnh vừa mở. Ảnh nào sai thì xóa trong thư mục anh của tập đó rồi chạy lại file này.' -ForegroundColor Yellow
if ((Read-Host 'Ảnh đã ổn, ghép video? (c/k)') -ne 'c') { exit }
$them = @(); if ($JianYing) { $them = @('--jianying') }
foreach ($t in $tap) {
    & $python (Join-Path $PSScriptRoot 'ghep_video.py') $t.FullName @them
    if ($LASTEXITCODE) { throw "Lỗi ghép $($t.Name)" }
}
Write-Host 'Xong. Video nằm trong du_an\<tập>\edit\.' -ForegroundColor Green
