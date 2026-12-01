@echo off
rem ======================================================================
rem  10_metodo_beta.bat - PASSO 1: metodo beta classico (Rausche e Goble)
rem  aplicado automaticamente a cada refletograma, para comparar com a rede.
rem  Os parametros (limiar, remocao de tendencia, inicio da busca) sao
rem  calibrados no split "treino"; a avaliacao usa o "teste" e os bancos OOD.
rem  Tempo: alguns minutos. Memoria: pouca.
rem  Resultados: resultados_beta\relatorio.txt, metricas.json, parametros.json,
rem              predicoes_*.csv, exemplos.png, metodo_beta.log
rem  Teoria: docs\13_metodo_beta_e_detectabilidade.md
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
if not exist "banco_pit\rotulos.csv" (
    echo [ERRO] banco_pit nao existe. Rode antes 03_gerar_banco.bat
    goto :fim
)
set "OOD="
for %%B in (banco_ood_ruido banco_ood_geometria banco_ood_solo) do (
    if exist "%%B\rotulos.csv" call set "OOD=%%OOD%% %%B"
)
if not exist logs mkdir logs
if defined OOD (
    "%PY%" metodo_beta.py --banco banco_pit --saida resultados_beta --ood %OOD%
) else (
    "%PY%" metodo_beta.py --banco banco_pit --saida resultados_beta
)
if exist "resultados_beta\relatorio.txt" copy /y "resultados_beta\relatorio.txt" "logs\metodo_beta.txt" >nul
:fim
if /i not "%~1"=="auto" pause
