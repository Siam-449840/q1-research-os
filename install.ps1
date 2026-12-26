# Q1 Research OS installer for Windows (PowerShell 5.1+). Native Windows; WSL2 users can run ./install.sh instead.
#   powershell -ExecutionPolicy Bypass -File .\install.ps1            # put `rosctl` on your PATH
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 -Shortcut  # also a Desktop launcher for the Studio app
# It installs nothing else: `rosctl setup` lists optional tools with size and cost, `rosctl setup --install` installs them.
param([switch]$Shortcut)
$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path

function Say($m) { Write-Host "==> $m" -ForegroundColor Cyan }

Say "Checking Python (>= 3.9) and git"
$py = Get-Command py -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command python -ErrorAction SilentlyContinue }  # no ?? : PowerShell 5.1 has no null-coalescing
if (-not $py) { throw "Python 3.9+ is required: https://www.python.org/downloads/ (tick 'Add python.exe to PATH')" }
$pyExe = $py.Source
& $pyExe -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Python 3.9+ is required" }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "git is required: https://git-scm.com/download/win" }

$Bin = Join-Path $env:LOCALAPPDATA "q1-research-os\bin"
New-Item -ItemType Directory -Force -Path $Bin | Out-Null
Say "Writing rosctl.cmd into $Bin"
# UTF-8 without BOM, and the console told so before the line with the paths: a folder or user name may be in any language
$cmd = "@echo off`r`n@chcp 65001 >nul`r`n`"$($pyExe -replace '%', '%%')`" `"$($Here -replace '%', '%%')\bin\rosctl.py`" %*`r`n"
[IO.File]::WriteAllText((Join-Path $Bin "rosctl.cmd"), $cmd, (New-Object Text.UTF8Encoding $false))

$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if (-not ($userPath -split ";" | Where-Object { $_ -eq $Bin })) {
  [Environment]::SetEnvironmentVariable("Path", "$userPath;$Bin", "User")
  Write-Host "  added $Bin to your user PATH (open a new terminal to use it)"
}

if ($Shortcut) {
  Say "Creating the Desktop launcher for the Research Studio"
  & $pyExe "$Here\bin\rosctl.py" studio --shortcut
}
Say "Done. Next: open a new terminal and run  rosctl setup   (or double-click the Desktop launcher)"
