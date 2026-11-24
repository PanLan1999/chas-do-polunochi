@echo off
chcp 65001 >nul
python -X utf8 "%~dp0скрипты\rules_web.py" --open
if errorlevel 1 pause
