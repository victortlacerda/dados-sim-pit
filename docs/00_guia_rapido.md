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
| testes | `7 passed` | `logs\05_testes.log` |
| validação | várias linhas `OK` e no fim `VALIDAÇÃO: OK` | `logs\01_validar.log` |
| figuras | `figuras em figs` | `logs\02_figuras.log` |
| banco | contagem `k/N` e no fim `N amostras em X s -> banco_pit` | `logs\03_gerar_banco.log` |
| baseline | tabela de precisão/recall e matriz de confusão | `logs\baseline.txt` |

`logs\00_resumo.log` registra o horário em que cada etapa terminou.

**Tempo:** cerca de 20 ms por estaca por núcleo do processador. Com 8 núcleos, 20 000
amostras levam por volta de 1 minuto.

## Passo 3 — usar o banco

Abra a pasta `banco_pit\`:

- `rotulos.csv` abre no Excel: uma linha por estaca, com todos os parâmetros;
- `sinais.npz` é lido no Python:

```python
import numpy as np, pandas as pd
d = np.load("banco_pit/sinais.npz")
X = d["X_refl"]        # (N, 512) refletogramas, eixo z/L de 0 a 1,30
y = d["y"]             # (N,)    classe 0..4
rot = pd.read_csv("banco_pit/rotulos.csv")
```

O significado de cada coluna está em [06_banco_de_dados.md](06_banco_de_dados.md).

## Rodar etapas isoladas

| Quero… | Arquivo |
|---|---|
| só conferir a física | `01_validar.bat` |
| refazer as figuras | `02_figuras.bat` (abre a pasta `figs` no fim) |
| gerar outro banco | `03_gerar_banco.bat` (pergunta N) ou `03_gerar_banco.bat auto 100000` |
| só o classificador | `04_baseline.bat` |
| só os testes | `05_testes.bat` |

## Mandar para o GitHub

`99_github.bat`:

- **Na 1ª vez**, liga a pasta ao repositório `victortlacerda/dados-sim-pit` sem apagar nada
  daqui.
- **Nas outras vezes**, baixa as mudanças do GitHub, mostra o que mudou aqui, pede uma
  mensagem e envia.

A pasta `banco_pit` não sobe para o GitHub (está no `.gitignore`), porque é grande e pode ser
regenerada pela semente.

## Para mudar faixas de parâmetros

Todas as faixas ficam na classe `Config`, no início de `simulador_pit.py`. Cada linha tem um
comentário explicando o que controla. Exemplo: para estacas de 10 a 40 m, troque
`L_min: float = 6.0` por `10.0` e `L_max: float = 24.0` por `40.0`. A configuração usada em cada
banco é salva em `banco_pit\config.json`.
