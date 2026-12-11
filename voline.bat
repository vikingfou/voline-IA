@echo off
rem Lancement de VOLINE : mise a jour automatique puis conversation.
cd /d "%~dp0"
python mettre_a_jour.py
python main.py
pause
