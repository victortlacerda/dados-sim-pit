# 06 — Banco de dados

Gerado por `03_gerar_banco.bat` ou `python simulador_pit.py gerar --n N --saida banco_pit`.

## 6.1 Arquivos

```
banco_pit/
├── config.json            # Config completa + n_estacas (reprodutibilidade e retomada)
├── eixos.npz              # z_rel (512), t (1250), classes (5)
├── rotulos.csv            # todos os rótulos, uma linha por SINAL, na ordem de id
└── partes/
    ├── parte_0000.npz     # sinais das estacas 0–1999 (× K ensaios)
    ├── rotulos_0000.csv   # rótulos dessas linhas
    └── …
```

| Arquivo | Conteúdo |
|---|---|
| `partes/parte_XXXX.npz` | sinais de `tam_parte` estacas × K ensaios (ver 6.2) |
| `partes/rotulos_XXXX.csv` | rótulos da parte, na mesma ordem |
| `rotulos.csv` | todas as partes juntas (montado no fim da geração) |
| `eixos.npz` | eixos comuns: `z_rel`, `t`, `classes` |
| `config.json` | a `Config` completa usada e o número de estacas |
| `resultados_baseline/` | criada pelo `04_baseline.bat` e pelo `06_curva_aprendizado.bat` |

**Por que em partes?**

1. A geração pode ser **interrompida e retomada**: uma parte pronta nunca é refeita.
2. Nenhum passo precisa ter o banco inteiro na memória.

Ler com `carregar_banco(pasta, split=..., tempo=...)` (ver 6.5).

O banco de exemplo `dados/amostra_500/` (formato antigo, com um único `sinais.npz`; 500
amostras, 100 por classe, semente 2026) está no repositório para quem quer explorar sem gerar
nada. O `carregar_banco` lê os dois formatos.

## 6.2 `parte_XXXX.npz`

| Chave | Forma | Tipo | Descrição |
|---|---|---|---|
| `X_refl` | (n, 512) | float16 ou float32 | refletograma amplificado, normalizado pelo pico do impacto |
| `X_tempo` | (n, 1250) | idem | velocidade normalizada **sem ganho**, 25 ms a 50 kHz (ausente com `--sem-tempo`) |
| `y` | (n,) | int64 | classe (0 a 4) |
| `id` | (n,) | int64 | id global do sinal, igual à coluna `id` do CSV |

O float16 tem cerca de 3 dígitos significativos, mais do que suficiente para sinais com SNR de
22 a 45 dB, e ocupa metade do espaço. O `carregar_banco` devolve tudo em float32.

## 6.3 `rotulos.csv` — dicionário de colunas

### Identificação

| Coluna | Unidade | Descrição |
|---|---|---|
| `id` | — | id global do **sinal** (= linha no banco) |
| `realizacao` | — | nº do ensaio sobre a mesma estaca (0 a K − 1) |
| `grupo` | — | id da **estaca** simulada; os K ensaios de uma estaca têm o mesmo grupo |
| `split` | — | `treino`, `val` ou `teste`, sorteado por estaca |
| `seed` | — | semente da estaca: refaz exatamente a física e os K ensaios |
| `classe` | — | `integra`, `estriccao`, `bulbo`, `trinca`, `junta_fria` |
| `classe_id` | — | 0 a 4 |
| `perfil` | — | perfil de faixas: `padrao` ou `ood_*` ([11](11_amostragem.md)) |

### Defeito (vazio/NaN ou 0 na estaca íntegra)

| Coluna | Unidade | Descrição |
|---|---|---|
| `z_topo_defeito` | m | profundidade do topo do defeito |
| `z_centro_defeito` | m | profundidade do centro |
| `z_rel_defeito` | — | z_centro / L (verdadeiro) |
| `comprimento_defeito` | m | comprimento (estricção, bulbo) ou espessura (trinca, junta) |
| `severidade` | — | significado depende do tipo, ver [03](03_defeitos.md) |
| `transicao` | m | largura da transição cossenoidal nas bordas |
| `beta_RG` | — | **β de Rausche e Goble** = Z_defeito / Z_0 (1,0 na íntegra) |
| `faixa_beta_RG` | — | `uniforme`, `dano_leve`, `dano`, `ruptura`, `aumento` |
| `R_teorico` | — | reflexão de velocidade de onda longa, (1 − β)/(1 + β) |
| `comp_sobre_lambda` | — | comprimento do defeito / (c·T). Valores ≪ 1 indicam defeito "invisível" |

