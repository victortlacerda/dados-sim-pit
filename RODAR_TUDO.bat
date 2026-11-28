@echo off
rem ======================================================================
rem  RODAR_TUDO.bat - faz tudo em sequencia, sem perguntas:
rem    00 instalar -> 05 testes -> 01 validar -> 02 figuras
rem    -> 03 gerar banco (N amostras) -> 04 baseline
rem  Uso:  RODAR_TUDO.bat            (N = 20000)
rem        RODAR_TUDO.bat 50000      (N escolhido)
rem  Cada etapa grava seu registro em logs\NN_etapa.log
rem ======================================================================
chcp 65001 >nul
cd /d "%~dp0"
set "N=%~1"
if "%N%"=="" set "N=20000"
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
echo ================= 03_gerar_banco (N = %N%) =================
call 03_gerar_banco.bat auto %N% > logs\03_gerar_banco.log 2>&1
type logs\03_gerar_banco.log
echo 03_gerar_banco concluido %time% >> logs\00_resumo.log
echo.
echo ================= 04_baseline =================
call 04_baseline.bat auto
echo 04_baseline concluido %time% >> logs\00_resumo.log
echo Fim: %date% %time% >> logs\00_resumo.log
echo.
echo [OK] Tudo pronto. Registros em logs\, figuras em figs\, banco em banco_pit\
pause
