@echo off
setlocal
title Cai Claude Animation Skills
set "SELF=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=[IO.File]::ReadAllText($env:SELF); $m='#PS'+'START'; & ([ScriptBlock]::Create($t.Substring($t.IndexOf($m))))"
echo.
pause
exit /b
#PSSTART
$ErrorActionPreference = 'Stop'
function Say($m) { Write-Host "`n== $m" -ForegroundColor Cyan }
function Refresh-Path {
  $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
}
function Has($c) { [bool](Get-Command $c -ErrorAction SilentlyContinue) }
function Find-Python {
  # the Microsoft Store stub prints no version, so it is skipped
  $old = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
  try {
    foreach ($c in 'py', 'python') {
      if (Has $c) {
        $v = (& $c -c 'import sys;print(sys.version_info[0]*100+sys.version_info[1])' 2>$null | Out-String).Trim()
        if ($v -match '^\d+$' -and [int]$v -ge 309) { return $c }
      }
    }
  } finally { $ErrorActionPreference = $old }
  return $null
}
function Winget-Install($id) {
  if (-not (Has 'winget')) { throw "Thieu winget. Hay cai 'App Installer' tu Microsoft Store roi chay lai file nay." }
  Say "Dang cai $id"
  winget install --id $id -e --accept-source-agreements --accept-package-agreements
  Refresh-Path
}
try {
  $root = Join-Path $HOME 'claude-animation-skills'
  $dest = Join-Path $HOME '.claude\skills'
  Refresh-Path

  Say '1/4 Kiem tra Git, Node.js, Python'
  if (-not (Has 'git'))  { Winget-Install 'Git.Git' }
  if (-not (Has 'node')) { Winget-Install 'OpenJS.NodeJS.LTS' }
  if (-not (Find-Python)) { Winget-Install 'Python.Python.3.12' }
  $py = Find-Python
  if (-not (Has 'git') -or -not (Has 'node') -or -not $py) { throw 'Vua cai xong cong cu nhung Windows chua nhan. Dong cua so nay roi chay lai file.' }

  Say "2/4 Tai bo skill ve $root"
  if (Test-Path (Join-Path $root 'kit\setup.ps1')) { Write-Host 'Thu muc da co, dung lai.' }
  elseif (Test-Path $root) { throw "$root da ton tai nhung khong phai bo skill nay. Hay doi ten thu muc do roi chay lai." }
  else {
    git clone --depth 1 https://github.com/artemnovitckii/claude-animation-skills.git $root
    if ($LASTEXITCODE -ne 0) { throw 'Tai ve that bai. Kiem tra mang.' }
  }

  Say '3/4 Cai thu vien'
  powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root 'kit\setup.ps1')
  if ($LASTEXITCODE -ne 0) { throw 'Buoc cai thu vien bi loi, xem thong bao phia tren.' }
  Refresh-Path
  foreach ($f in 'kit\vendor\gsap.min.js', 'kit\node_modules\three', 'kit\node_modules\playwright') {
    if (-not (Test-Path (Join-Path $root $f))) { throw "Thieu $f, buoc cai thu vien chua xong. Chay lai file nay." }
  }
  npx --yes hyperframes@0.8.34 telemetry disable

  New-Item -ItemType Directory -Force $dest | Out-Null
  foreach ($d in Get-ChildItem (Join-Path $root 'skills') -Directory) {
    $link = Join-Path $dest $d.Name
    if (Test-Path $link) { Write-Host "da co  /$($d.Name)" }
    else { New-Item -ItemType Junction -Path $link -Target $d.FullName | Out-Null; Write-Host "da noi /$($d.Name)" }
  }

  Say '4/4 Lam thu mot video'
  $test = Join-Path $root 'test'
  New-Item -ItemType Directory -Force $test | Out-Null
  $spec = Join-Path $test 'thu.json'
  '{"label":"Test","values":[1,2,4,9,24,60,100],"labels":["1","2","3","4","5","6","7"],"final":100000}' | Set-Content -Encoding Ascii $spec
  $env:PYTHONUTF8 = '1'
  & $py (Join-Path $dest 'graph\build.py') $spec
  $mp4 = Join-Path $test 'thu.mp4'
  if (-not (Test-Path $mp4)) { throw 'Da cai xong nhung lam thu video bi loi, xem thong bao phia tren.' }
  Write-Host "`nXONG. Video thu: $mp4" -ForegroundColor Green
  Write-Host 'Mo Claude Code tren may nay, tao phien moi roi go /graph hoac /anthropic' -ForegroundColor Green
  if ($env:OS -eq 'Windows_NT') { Start-Process $mp4 }
} catch {
  Write-Host "`nLOI: $($_.Exception.Message)" -ForegroundColor Red
  Write-Host 'Chup man hinh cua so nay gui cho Claude.' -ForegroundColor Yellow
}
