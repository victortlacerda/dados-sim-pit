@echo off
rem ======================================================================
rem  08_treinar_cnn.bat - treina a rede neural (CNN 1D) no banco_pit
rem  e avalia no teste e nos bancos fora da distribuicao (07_...bat).
rem  Uso:  08_treinar_cnn.bat              (pergunta o numero de epocas; Enter = 30)
rem        08_treinar_cnn.bat auto 30      (sem perguntas)
rem  Para teste rapido:  08_treinar_cnn.bat auto 3
rem  A melhor epoca (pela validacao) fica salva em resultados_cnn\modelo.pt;
rem  se a janela for fechada, o melhor modelo ate ali continua salvo.
rem  Resultados: resultados_cnn\relatorio.txt, metricas.json, historico.csv,
rem              curvas_treino.png, matriz_confusao.png, detectabilidade.png
rem  Teoria e leitura dos resultados: docs\12_treino_cnn.md
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
if not exist "banco_pit\rotulos.csv" (
    echo [ERRO] banco_pit ainda nao existe. Rode antes 03_gerar_banco.bat
    goto :fim
)
set "EP=%~2"
if /i not "%~1"=="auto" set /p "EP=Quantas epocas? [Enter = 30]: "
if "%EP%"=="" set "EP=30"
set "OOD="
for %%B in (banco_ood_ruido banco_ood_geometria banco_ood_solo) do (
    if exist "%%B\rotulos.csv" call set "OOD=%%OOD%% %%B"
)
if not exist logs mkdir logs
echo Treinando por ate %EP% epocas. O progresso aparece a cada epoca.
if defined OOD (
    "%PY%" treinar_cnn.py --banco banco_pit --epocas %EP% --saida resultados_cnn --ood %OOD%
) else (
    "%PY%" treinar_cnn.py --banco banco_pit --epocas %EP% --saida resultados_cnn
)
if exist "resultados_cnn\relatorio.txt" copy /y "resultados_cnn\relatorio.txt" "logs\treino_cnn.txt" >nul
:fim
if /i not "%~1"=="auto" pause
