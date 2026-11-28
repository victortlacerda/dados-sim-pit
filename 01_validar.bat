@echo off
rem ======================================================================
rem  01_validar.bat - checagens fisicas do modelo (docs\07_validacao.md)
rem  Confere: chegada da ponta em 2L/c, duplicacao na cabeca,
rem  sinal das reflexoes de cada defeito e convergencia da malha.
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
"%PY%" simulador_pit.py validar
:fim
if /i not "%~1"=="auto" pause
