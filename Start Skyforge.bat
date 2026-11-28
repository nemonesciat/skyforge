@echo off
rem Starts Skyforge and opens it in your browser at http://127.0.0.1:8781/ (keep this window open while you work).
cd /d "%~dp0"
py -3 app\server.py
if errorlevel 1 pause
