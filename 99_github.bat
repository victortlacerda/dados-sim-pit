@echo off
rem ======================================================================
rem  99_github.bat - sincroniza esta pasta com o GitHub
rem  Repositorio: https://github.com/victortlacerda/dados-sim-pit
rem
rem  1a vez: liga a pasta ao GitHub (pede confirmacao).
rem  Depois:  baixa o GitHub, MOSTRA em que a pasta difere dele e pergunta:
rem    [A] Atualizar do GitHub (padrao): os arquivos do projeto (codigo, .bat,
rem        docs, figs) ficam iguais aos do GitHub. Use quando o Claude atualizou
rem        o projeto. Bancos, resultados, logs e .venv NAO sao tocados.
rem    [E] Enviar as mudancas feitas aqui para o GitHub (junta com o GitHub;
rem        em figuras .png a versao do GitHub prevalece; outro conflito
rem        desfaz tudo e nada e enviado).
rem    [C] Cancelar.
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
git config user.name >nul 2>nul || git config user.name "victortlacerda"
git config user.email >nul 2>nul || git config user.email "victortlacerda@users.noreply.github.com"
echo === 1. Baixando o GitHub ===
git fetch -q origin main || ( echo [ERRO] falha ao baixar do GitHub & goto :fim )
git rebase --abort >nul 2>nul
echo.
echo === 2. Em que esta pasta difere do GitHub ===
git add -A >nul 2>nul
git diff --cached --quiet origin/main && (
    git reset -q
    git reset -q --soft origin/main
    git reset -q
    echo Nenhuma diferenca. Pasta igual a versao mais nova do GitHub.
    goto :fim
)
git diff --cached --stat origin/main
git reset -q
echo.
echo  [A] Atualizar do GitHub - os arquivos acima ficam iguais aos do GitHub (padrao)
echo  [E] Enviar as mudancas daqui para o GitHub
echo  [C] Cancelar
set "OP="
set /p "OP=Escolha A, E ou C [Enter = A]: "
if "%OP%"=="" set "OP=A"
if /i "%OP%"=="A" goto :atualizar
if /i "%OP%"=="E" goto :enviar
echo Cancelado. Nada mudou.
goto :fim

:atualizar
git reset -q --hard origin/main || ( echo [ERRO] falha ao atualizar & goto :fim )
echo [OK] Pasta atualizada com o GitHub. Bancos, resultados e logs intactos.
goto :fim

:enviar
set "TEMP_COMMIT="
git add -A
git diff --cached --quiet HEAD || (
    git commit -q -m "alteracoes locais"
    set "TEMP_COMMIT=1"
)
git rebase -q origin/main >nul 2>nul
if not errorlevel 1 goto :rebase_ok
rem conflito: se for so em figuras .png, fica a versao do GitHub
set "SO_PNG=1"
for /f "delims=" %%F in ('git diff --name-only --diff-filter=U') do (
    echo %%F| findstr /L /I /E /C:".png" >nul || set "SO_PNG="
)
if defined SO_PNG (
    for /f "delims=" %%F in ('git diff --name-only --diff-filter=U') do (
        git checkout -q --ours -- "%%F"
        git add -- "%%F"
    )
    git -c core.editor=true rebase --continue >nul 2>nul
    if not errorlevel 1 goto :rebase_ok
)
git rebase --abort >nul 2>nul
if defined TEMP_COMMIT git reset -q HEAD~1
echo [ERRO] O mesmo trecho mudou aqui e no GitHub. Tudo voltou como estava;
echo        nada foi enviado. Use a opcao A ou peca ajuda ao Claude.
goto :fim

:rebase_ok
git diff --quiet origin/main HEAD && (
    git reset -q origin/main
    echo Depois de juntar com o GitHub, nao sobrou nada para enviar.
    goto :fim
)
echo.
echo === Mudancas que serao enviadas ===
git diff --stat origin/main HEAD
set "OK="
set /p "OK=Confirmar envio? (S/N) [N]: "
if /i not "%OK%"=="S" (
    git reset -q origin/main
    echo Nada foi enviado. As mudancas continuam so nesta pasta.
    goto :fim
)
set "MSG="
set /p "MSG=Mensagem do envio (Enter = 'Atualizacao local'): "
if "%MSG%"=="" set "MSG=Atualizacao local"
git commit -q --amend -m "%MSG%"
git push origin HEAD:main || ( echo [ERRO] falha ao enviar. A mudanca ficou salva so aqui. & goto :fim )
echo [OK] Enviado.
:fim
pause
