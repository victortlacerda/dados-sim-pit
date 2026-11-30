@echo off
rem ======================================================================
rem  09_avaliar_cnn.bat - avalia o modelo ja treinado, SEM treinar de novo
rem  Usa resultados_cnn\modelo.pt (melhor epoca) no split "teste" do
rem  banco_pit e nos bancos fora da distribuicao que existirem.
rem  Uso:  09_avaliar_cnn.bat                         (modelo padrao)
rem        09_avaliar_cnn.bat resultados_cnn_v1       (avalia o modelo de outra pasta)
rem  Gera na mesma pasta do modelo: relatorio.txt, metricas.json,
rem  matriz_confusao.png, detectabilidade.png, predicoes_teste.csv, avaliacao.log
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
set "PASTA=%~1"
if "%PASTA%"=="" set "PASTA=resultados_cnn"
if not exist "%PASTA%\modelo.pt" (
    echo [ERRO] %PASTA%\modelo.pt nao existe. Rode antes 08_treinar_cnn.bat
    goto :fim
)
if not exist "banco_pit\rotulos.csv" (
    echo [ERRO] banco_pit nao existe.
    goto :fim
)
set "OOD="
for %%B in (banco_ood_ruido banco_ood_geometria banco_ood_solo) do (
    if exist "%%B\rotulos.csv" call set "OOD=%%OOD%% %%B"
)
if not exist logs mkdir logs
if defined OOD (
    "%PY%" treinar_cnn.py --avaliar "%PASTA%\modelo.pt" --banco banco_pit --saida "%PASTA%" --ood %OOD%
) else (
    "%PY%" treinar_cnn.py --avaliar "%PASTA%\modelo.pt" --banco banco_pit --saida "%PASTA%"
)
if exist "%PASTA%\relatorio.txt" copy /y "%PASTA%\relatorio.txt" "logs\avaliacao_cnn.txt" >nul
:fim
pause
