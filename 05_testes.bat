@echo off
rem ======================================================================
rem  05_testes.bat - testes automaticos (pasta tests\), via pytest
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
"%PY%" -m pytest -v tests
:fim
if /i not "%~1"=="auto" pause
