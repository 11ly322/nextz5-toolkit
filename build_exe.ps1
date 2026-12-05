# Build NextZ5-Toolkit.exe (requires Python 3.10+ and PyInstaller)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
py -3.12 -m pip install --disable-pip-version-check pyinstaller
py -3.12 tools\build_exe.py
