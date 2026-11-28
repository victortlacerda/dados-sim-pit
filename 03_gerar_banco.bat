@echo off
rem ======================================================================
rem  03_gerar_banco.bat - gera o banco de dados sintetico em banco_pit\
rem  Uso:  03_gerar_banco.bat                 (pergunta N; padrao 20000)
rem        03_gerar_banco.bat auto 20000      (sem perguntas)
rem  Usa todos os nucleos do processador menos um.
rem  Tempo tipico: ~20 ms por estaca por nucleo (20000 em ~1-3 min em 8 nucleos).
rem  Saidas: banco_pit\sinais.npz, banco_pit\rotulos.csv, banco_pit\config.json
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
set "N=%~2"
if "%N%"=="" (
    if /i "%~1"=="auto" ( set "N=20000" ) else (
        set /p "N=Quantas amostras? [Enter = 20000]: "
    )
)
if "%N%"=="" set "N=20000"
set /a NPROC=%NUMBER_OF_PROCESSORS%-1
if %NPROC% LSS 1 set NPROC=1
echo Gerando %N% amostras com %NPROC% processos...
"%PY%" simulador_pit.py gerar --n %N% --saida banco_pit --nproc %NPROC% --seed 12345
:fim
if /i not "%~1"=="auto" pause
