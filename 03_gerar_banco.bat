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
rem  Se existir um banco_pit da versao 1 (sinais.npz), ele vira banco_pit_v1.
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
rem --- banco da versao 1 (um unico sinais.npz): guardado como banco_pit_v1, nada e apagado
if exist "banco_pit\sinais.npz" (
    if exist "banco_pit_v1" (
        echo [ERRO] banco_pit esta no formato antigo e banco_pit_v1 ja existe.
        echo        Renomeie ou apague uma das duas pastas e rode de novo.
        goto :fim
    )
    echo banco_pit no formato antigo: renomeando para banco_pit_v1 - nada e apagado.
    ren banco_pit banco_pit_v1
)
echo.
echo %N% estacas x %K% ensaios, %NPROC% processos.
echo O tempo decorrido e o tempo restante aparecem a cada parte concluida.
echo.
"%PY%" simulador_pit.py gerar --n %N% --realizacoes %K% --saida banco_pit --nproc %NPROC% --seed 12345 --float16
:fim
if /i not "%~1"=="auto" pause
