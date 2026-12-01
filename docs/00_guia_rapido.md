# 00 — Guia rápido

Este guia leva do zero até o banco de dados pronto, no Windows. Não é preciso abrir o Python
nem digitar comandos: tudo é feito com dois cliques nos arquivos `.bat`.

## Pré-requisitos

1. **Python 3.10 ou mais novo**, de <https://www.python.org/downloads/>. Na instalação, marque
   **"Add python.exe to PATH"**.
2. (Opcional, só para o `99_github.bat`) **Git**, de <https://git-scm.com/download/win>.

## Passo 1 — instalar (uma vez só)

Clique duas vezes em **`00_instalar.bat`**. Ele:

1. encontra o Python (comando `py` ou `python`);
2. cria a pasta `.venv` (um Python isolado, só deste projeto, que não mexe no resto do computador);
3. instala numpy, scipy, matplotlib, scikit-learn e pytest.

No fim aparece `[OK] Instalacao concluida`. Se aparecer `[ERRO] Python nao encontrado`,
instale o Python marcando "Add to PATH" e rode de novo.

## Passo 2 — rodar tudo

Clique duas vezes em **`RODAR_TUDO.bat`**. Para escolher outro número de amostras, abra o
`cmd` nesta pasta e digite, por exemplo, `RODAR_TUDO.bat 50000`.

| Etapa | O que deve aparecer | Registro |
|---|---|---|
| testes | `22 passed` | `logs\05_testes.log` |
| validação | várias linhas `OK` e no fim `VALIDAÇÃO: OK` | `logs\01_validar.log` |
| figuras | `figuras em figs` | `logs\02_figuras.log` |
| banco principal | `parte j/50 (... estacas, ... s)` e no fim `[OK] 300000 sinais` | na tela |
| testes fora da distribuição | três bancos `banco_ood_*` | na tela |
| baseline | tabela de precisão/recall e matriz de confusão, no teste e nos bancos OOD | `logs\baseline.txt` |
| curva de aprendizado | tabela n × acurácia e o veredito na última linha | `logs\curva_aprendizado.txt` |
| rede neural (CNN) | uma linha por época (perda, acurácia de validação, erros de β e z/L) e no fim o relatório do teste e dos bancos OOD; de 4 a 6 h num notebook | `resultados_cnn\treino.log` (copiado para `logs\treino_cnn.log`) |

**Memória:** o treino da rede usa cerca de 3 GB de RAM. Não rode outro treino pesado ao mesmo
tempo.

`logs\00_resumo.log` registra o horário em que cada etapa terminou.

**Plano padrão:** 100 000 estacas × 3 ensaios = 300 000 sinais. O motivo está em
[11_amostragem.md](11_amostragem.md).

**Tempo:** com o numba (instalado pelo `00_instalar.bat`), a estimativa para o banco principal
é de 10 a 20 minutos num notebook. A geração mostra o tempo restante a cada parte. Para um
teste rápido, use `RODAR_TUDO.bat 5000 3`.

**Se você já rodou a versão 1:** o `banco_pit` antigo (com um único `sinais.npz`) é renomeado
automaticamente para `banco_pit_v1`. Nada é apagado.

**Pode desligar no meio:** se a janela for fechada ou o PC desligar, basta rodar o mesmo `.bat`
de novo. As partes já prontas são puladas.

## Passo 3 — usar o banco

Abra a pasta `banco_pit\`:

- `rotulos.csv`: uma linha por sinal, com todos os parâmetros. Com 300 000 linhas, passa do
  limite confortável do Excel, então use Python (pandas) ou abra só um `partes\rotulos_XXXX.csv`;
- os sinais ficam em `partes\parte_XXXX.npz`. O jeito mais simples de ler:

```python
import simulador_pit as sp
tr = sp.carregar_banco("banco_pit", split="treino")    # também "val" e "teste"
X, y = tr["X_refl"], tr["y"]     # (n, 512) refletogramas em z/L de 0 a 1,30; classes 0..4
```

O significado de cada coluna está em [06_banco_de_dados.md](06_banco_de_dados.md).

## Rodar etapas isoladas

| Quero… | Arquivo |
|---|---|
| só conferir a física | `01_validar.bat` |
| refazer as figuras | `02_figuras.bat` (abre a pasta `figs` no fim) |
| gerar outro banco | `03_gerar_banco.bat` (pergunta N e K) ou `03_gerar_banco.bat auto 100000 3` |
| só o classificador | `04_baseline.bat` |
| só os testes | `05_testes.bat` |
| saber se o banco é grande o bastante | `06_curva_aprendizado.bat` |
| só os testes fora da distribuição | `07_gerar_testes_ood.bat` |
| treinar a rede neural | `08_treinar_cnn.bat` (pergunta o nº de épocas; `08_treinar_cnn.bat auto 3` para teste rápido). Se parar no meio, rode de novo: continua de onde parou |
| avaliar a rede já treinada, sem treinar de novo | `09_avaliar_cnn.bat` |
| comparar com a prática (método β) | `10_metodo_beta.bat` (alguns minutos) |
| relatório final: comparação dos métodos e limite de detecção | `11_analise_detectabilidade.bat` → abre `resultados_analise\relatorio_analise.md` |

## Sincronizar com o GitHub

`99_github.bat`:

- **Na 1ª vez:** liga a pasta ao repositório `victortlacerda/dados-sim-pit`. Os arquivos do
  projeto (código, .bat, docs) passam a ser a versão do GitHub, a mais nova. Ele pede
  confirmação antes. Bancos, logs, resultados e `.venv` não são tocados.
- **Nas outras vezes:** baixa o GitHub, **mostra** em que a pasta difere dele e pergunta:
  - **[A] Atualizar do GitHub** (padrão, só apertar Enter): os arquivos do projeto ficam iguais
    aos do GitHub. É o caso normal, quando o Claude atualizou o projeto. Bancos, resultados,
    logs e `.venv` não são tocados.
  - **[E] Enviar** as mudanças feitas aqui. Elas são juntadas com o GitHub; em figuras `.png`, a
    versão do GitHub prevalece; qualquer outro conflito desfaz tudo e nada é enviado.
  - **[C] Cancelar.**
- Os avisos `LF will be replaced by CRLF` são normais no Windows e podem ser ignorados.

A pasta `banco_pit` e os outros bancos não sobem para o GitHub (estão no `.gitignore`),
porque são grandes e podem ser regenerados pela semente.

## Para mudar faixas de parâmetros

Todas as faixas ficam na classe `Config`, no início de `simulador_pit.py`. Cada linha tem um
comentário explicando o que controla. Exemplo: para estacas de 10 a 40 m, troque
`L_min: float = 6.0` por `10.0` e `L_max: float = 24.0` por `40.0`. A configuração usada em cada
banco é salva em `banco_pit\config.json`.
