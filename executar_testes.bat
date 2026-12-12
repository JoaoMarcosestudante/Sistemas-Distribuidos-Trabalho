@echo off
REM Executa os testes automatizados (sobem uma copia do sistema em portas de teste).
chcp 65001 > nul
cd /d "%~dp0"
".venv\Scripts\python.exe" -m pytest -v %*
pause
