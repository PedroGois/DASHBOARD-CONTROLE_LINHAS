# Registra a tarefa agendada DIÁRIA às 16:00 para o pipeline do Controle de Linhas.
$ErrorActionPreference = 'Stop'

$NomeTarefa = 'Telefonia - Pipeline Diario 16h'
$TarefasAntigas = @(
    'Telefonia - Copiar Dados de Origem',
    'Telefonia - Atualizar Dashboard',
    'Telefonia - Atualizacao Completa'
)

$Projeto = Split-Path $PSScriptRoot -Parent
# Resolve o executável real do Python 3.14 (aliases do WindowsApps falham
# em tarefas agendadas).
$Python = (& py -3.14 -c 'import sys; print(sys.executable)').Trim()
if (-not $Python -or -not (Test-Path $Python)) { throw 'Python 3.14 nao encontrado.' }

$Acao = New-ScheduledTaskAction -Execute $Python `
    -Argument 'src\pipeline.py' `
    -WorkingDirectory $Projeto
$Gatilho = New-ScheduledTaskTrigger -Daily -At 16:00
$Configuracoes = New-ScheduledTaskSettingsSet -StartWhenAvailable `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew
$Principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive

foreach ($Tarefa in $TarefasAntigas) {
    Unregister-ScheduledTask -TaskName $Tarefa -Confirm:$false -ErrorAction SilentlyContinue
}

# Preflight: credenciais do SIGO precisam estar completas para execucao autônoma.
if (-not (Test-Path (Join-Path $Projeto 'config\.env'))) {
    throw "config\.env nao encontrado. Preencha SIGO_DOCUMENT e SIGO_PASSWORD antes de agendar."
}
$ConteudoEnv = Get-Content (Join-Path $Projeto 'config\.env') -Raw
if ($ConteudoEnv -notmatch 'SIGO_DOCUMENT' -or $ConteudoEnv -notmatch 'SIGO_PASSWORD') {
    throw "config\.env sem SIGO_DOCUMENT/SIGO_PASSWORD. A execucao agendada falharia."
}

Register-ScheduledTask -TaskName $NomeTarefa -Action $Acao -Trigger $Gatilho `
    -Settings $Configuracoes -Principal $Principal `
    -Description 'Pipeline do Controle de Linhas: copia origens, cruza com SIGO, gera dashboard self-contained e separa VERIFICAR. Diario as 16:00.' `
    -Force | Out-Null

Write-Host "Tarefa '$NomeTarefa' criada: execucao diaria as 16:00."
