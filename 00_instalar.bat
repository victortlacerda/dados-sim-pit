@echo off
rem ======================================================================
rem  00_instalar.bat - prepara o computador (rodar UMA vez)
rem  1. procura o Python instalado (comando "py" ou "python")
rem  2. cria o ambiente virtual .venv dentro desta pasta
rem  3. instala as bibliotecas do requirements.txt
rem ======================================================================
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo === [1/3] Procurando o Python ===
set "PYBASE="
where py >nul 2>nul && set "PYBASE=py -3"
if not defined PYBASE ( where python >nul 2>nul && set "PYBASE=python" )
if not defined PYBASE (
    echo [ERRO] Python nao encontrado. Instale em https://www.python.org/downloads/
    echo        marcando a opcao "Add python.exe to PATH" e rode este arquivo de novo.
    goto :fim
)
%PYBASE% --version
echo.
echo === [2/3] Criando o ambiente virtual .venv ===
if exist ".venv\Scripts\python.exe" (
    echo .venv ja existe - mantendo.
) else (
    %PYBASE% -m venv .venv || ( echo [ERRO] falha ao criar o .venv & goto :fim )
)
echo.
echo === [3/3] Instalando bibliotecas (numpy, scipy, matplotlib, scikit-learn, pytest) ===
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt || ( echo [ERRO] falha no pip & goto :fim )
echo.
echo [OK] Instalacao concluida. Proximo passo: 01_validar.bat ou RODAR_TUDO.bat
:fim
if /i not "%~1"=="auto" pause
