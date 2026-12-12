@echo off
REM ===========================================================================
REM  Rota Certa - Comparador de Passagens Rodoviarias (Trabalho 2) - Windows
REM  Abre os 6 processos independentes, cada um na sua janela:
REM    4 servicos REST (5001-5004) -> backend REST (8000) -> frontend (8080)
REM  Para encerrar: parar.bat (ou feche as janelas)
REM ===========================================================================
chcp 65001 > nul
cd /d "%~dp0"

set PYS=python
where python > nul 2> nul
if errorlevel 1 (
    where py > nul 2> nul
    if errorlevel 1 (
        echo ERRO: Python 3.10+ nao encontrado. Instale e marque "Add Python to PATH".
        pause
        exit /b 1
    )
    set PYS=py -3
)

if not exist ".venv\Scripts\python.exe" (
    echo Criando ambiente virtual em .venv ^(somente na primeira vez^)...
    %PYS% -m venv .venv
)
set PY="%~dp0.venv\Scripts\python.exe"
%PY% -c "import fastapi, uvicorn, httpx, sniffio" > nul 2> nul
if errorlevel 1 (
    echo Instalando dependencias ^(requirements.txt^)...
    %PY% -m pip install -q -r requirements.txt
)

echo ==============================================================
echo   Rota Certa - Comparador de Passagens Rodoviarias (Trabalho 2)
echo ==============================================================
start "Servico 1 - Viacao Maraba (5001)"  cmd /k %PY% servicos\servico_1_viacao_maraba.py
start "Servico 2 - TransBrasil (5002)"    cmd /k %PY% servicos\servico_2_transbrasil.py
start "Servico 3 - Expresso Para (5003)"  cmd /k %PY% servicos\servico_3_expresso_para.py
start "Servico 4 - Rodoviaria Sul (5004)" cmd /k %PY% servicos\servico_4_rodoviaria_sul.py
timeout /t 3 /nobreak > nul
start "Backend REST (8000)" cmd /k %PY% backend\executar.py
start "Frontend Web (8080)" cmd /k %PY% frontend\servidor.py
timeout /t 3 /nobreak > nul

echo.
echo Pronto! Abra no navegador:  http://127.0.0.1:8080
echo    API do backend (Swagger): http://127.0.0.1:8000/docs
echo Experimentos: executar_experimentos.bat     Testes: executar_testes.bat
start "" http://127.0.0.1:8080
