@echo off
rem ======================================================================
rem  04_baseline.bat - classificador de referencia (Random Forest)
rem  Le banco_pit\sinais.npz e imprime precisao, recall e matriz de confusao.
rem  O resultado tambem fica salvo em logs\baseline.txt
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
if not exist "banco_pit\sinais.npz" (
    echo [ERRO] banco_pit\sinais.npz nao existe. Rode antes 03_gerar_banco.bat
    goto :fim
)
if not exist logs mkdir logs
"%PY%" simulador_pit.py baseline --banco banco_pit > logs\baseline.txt 2>&1
type logs\baseline.txt
:fim
if /i not "%~1"=="auto" pause
