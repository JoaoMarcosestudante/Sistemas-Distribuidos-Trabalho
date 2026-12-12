@echo off
REM Encerra as janelas abertas pelo iniciar.bat
taskkill /FI "WINDOWTITLE eq Servico 1*" /T /F > nul 2> nul
taskkill /FI "WINDOWTITLE eq Servico 2*" /T /F > nul 2> nul
taskkill /FI "WINDOWTITLE eq Servico 3*" /T /F > nul 2> nul
taskkill /FI "WINDOWTITLE eq Servico 4*" /T /F > nul 2> nul
taskkill /FI "WINDOWTITLE eq Backend REST*" /T /F > nul 2> nul
taskkill /FI "WINDOWTITLE eq Frontend Web*" /T /F > nul 2> nul
echo Processos do Trabalho 2 encerrados.
