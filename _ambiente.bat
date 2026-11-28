@echo off
rem ======================================================================
rem  _ambiente.bat - chamado pelos outros .bat. NAO precisa rodar sozinho.
rem  Define a variavel PY com o Python do ambiente virtual (.venv).
rem  Se o .venv ainda nao existir, avisa para rodar 00_instalar.bat.
rem ======================================================================
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    set "PY=%~dp0.venv\Scripts\python.exe"
) else (
    echo [ERRO] Ambiente virtual nao encontrado. Rode primeiro 00_instalar.bat
    set "PY="
)
