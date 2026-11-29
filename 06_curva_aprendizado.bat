@echo off
rem ======================================================================
rem  06_curva_aprendizado.bat - o banco e grande o bastante?
rem  Treina o Random Forest com 1k, 2k, 4k, ... sinais e mede no mesmo teste.
rem  Se dobrar o treino ainda ganha mais de 1 ponto, mais dados ainda ajudam.
rem  Resultado: logs\curva_aprendizado.txt e
rem             banco_pit\resultados_baseline\curva_aprendizado.csv / .png
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
if not exist "banco_pit\rotulos.csv" (
    echo [ERRO] banco_pit ainda nao existe. Rode antes 03_gerar_banco.bat
    goto :fim
)
if not exist logs mkdir logs
"%PY%" simulador_pit.py curva --banco banco_pit --max-treino 64000 > logs\curva_aprendizado.txt 2>&1
type logs\curva_aprendizado.txt
:fim
if /i not "%~1"=="auto" pause
