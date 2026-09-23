@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "LOG_DIR=data\saidas\LOGS"
set "LOG_FILE=%LOG_DIR%\atualizacao_dashboard.log"

if /I "%~1"=="--agendado" goto atualizar

:menu
cls
echo ======================================================
echo              CONTROLE DE LINHAS
echo ======================================================
echo  ATUALIZACAO
echo  1 - Atualizar dados e dashboard
echo  2 - Copiar planilhas corporativas para a base local
echo  3 - Baixar base do SIGO
echo  4 - Comparar telefonia com o SIGO
echo  5 - Atualizar somente o dashboard
echo.
echo  RELATORIOS E OPERACAO
echo  6 - Separar linhas VERIFICAR por centro de custo
echo  7 - Gerar rascunhos de e-mail (EML)
echo  8 - Gerar rascunhos no Outlook
echo  9 - Executar fluxo completo (atualizar, separar e e-mails)
echo  A - Exportar base atualizada para a planilha original
echo.
echo  CONSULTA E CONFIGURACAO
echo  B - Abrir dashboard
echo  C - Abrir pasta de resultados
echo  D - Abrir log da ultima atualizacao
echo  E - Configurar atualizacao automatica
echo.
echo  0 - Sair
choice /c 123456789ABCDE0 /n /m "Escolha uma opcao: "
if errorlevel 15 goto sair
if errorlevel 14 goto agendar
if errorlevel 13 goto abrir_log
if errorlevel 12 goto abrir_resultados
if errorlevel 11 goto abrir_dashboard
if errorlevel 10 goto exportar
if errorlevel 9 goto completo
if errorlevel 8 goto emails_outlook
if errorlevel 7 goto emails_eml
if errorlevel 6 goto separar
if errorlevel 5 goto dashboard
if errorlevel 4 goto comparar
if errorlevel 3 goto baixar_sigo
if errorlevel 2 goto copiar
if errorlevel 1 goto atualizar_interativo

:atualizar_interativo
call :atualizar
pause
goto menu

:atualizar
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"
echo [%date% %time%] Inicio da atualizacao>> "%LOG_FILE%"
call :copiar_log || goto falhou
call :baixar_sigo_log || goto falhou
call :comparar_log || goto falhou
call :dashboard_log || goto falhou
echo [%date% %time%] Concluido com sucesso>> "%LOG_FILE%"
echo Atualizacao concluida. Dashboard: "dashboard\index.html"
exit /b 0

:copiar
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\copiar_dados.ps1"
call :pausar_e_menu

:copiar_log
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\copiar_dados.ps1" >> "%LOG_FILE%" 2>&1
exit /b %errorlevel%

:baixar_sigo
python "src\baixar_base_sigo.py"
call :pausar_e_menu

:baixar_sigo_log
python "src\baixar_base_sigo.py" >> "%LOG_FILE%" 2>&1
exit /b %errorlevel%

:comparar
python "src\comparar_telefonia_sigo.py"
call :pausar_e_menu

:comparar_log
python "src\comparar_telefonia_sigo.py" >> "%LOG_FILE%" 2>&1
exit /b %errorlevel%

:dashboard
python "src\gerar_dashboard.py"
call :pausar_e_menu

:dashboard_log
python "src\gerar_dashboard.py" >> "%LOG_FILE%" 2>&1
exit /b %errorlevel%

:exportar
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\exportar_base_original.ps1"
call :pausar_e_menu

:separar
python "src\separar_por_centro_custo.py"
call :pausar_e_menu

:emails_eml
call :solicitar_prazo
if errorlevel 1 goto menu
call :solicitar_operadora
call :gerar_emails eml
call :pausar_e_menu

:emails_outlook
call :solicitar_prazo
if errorlevel 1 goto menu
call :solicitar_operadora
call :gerar_emails outlook
call :pausar_e_menu

:solicitar_prazo
set "PRAZO="
set /p PRAZO="Prazo para resposta (DD/MM/AAAA; vazio cancela): "
if "%PRAZO%"=="" exit /b 1
exit /b 0

:solicitar_operadora
set "FILTRO_EMPRESA="
choice /c ATV /n /m "Operadora: [A]mbas, [T]IM ou [V]IVO? "
if errorlevel 3 (
    set "FILTRO_EMPRESA= --empresa VIVO"
) else if errorlevel 2 (
    set "FILTRO_EMPRESA= --empresa TIM"
)
exit /b 0

:gerar_emails
python "src\gerar_cobrancas.py" --telefonia "data\saidas\telefonia-neo.xlsx" --contatos "data\entrada\CONTATO CDC.xlsx" --saida "data\saidas\COBRANCA E-MAILS" --modo %~1 --prazo "%PRAZO%"%FILTRO_EMPRESA%
exit /b %errorlevel%

:completo
call :atualizar
if errorlevel 1 goto erro_menu
python "src\separar_por_centro_custo.py"
if errorlevel 1 goto erro_menu
call :emails_eml
goto menu

:abrir_dashboard
start "" "dashboard\index.html"
goto menu

:abrir_resultados
if not exist "data\saidas" mkdir "data\saidas"
start "" "data\saidas"
goto menu

:abrir_log
if exist "%LOG_FILE%" start "" notepad.exe "%LOG_FILE%"
if not exist "%LOG_FILE%" echo Nenhum log de atualizacao foi encontrado ainda.
if not exist "%LOG_FILE%" pause
goto menu

:agendar
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\agendar_atualizacao.ps1"
call :pausar_e_menu

:falhou
echo [%date% %time%] ERRO na etapa anterior>> "%LOG_FILE%"
echo Atualizacao interrompida. Consulte "%LOG_FILE%".
exit /b 1

:erro_menu
echo Operacao interrompida por um erro.
pause
goto menu

:pausar_e_menu
pause
goto menu

:sair
endlocal
exit /b 0
