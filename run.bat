@echo off
cd /d "%~dp0"
(py -3 tools\servir.py %* || python tools\servir.py %*)
