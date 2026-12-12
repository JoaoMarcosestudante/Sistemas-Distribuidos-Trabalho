@echo off
REM Executa os 6 experimentos (o sistema precisa estar no ar: iniciar.bat) e gera graficos + relatorio.
chcp 65001 > nul
cd /d "%~dp0"
".venv\Scripts\python.exe" experimentos\executar_experimentos.py %*
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" experimentos\gerar_graficos.py
pause
