@echo off
rem ======================================================================
rem  99_github.bat - sincroniza esta pasta com o GitHub
rem  Repositorio: https://github.com/victortlacerda/dados-sim-pit
rem
rem  1a vez: liga a pasta ao GitHub. Os ARQUIVOS DO PROJETO passam a ser os
rem          do GitHub (versao mais nova). Pede confirmacao antes.
rem          Bancos, logs, resultados e .venv NUNCA sao tocados (.gitignore).
rem  Depois: 1) baixa as mudancas do GitHub
rem          2) mostra o que mudou AQUI
rem          3) so envia se voce confirmar com S (padrao: N, nao envia)
rem  Requer o Git instalado: https://git-scm.com/download/win
rem ======================================================================
chcp 65001 >nul
cd /d "%~dp0"
set "REPO=https://github.com/victortlacerda/dados-sim-pit.git"
where git >nul 2>nul || ( echo [ERRO] Git nao encontrado. Instale em https://git-scm.com/download/win & goto :fim )
if exist ".git" goto :sincronizar

echo === Primeira vez: ligando a pasta ao GitHub ===
echo Os arquivos do projeto (codigo, .bat, docs) serao substituidos pela versao
echo do GitHub. Bancos, logs, resultados e .venv nao serao tocados.
set "OK="
set /p "OK=Continuar? (S/N) [N]: "
if /i not "%OK%"=="S" ( echo Cancelado. & goto :fim )
git init -b main
git remote add origin %REPO%
git fetch origin main || ( echo [ERRO] falha ao baixar do GitHub & goto :fim )
git reset --hard origin/main
git branch --set-upstream-to=origin/main main
echo [OK] Pasta ligada ao GitHub e atualizada.
goto :fim

:sincronizar
echo === 1. Baixando mudancas do GitHub ===
git fetch origin main || ( echo [ERRO] falha ao baixar do GitHub & goto :fim )
rem Caso especial: os arquivos daqui JA SAO iguais a versao mais nova do GitHub
rem (por exemplo, copiados pelo Claude). So o historico local e atualizado.
git add -A
git diff --cached --quiet origin/main && (
    git reset -q --soft origin/main
    git reset -q
    echo Pasta igual a versao mais nova do GitHub. Historico local atualizado.
    goto :fim
)
git reset -q
git pull --rebase --autostash origin main || ( echo [ERRO] conflito ao baixar. Nada foi enviado. & goto :fim )
echo.
echo === 2. Mudancas feitas AQUI (ainda nao enviadas) ===
git add -A
git diff --cached --quiet && ( echo Nenhuma. Pasta igual ao GitHub. & goto :fim )
git status --short
echo.
set "OK="
set /p "OK=3. Enviar estas mudancas para o GitHub? (S/N) [N]: "
if /i not "%OK%"=="S" (
    git reset -q
    echo Nada foi enviado. As mudancas continuam so nesta pasta.
    goto :fim
)
set "MSG="
set /p "MSG=Mensagem do envio (Enter = 'Atualizacao local'): "
if "%MSG%"=="" set "MSG=Atualizacao local"
git commit -m "%MSG%"
git push origin main
:fim
pause
