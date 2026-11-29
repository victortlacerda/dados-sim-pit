@echo off
rem ======================================================================
rem  04_baseline.bat - classificador de referencia (Random Forest)
rem  Treina no split "treino" de banco_pit (ate 40000 sinais), testa no split
rem  "teste" e, se existirem, nos bancos fora da distribuicao (07_...bat).
rem  Resultado: logs\baseline.txt e banco_pit\resultados_baseline\
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
if not exist "banco_pit\rotulos.csv" (
    echo [ERRO] banco_pit ainda nao existe. Rode antes 03_gerar_banco.bat
    goto :fim
)
set "OOD="
for %%B in (banco_ood_ruido banco_ood_geometria banco_ood_solo) do (
    if exist "%%B\rotulos.csv" call set "OOD=%%OOD%% %%B"
)
if not exist logs mkdir logs
if defined OOD (
    "%PY%" simulador_pit.py baseline --banco banco_pit --ood %OOD% > logs\baseline.txt 2>&1
) else (
    "%PY%" simulador_pit.py baseline --banco banco_pit > logs\baseline.txt 2>&1
)
type logs\baseline.txt
:fim
if /i not "%~1"=="auto" pause
