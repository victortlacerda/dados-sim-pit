@echo off
rem ======================================================================
rem  03_gerar_banco.bat - gera o banco PRINCIPAL de treino em banco_pit\
rem  Plano padrao (docs\11_amostragem.md):
rem     100000 estacas simuladas  x  3 ensaios por estaca  =  300000 sinais
rem     amostragem Sobol, split 80/10/10 por estaca, sinais em float16
rem  Uso:  03_gerar_banco.bat                    (pergunta; Enter = padrao)
rem        03_gerar_banco.bat auto 100000 3      (sem perguntas: N estacas, K ensaios)
rem  Pode ser INTERROMPIDO (fechar a janela, desligar o PC) e rodado de novo:
rem  as partes ja prontas sao puladas e a geracao continua de onde parou.
rem  Saidas: banco_pit\partes\*.npz e *.csv, banco_pit\rotulos.csv,
rem          banco_pit\eixos.npz, banco_pit\config.json
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
set "N=%~2"
set "K=%~3"
if /i not "%~1"=="auto" (
    set /p "N=Quantas ESTACAS simular? [Enter = 100000]: "
    set /p "K=Quantos ensaios por estaca? [Enter = 3]: "
)
if "%N%"=="" set "N=100000"
if "%K%"=="" set "K=3"
set /a NPROC=%NUMBER_OF_PROCESSORS%-1
if %NPROC% LSS 1 set NPROC=1
set /a MIN_EST=%N%/20/%NPROC%/60+1
echo.
echo %N% estacas x %K% ensaios, %NPROC% processos.
echo Estimativa: cerca de %MIN_EST% min (aprox. 50 ms por estaca por nucleo).
echo.
"%PY%" simulador_pit.py gerar --n %N% --realizacoes %K% --saida banco_pit --nproc %NPROC% --seed 12345 --float16
:fim
if /i not "%~1"=="auto" pause
