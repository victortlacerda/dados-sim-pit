@echo off
rem ======================================================================
rem  08_treinar_cnn.bat - treina a rede neural (CNN 1D) no banco_pit
rem  e avalia no teste e nos bancos fora da distribuicao (07_...bat).
rem  Uso:  08_treinar_cnn.bat              (pergunta o numero de epocas; Enter = 30)
rem        08_treinar_cnn.bat auto 30      (sem perguntas)
rem  Para teste rapido:  08_treinar_cnn.bat auto 3
rem
rem  RETOMADA: o estado completo e salvo a cada epoca. Se o treino parar
rem  (falta de memoria, janela fechada, PC desligado), rode este arquivo de
rem  novo com o mesmo numero de epocas: ele continua de onde parou, com
rem  resultado identico ao de um treino sem interrupcao.
rem  Resultados de uma versao antiga sao guardados em resultados_cnn_v1.
rem
rem  MEMORIA: o treino usa cerca de 3 GB de RAM com o banco padrao.
rem  Feche outros programas pesados (por exemplo, outro treino ou o PLAXIS).
rem
rem  Registro de cada epoca e de qualquer erro: resultados_cnn\treino.log
rem  Teoria e leitura dos resultados: docs\12_treino_cnn.md
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
if not exist "banco_pit\rotulos.csv" (
    echo [ERRO] banco_pit ainda nao existe. Rode antes 03_gerar_banco.bat
    goto :fim
)
set "EP=%~2"
set "MODO="
if /i not "%~1"=="auto" (
    set /p "EP=Quantas epocas? [Enter = 30]: "
    if exist "resultados_cnn\estado_treino.pt" (
        echo Existe um treino salvo em resultados_cnn.
        set /p "MODO=Continuar de onde parou [C] ou recomecar do zero [Z]? [Enter = C]: "
    )
)
if "%EP%"=="" set "EP=30"
set "EXTRA="
if /i "%MODO%"=="Z" set "EXTRA=--recomecar"
set "OOD="
for %%B in (banco_ood_ruido banco_ood_geometria banco_ood_solo) do (
    if exist "%%B\rotulos.csv" call set "OOD=%%OOD%% %%B"
)
if not exist logs mkdir logs
echo.
echo Treinando por ate %EP% epocas. O progresso aparece a cada epoca.
echo NAO clique dentro desta janela: se aparecer "Selecionar" no titulo,
echo o Windows pausa o programa - aperte Esc para continuar.
echo.
if defined OOD (
    "%PY%" treinar_cnn.py --banco banco_pit --epocas %EP% --saida resultados_cnn %EXTRA% --ood %OOD%
) else (
    "%PY%" treinar_cnn.py --banco banco_pit --epocas %EP% --saida resultados_cnn %EXTRA%
)
if exist "resultados_cnn\treino.log" copy /y "resultados_cnn\treino.log" "logs\treino_cnn.log" >nul
:fim
if /i not "%~1"=="auto" pause
