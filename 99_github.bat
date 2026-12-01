@echo off
rem ======================================================================
rem  99_github.bat - sincroniza esta pasta com o GitHub
rem  Repositorio: https://github.com/victortlacerda/dados-sim-pit
rem
rem  1a vez: liga a pasta ao GitHub. Os ARQUIVOS DO PROJETO passam a ser os
rem          do GitHub (versao mais nova). Pede confirmacao antes.
rem  Depois: 1) baixa as mudancas do GitHub
rem          2) junta com o que mudou aqui. Arquivos iguais aos do GitHub
rem             (por exemplo, copiados pelo Claude) sao reconhecidos como iguais
rem          3) mostra o que mudou AQUI de verdade (por exemplo, figuras refeitas)
rem          4) so envia se voce confirmar com S (padrao: N, nao envia)
rem  Bancos, logs, resultados e .venv NUNCA sao tocados (.gitignore).
rem  Se houver conflito real, tudo volta como estava e nada e enviado.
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
rem identidade para os commits (so nesta pasta, se ainda nao houver uma)
git config user.name >nul 2>nul || git config user.name "victortlacerda"
git config user.email >nul 2>nul || git config user.email "victortlacerda@users.noreply.github.com"
echo === 1. Baixando mudancas do GitHub ===
git fetch origin main || ( echo [ERRO] falha ao baixar do GitHub & goto :fim )
echo.
echo === 2. Juntando com o que mudou aqui ===
set "TEMP_COMMIT="
git add -A
git diff --cached --quiet HEAD || (
    git commit -q -m "alteracoes locais"
    set "TEMP_COMMIT=1"
)
git rebase -q origin/main >nul 2>nul
if errorlevel 1 (
    git rebase --abort >nul 2>nul
    if defined TEMP_COMMIT git reset -q HEAD~1
    echo [ERRO] O mesmo trecho mudou aqui e no GitHub. Tudo voltou como estava;
    echo        nada foi enviado. Peca ajuda ao Claude para resolver o conflito.
    goto :fim
)
git diff --quiet origin/main HEAD && (
    git reset -q origin/main
    echo Pasta igual a versao mais nova do GitHub. Nada para enviar.
    goto :fim
)
echo.
echo === 3. Mudancas feitas AQUI (ainda nao enviadas) ===
git diff --stat origin/main HEAD
echo.
set "OK="
set /p "OK=4. Enviar estas mudancas para o GitHub? (S/N) [N]: "
if /i not "%OK%"=="S" (
    git reset -q origin/main
    echo Nada foi enviado. A pasta esta atualizada com o GitHub e as suas
    echo mudancas continuam so aqui.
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
