@echo off
rem ======================================================================
rem  RODAR_TUDO.bat - faz tudo em sequencia, sem perguntas:
rem    00 instalar -> 05 testes -> 01 validar -> 02 figuras
rem    -> 03 banco principal (N estacas x K ensaios)
rem    -> 07 testes fora da distribuicao -> 04 baseline -> 06 curva de aprendizado
rem    -> 08 treino da rede neural (CNN), 30 epocas
rem  Uso:  RODAR_TUDO.bat               (100000 estacas x 3 ensaios)
rem        RODAR_TUDO.bat 20000 3       (N e K escolhidos)
rem  Pode ser interrompido e rodado de novo: a geracao continua de onde parou.
rem  Cada etapa grava seu registro em logs\NN_etapa.log
rem ======================================================================
chcp 65001 >nul
cd /d "%~dp0"
set "N=%~1"
set "K=%~2"
if "%N%"=="" set "N=100000"
if "%K%"=="" set "K=3"
if not exist logs mkdir logs
echo Inicio: %date% %time% > logs\00_resumo.log
for %%E in (00_instalar 05_testes 01_validar 02_figuras) do (
    echo.
    echo ================= %%E =================
    echo - aguarde: a saida aparece quando a etapa termina -
    call %%E.bat auto > logs\%%E.log 2>&1
    type logs\%%E.log
    call echo %%E concluido %%time%% >> logs\00_resumo.log
)
echo.
echo ================= 03_gerar_banco: %N% estacas x %K% ensaios =================
call 03_gerar_banco.bat auto %N% %K%
echo 03_gerar_banco concluido %time% >> logs\00_resumo.log
echo.
echo ================= 07_gerar_testes_ood =================
call 07_gerar_testes_ood.bat auto 5000
echo 07_gerar_testes_ood concluido %time% >> logs\00_resumo.log
echo.
echo ================= 04_baseline =================
call 04_baseline.bat auto
echo 04_baseline concluido %time% >> logs\00_resumo.log
echo.
echo ================= 06_curva_aprendizado =================
call 06_curva_aprendizado.bat auto
echo 06_curva_aprendizado concluido %time% >> logs\00_resumo.log
echo.
echo ================= 08_treinar_cnn =================
call 08_treinar_cnn.bat auto 30
echo 08_treinar_cnn concluido %time% >> logs\00_resumo.log
echo Fim: %date% %time% >> logs\00_resumo.log
echo.
echo [OK] Tudo pronto. Registros em logs\, figuras em figs\, bancos em banco_pit\ e banco_ood_*\, rede em resultados_cnn\
pause
