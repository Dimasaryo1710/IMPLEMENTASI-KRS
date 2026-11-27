$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
python krs.py --serve @args
