@echo off
rem ======================================================================
rem  07_gerar_testes_ood.bat - conjuntos de teste FORA da distribuicao (OOD)
rem  Medem a robustez: o modelo treinado no banco principal e testado em
rem  condicoes que ele nunca viu (docs\11_amostragem.md):
rem    banco_ood_ruido      SNR 12-22 dB, mais deriva e modo de cabeca, erro de c 8 %%
rem    banco_ood_geometria  estacas de 24 a 32 m, L/D ate 60
rem    banco_ood_solo       amortecimento do solo maior, 40 %% de ponta em rocha
rem  Uso:  07_gerar_testes_ood.bat  ou  07_gerar_testes_ood.bat auto 5000
rem ======================================================================
call "%~dp0_ambiente.bat"
if not defined PY goto :fim
set "N=%~2"
if "%N%"=="" set "N=5000"
set /a NPROC=%NUMBER_OF_PROCESSORS%-1
if %NPROC% LSS 1 set NPROC=1
"%PY%" simulador_pit.py gerar --n %N% --perfil ood_ruido     --seed 901 --saida banco_ood_ruido     --nproc %NPROC% --float16
"%PY%" simulador_pit.py gerar --n %N% --perfil ood_geometria --seed 902 --saida banco_ood_geometria --nproc %NPROC% --float16
"%PY%" simulador_pit.py gerar --n %N% --perfil ood_solo      --seed 903 --saida banco_ood_solo      --nproc %NPROC% --float16
:fim
if /i not "%~1"=="auto" pause
