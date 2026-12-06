> Manual técnico original do repositório (antes era o README da raiz). O README da raiz agora traz a introdução e o rascunho do artigo.

# dados-sim-pit — Simulador de PIT e banco de refletogramas sintéticos

Simulador do **ensaio de integridade de baixa deformação (PIT)** em estacas, baseado na
**equação da onda 1D** (discretização de Smith, a mesma base do GRLWEAP/CAPWAP de Goble,
Rausche e Likins). Gera **refletogramas sintéticos rotulados** de estacas íntegras e com
defeito, variando a profundidade, a severidade, o solo e as condições do ensaio, para
**treinar e avaliar classificadores automáticos de integridade**.

![Uma estaca por classe](../figs/exemplos_classes.png)

---

## Em 3 passos (Windows)

| Passo | Arquivo | O que faz |
|---|---|---|
| 1 | `00_instalar.bat` | cria o ambiente Python `.venv` e instala as bibliotecas (só na 1ª vez) |
| 2 | `RODAR_TUDO.bat` | testes → validação física → figuras → **banco de 100 000 estacas × 3 ensaios = 300 000 sinais** → testes fora da distribuição → classificador de referência → curva de aprendizado → **treino da rede neural (CNN 1D)** |
| 3 | abrir `banco_pit\` | `partes\` (sinais), `rotulos.csv` (rótulos), `config.json` (configuração) |

O laço no tempo é compilado com numba (cerca de 8 vezes mais rápido). A estimativa num
notebook é de 10 a 20 minutos, e o tempo restante aparece na tela. A geração **pode ser
interrompida** e retomada: basta rodar de novo, e as partes prontas são puladas.

Passo a passo detalhado, com o que esperar de cada etapa: [docs/00_guia_rapido.md](00_guia_rapido.md).

Todos os `.bat` ficam na raiz da pasta:

| Arquivo | Função |
|---|---|
| `00_instalar.bat` | instala (uma vez) |
| `01_validar.bat` | checagens físicas do modelo |
| `02_figuras.bat` | figuras didáticas em `figs\` |
| `03_gerar_banco.bat` | gera o banco principal (pergunta nº de estacas e de ensaios; Enter = 100 000 × 3) |
| `04_baseline.bat` | Random Forest de referência: teste + bancos fora da distribuição + detectabilidade |
| `05_testes.bat` | testes automáticos (pytest) |
| `06_curva_aprendizado.bat` | diz se o banco é grande o bastante |
| `07_gerar_testes_ood.bat` | três bancos de teste fora da distribuição (ruído, geometria, solo) |
| `08_treinar_cnn.bat` | treina a rede neural (CNN 1D multitarefa: classe, β e profundidade) e avalia. Se parar, rode de novo: continua de onde parou |
| `09_avaliar_cnn.bat` | avalia a rede já treinada, sem treinar de novo |
| `10_metodo_beta.bat` | método β clássico (Rausche e Goble) automático, para comparar com a rede |
| `11_analise_detectabilidade.bat` | compara os três métodos e mede o limite de detecção do PIT |
| `RODAR_TUDO.bat` | tudo em sequência, sem perguntas, com registros em `logs\` |
| `99_github.bat` | liga a pasta ao GitHub e envia as mudanças |
| `_ambiente.bat` | auxiliar (chamado pelos outros; não precisa rodar) |

Em Linux/macOS, os mesmos comandos: `python simulador_pit.py validar | exemplos | gerar | baseline`.

---

## Documentação (ler em ordem)

| Capítulo | Assunto |
|---|---|
| [00 — Guia rápido](00_guia_rapido.md) | instalar, rodar, onde fica cada saída |
| [01 — Fundamentos do PIT](01_fundamentos_pit.md) | equação da onda, impedância, reflexão, 2L/c, método β (Rausche e Goble) |
| [02 — Modelo numérico](02_modelo_numerico.md) | discretização de Smith, molas em série, passo de tempo, integração |
| [03 — Defeitos](03_defeitos.md) | estricção, bulbo, trinca, junta fria: como cada um é modelado e qual a assinatura |
| [04 — Solo](04_solo.md) | Novak (fuste), Lysmer (ponta), tipos de solo, camadas, rocha |
| [05 — Processamento do sinal](05_processamento_sinal.md) | ruído, filtro, ganho exponencial, c assumido, L declarado |
| [06 — Banco de dados](06_banco_de_dados.md) | arquivos, formatos e **dicionário de todas as colunas** |
| [07 — Validação](07_validacao.md) | testes físicos e resultados |
| [08 — Resultados](08_resultados.md) | classificador de referência e detectabilidade |
| [09 — Limitações e próximos passos](09_limitacoes_e_proximos_passos.md) | o que o modelo não representa e roteiro do artigo |
| [10 — Referências](10_referencias.md) | bibliografia, com o que foi tirado de cada uma |
| [11 — Plano de amostragem](11_amostragem.md) | **quantos dados e como sorteá-los**: Sobol, ensaios repetidos, split por estaca, testes OOD, curva de aprendizado |
| [12 — Treino da rede neural](12_treino_cnn.md) | por que CNN, arquitetura, aprendizado multitarefa (classe + β + profundidade), procedimento e resultados |
| [13 — Método β e detectabilidade](13_metodo_beta_e_detectabilidade.md) | **rede × prática** (método β automático) e **limite físico de detecção** (h/λ₅₀) |
| [DECISOES.md](../DECISOES.md) | registro de todas as decisões e correções, com o motivo |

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
├── treinar_cnn.py          # treino e avaliação da rede neural (docs/12)
├── metodo_beta.py          # método β clássico automático (docs/13)
├── analise_detectabilidade.py  # comparação dos métodos e limite de detecção (docs/13)
├── *.bat                   # automação no Windows
├── requirements.txt        # bibliotecas
├── tests/                  # testes automáticos (física e rede neural)
├── figs/                   # figuras usadas na documentação
├── dados/amostra_500/      # banco pequeno de exemplo (500 amostras, semente 2026)
├── resultados_oficiais/    # relatórios e métricas oficiais do artigo (docs/13, seção 13.3)
├── docs/                   # documentação didática (capítulos 00–13)
└── DECISOES.md             # registro de decisões
```

