@echo off
rem ======================================================================
rem  11_analise_detectabilidade.bat - PASSO 2: compara os tres metodos
rem  (metodo beta, Random Forest e rede neural) no mesmo teste e mede o
rem  limite de deteccao do PIT (h/lambda, |R|, ruido, solo, profundidade).
rem  Precisa antes:  04_baseline.bat (Random Forest), 08_treinar_cnn.bat (rede)
rem                  e 10_metodo_beta.bat (metodo beta). Os que faltarem ficam
rem                  fora da comparacao, com aviso.
rem  Resultados: resultados_analise\relatorio_analise.md (abre no navegador ou no
rem              VS Code), metricas_analise.json e as figuras .png
rem  Teoria e leitura: docs\13_metodo_beta_e_detectabilidade.md
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
if not exist "banco_pit\rotulos.csv" (
    echo [ERRO] banco_pit nao existe. Rode antes 03_gerar_banco.bat
    goto :fim
)
if not exist "resultados_beta\predicoes_teste.csv" (
    echo Previsoes do metodo beta nao encontradas: rodando 10_metodo_beta.bat antes...
    call 10_metodo_beta.bat auto
)
if not exist logs mkdir logs
"%PY%" analise_detectabilidade.py --banco banco_pit --saida resultados_analise
if exist "resultados_analise\relatorio_analise.md" copy /y "resultados_analise\relatorio_analise.md" "logs\analise_detectabilidade.md" >nul
if /i not "%~1"=="auto" if exist "resultados_analise" start "" "resultados_analise"
:fim
if /i not "%~1"=="auto" pause
