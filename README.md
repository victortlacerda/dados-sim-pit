# dados-sim-pit — Simulador de PIT e banco de refletogramas sintéticos

Simulador do **ensaio de integridade de baixa deformação (PIT)** em estacas, baseado na
**equação da onda 1D** (discretização de Smith, a mesma base do GRLWEAP/CAPWAP de Goble,
Rausche e Likins). Gera **refletogramas sintéticos rotulados** de estacas íntegras e com
defeito, variando a profundidade, a severidade, o solo e as condições do ensaio, para
**treinar e avaliar classificadores automáticos de integridade**.

![Uma estaca por classe](figs/exemplos_classes.png)

---

## Em 3 passos (Windows)

| Passo | Arquivo | O que faz |
|---|---|---|
| 1 | `00_instalar.bat` | cria o ambiente Python `.venv` e instala as bibliotecas (só na 1ª vez) |
| 2 | `RODAR_TUDO.bat` | testes → validação física → figuras → banco de 20 000 amostras → classificador de referência |
| 3 | abrir `banco_pit\` | `sinais.npz` (sinais), `rotulos.csv` (rótulos), `config.json` (configuração) |

Passo a passo detalhado, com o que esperar de cada etapa: [docs/00_guia_rapido.md](docs/00_guia_rapido.md).

Todos os `.bat` ficam na raiz da pasta:

| Arquivo | Função |
|---|---|
| `00_instalar.bat` | instala (uma vez) |
| `01_validar.bat` | checagens físicas do modelo |
| `02_figuras.bat` | figuras didáticas em `figs\` |
| `03_gerar_banco.bat` | gera o banco (pergunta o nº de amostras) |
| `04_baseline.bat` | Random Forest de referência + gráfico de detectabilidade |
| `05_testes.bat` | testes automáticos (pytest) |
| `RODAR_TUDO.bat` | tudo em sequência, sem perguntas, com registros em `logs\` |
| `99_github.bat` | liga a pasta ao GitHub e envia as mudanças |
| `_ambiente.bat` | auxiliar (chamado pelos outros; não precisa rodar) |

Em Linux/macOS, os mesmos comandos: `python simulador_pit.py validar | exemplos | gerar | baseline`.

---

## Documentação (ler em ordem)

| Capítulo | Assunto |
|---|---|
| [00 — Guia rápido](docs/00_guia_rapido.md) | instalar, rodar, onde fica cada saída |
| [01 — Fundamentos do PIT](docs/01_fundamentos_pit.md) | equação da onda, impedância, reflexão, 2L/c, método β (Rausche e Goble) |
| [02 — Modelo numérico](docs/02_modelo_numerico.md) | discretização de Smith, molas em série, passo de tempo, integração |
| [03 — Defeitos](docs/03_defeitos.md) | estricção, bulbo, trinca, junta fria: como cada um é modelado e qual a assinatura |
| [04 — Solo](docs/04_solo.md) | Novak (fuste), Lysmer (ponta), tipos de solo, camadas, rocha |
| [05 — Processamento do sinal](docs/05_processamento_sinal.md) | ruído, filtro, ganho exponencial, c assumido, L declarado |
| [06 — Banco de dados](docs/06_banco_de_dados.md) | arquivos, formatos e **dicionário de todas as colunas** |
| [07 — Validação](docs/07_validacao.md) | testes físicos e resultados |
| [08 — Resultados](docs/08_resultados.md) | classificador de referência e detectabilidade |
| [09 — Limitações e próximos passos](docs/09_limitacoes_e_proximos_passos.md) | o que o modelo não representa e roteiro do artigo |
| [10 — Referências](docs/10_referencias.md) | bibliografia, com o que foi tirado de cada uma |
| [DECISOES.md](DECISOES.md) | registro de todas as decisões e correções, com o motivo |

---

## Classes

| id | classe | o que é | assinatura no refletograma |
|---|---|---|---|
| 0 | `integra` | seção uniforme | só a reflexão da ponta em z = L |
| 1 | `estriccao` | redução de área (10–60 %) | lobo **positivo** no topo do defeito, negativo na base |
| 2 | `bulbo` | aumento de área (15–100 %) | lobo **negativo** no topo, positivo na base |
| 3 | `trinca` | fissura que atravessa 30–95 % da seção, 3–30 mm | pulso positivo curto e fraco |
| 4 | `junta_fria` | zona de 5–40 cm com módulo E reduzido 20–70 % | lobo positivo, de amplitude moderada |

Além da classe, cada amostra traz a **razão de impedâncias β** de Rausche e Goble (1979) e a
sua faixa (uniforme / dano leve / dano / ruptura / aumento). Com isso o banco serve também
para **regressão** da severidade, e não só para classificação.

---

## Estrutura da pasta

```
dados-sim-pit/
├── simulador_pit.py        # todo o simulador (comentado, com referência ao capítulo da teoria)
├── *.bat                   # automação no Windows
├── requirements.txt        # bibliotecas
├── tests/test_fisica.py    # testes automáticos
├── figs/                   # figuras usadas na documentação
├── dados/amostra_500/      # banco pequeno de exemplo (500 amostras, semente 2026)
├── docs/                   # documentação didática (capítulos 00–10)
└── DECISOES.md             # registro de decisões
```

Os bancos grandes (`banco_pit/`) **não** vão para o GitHub. Eles podem ser refeitos de forma
idêntica, porque a semente fica gravada em `config.json` e em cada linha de `rotulos.csv`.

## Situação atual

- Validação física: **OK** (chegada da ponta em 2L/c com erro de 0,00 %, sinais das reflexões
  corretos e convergência da malha < 0,4 %). Ver [docs/07](docs/07_validacao.md).
- Classificador de referência (Random Forest sobre o refletograma bruto, 4 000 amostras):
  **43,7 %** de acerto em 5 classes (acaso = 20 %). Ver [docs/08](docs/08_resultados.md). Esse
  número é um piso, não uma meta.