Os bancos grandes (`banco_pit/`, `banco_ood_*/`) **não** vão para o GitHub. Eles podem ser
refeitos de forma idêntica, porque a semente fica gravada em `config.json` e em cada linha de
`rotulos.csv`.

## Situação atual (resultados oficiais, 30/11/2026)

Banco padrão (100 000 estacas × 3 ensaios), teste com 30 000 sinais. Detalhes em
[docs/13, seção 13.3](13_metodo_beta_e_detectabilidade.md) e em
[`resultados_oficiais/`](../resultados_oficiais/relatorio_analise.md).

| | Método β (prática) | Random Forest | **Rede neural (CNN)** |
|---|---|---|---|
| Acurácia em 5 classes | — | 0,505 | **0,689** |
| Acurácia em 3 grupos | 0,533 | 0,680 | **0,815** |
| Falso alarme em íntegras | 0,331 | 0,548 | **0,229** |
| Índice de Youden | 0,388 | 0,259 | **0,607** |
| Erro médio de β | 0,307 | — | **0,115** |
| Erro médio da profundidade | 1,06 m | — | **0,74 m** |
| h/λ com 50 % de detecção | 0,068 | — | **0,005** |

- A **rede supera a prática** em todas as métricas e enxerga defeitos cerca de **14 vezes mais
  curtos**.
- **Limite físico:** abaixo de h/λ ≈ 0,01 (trincas de mm), a detecção é baixa para todos os
  métodos.
- **Robustez:** com ruído forte, o método β acusa defeito em 89 % das estacas íntegras.
- Validação física: **OK** ([docs/07](07_validacao.md)); 22 testes automáticos.
