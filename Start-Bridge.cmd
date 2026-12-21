@echo off
cd /d "%~dp0"
start "" "http://127.0.0.1:38491/"
py -3 -m http.server 38491 --bind 127.0.0.1 --directory bridge
pause
