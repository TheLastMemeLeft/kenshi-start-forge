@echo off
cd /d "%~dp0"
start "" pythonw -I app.py || python -I app.py
