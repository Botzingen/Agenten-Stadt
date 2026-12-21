@echo off
cd /d "%~dp0"
python run.py
start "" "docs\index.html"
