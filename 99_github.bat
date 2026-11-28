@echo off
rem ======================================================================
rem  99_github.bat - liga esta pasta ao repositorio do GitHub e envia mudancas
rem  Repositorio: https://github.com/victortlacerda/dados-sim-pit
rem  1a vez: transforma a pasta num clone (sem apagar nada daqui).
rem  Depois: baixa o que mudou no GitHub, mostra as mudancas locais,
rem          pede uma mensagem e envia (commit + push).
rem  Requer o Git instalado: https://git-scm.com/download/win
rem ======================================================================
chcp 65001 >nul
cd /d "%~dp0"
set "REPO=https://github.com/victortlacerda/dados-sim-pit.git"
where git >nul 2>nul || ( echo [ERRO] Git nao encontrado. Instale em https://git-scm.com/download/win & goto :fim )
if not exist ".git" (
    echo === Primeira vez: ligando a pasta ao GitHub ===
    git init -b main
    git remote add origin %REPO%
    git fetch origin main
    rem reset "misto": o historico passa a ser o do GitHub e os arquivos daqui ficam intactos
    git reset origin/main
    git branch --set-upstream-to=origin/main main
)
echo.
echo === Baixando mudancas do GitHub ===
git pull --rebase --autostash origin main
echo.
echo === Mudancas locais ===
git status --short
git add -A
git diff --cached --quiet && ( echo Nada para enviar. & goto :fim )
set "MSG="
set /p "MSG=Mensagem do commit (Enter = 'Atualizacao local'): "
if "%MSG%"=="" set "MSG=Atualizacao local"
git commit -m "%MSG%"
git push origin main
:fim
pause
