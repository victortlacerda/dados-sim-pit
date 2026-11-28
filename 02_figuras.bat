@echo off
rem ======================================================================
rem  02_figuras.bat - gera as figuras didaticas na pasta figs\
rem  exemplos_classes.png, varreduras.png, efeito_solo.png, processamento.png
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
"%PY%" simulador_pit.py exemplos --saida figs
if /i not "%~1"=="auto" start "" "figs"
:fim
if /i not "%~1"=="auto" pause
