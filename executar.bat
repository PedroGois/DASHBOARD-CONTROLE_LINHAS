@echo off
rem Execucao manual/contingencia do pipeline completo (headless).
rem O fluxo oficial e a tarefa agendada diaria as 16:00 (scripts\instalar_agendamento.ps1).
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
py -3.14 "src\pipeline.py" %*
if errorlevel 1 (
    echo.
    echo Pipeline terminou com erro. Consulte data\saidas\LOGS\pipeline.log
    pause
)
endlocal