### Estaca

| Coluna | Unidade | Descrição |
|---|---|---|
| `L` | m | comprimento verdadeiro |
| `D` | m | diâmetro |
| `L_D` | — | esbeltez |
| `c` | m/s | velocidade de onda verdadeira |
| `E` | Pa | módulo = ρ·c² |
| `rho` | kg/m³ | massa específica do concreto |
| `Z0` | N·s/m | impedância da seção íntegra = E·A/c |

### Ensaio

| Coluna | Unidade | Descrição |
|---|---|---|
| `pulso_ms` | ms | duração T do golpe |
| `lambda_m` | m | comprimento de onda do pulso = c·T |
| `snr_db` | dB | relação sinal-ruído do ruído branco |
| `deriva` | — | amplitude relativa da deriva de integração |
| `modo_cabeca` | — | amplitude relativa da vibração da cabeça |
| `c_assumida` | m/s | velocidade usada pelo "operador" para o eixo de profundidade |
| `L_declarado` | m | comprimento informado ao "operador" |
| `ganho` | — | ganho exponencial na ponta |

### Solo

| Coluna | Unidade | Descrição |
|---|---|---|
| `solo_dominante` | — | tipo de solo com maior espessura no fuste |
| `n_camadas` | — | 1 (uniforme) a 4 |
| `perfil_solo` | — | camadas `tipo:z0-z1:Vs` separadas por `\|` |
| `ponta` | — | tipo de solo da ponta ou `rocha` |
| `vs_ponta` | m/s | V_s na ponta |
| `amort_novak` | — | redutor do amortecedor de Novak (calibração, ver [04](04_solo.md)) |
| `C_fuste_Z0` | — | amortecimento total do fuste / Z_0 → atenuação exp(−C_fuste_Z0) |

## 6.4 Reprodutibilidade

- A **semente mestre** (`--seed`, padrão 12345) define a ordem das classes, o plano Sobol, o
  split e a semente de cada estaca.
- A **semente da estaca** (`seed` no CSV) define o resto: o solo e os demais parâmetros
  aleatórios (fluxo `[seed, 0]`) e o ruído e os erros do operador de cada ensaio k (fluxo
  `[seed, 1, k]`).
- A mesma configuração, o mesmo N e a mesma semente dão **bit a bit** o mesmo banco,
  independentemente do número de processos. Isso é coberto pelo teste
  `test_reprodutibilidade_pela_semente`.

Para refazer uma estaca isolada, com todos os seus ensaios:

```python
import simulador_pit as sp, json
cfg = json.load(open("banco_pit/config.json")); cfg.pop("n_estacas")
plano = sp.planejar(sp.Config(**cfg), N_ESTACAS)       # o mesmo plano do banco
grupo, seed, classe, u, split = plano[GRUPO]
ensaios = sp.gerar_grupo((grupo, seed, classe, u, cfg, split))   # lista de (refl, sinal, rot)
```

## 6.5 Sugestões de uso

- **Classificação** em 5 classes (`y`), ou agrupada em íntegra / redução de Z / aumento de Z.
- **Regressão** de `beta_RG`, `z_rel_defeito` ou `severidade`.
- **Estratificação da avaliação** por `comp_sobre_lambda`, `C_fuste_Z0`, `snr_db` e
  `solo_dominante`, para mostrar **onde** o classificador falha.
- **Divisão treino/teste:** use a coluna `split`, que já é por estaca. **Nunca** sorteie a
  divisão por linha, porque os K ensaios da mesma estaca vazariam do treino para o teste.
  Para testar generalização, use os bancos `banco_ood_*` ([11](11_amostragem.md)) ou separe
  por solo (por exemplo, treine sem `argila_mole` e teste só nela).

## 6.6 Carregar no Python

```python
import simulador_pit as sp
tr = sp.carregar_banco("banco_pit", split="treino")              # X_refl, y, rot
va = sp.carregar_banco("banco_pit", split="val")
te = sp.carregar_banco("banco_pit", split="teste", tempo=True)   # + X_tempo
# todas as colunas do CSV (análises):
import pandas as pd; rot = pd.read_csv("banco_pit/rotulos.csv")
```
