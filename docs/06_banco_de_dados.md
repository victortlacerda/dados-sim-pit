# 06 — Banco de dados

Gerado por `03_gerar_banco.bat` ou `python simulador_pit.py gerar --n N --saida banco_pit`.

## 6.1 Arquivos

| Arquivo | Conteúdo |
|---|---|
| `sinais.npz` | arrays numpy compactados (ver 6.2) |
| `rotulos.csv` | uma linha por amostra, na mesma ordem dos arrays (ver 6.3) |
| `config.json` | a `Config` completa usada: faixas, semente, discretização |
| `resultados_baseline/` | criada pelo `04_baseline.bat` (ver [08](08_resultados.md)) |

O banco de exemplo `dados/amostra_500/` (500 amostras, 100 por classe, semente 2026) está no
repositório para quem quer explorar sem gerar nada.

## 6.2 `sinais.npz`

| Chave | Forma | Tipo | Descrição |
|---|---|---|---|
| `X_refl` | (N, 512) | float32 | refletograma amplificado, normalizado pelo pico do impacto |
| `X_tempo` | (N, 1250) | float32 | velocidade normalizada **sem ganho**, 25 ms a 50 kHz |
| `y` | (N,) | int64 | classe (0 a 4) |
| `z_rel` | (512,) | float32 | eixo de `X_refl`: z / L_declarado, de 0 a 1,30 |
| `t` | (1250,) | float32 | eixo de `X_tempo`, em segundos |
| `classes` | (5,) | str | nomes das classes, na ordem do id |

## 6.3 `rotulos.csv` — dicionário de colunas

### Identificação

| Coluna | Unidade | Descrição |
|---|---|---|
| `id` | — | índice da amostra (= linha nos arrays) |
| `seed` | — | semente da amostra: refaz exatamente esta estaca |
| `classe` | — | `integra`, `estriccao`, `bulbo`, `trinca`, `junta_fria` |
| `classe_id` | — | 0 a 4 |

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

- A **semente mestre** (`--seed`, padrão 12345) define a ordem das classes e a semente de cada
  amostra.
- A **semente da amostra** (`seed` no CSV) define tudo o mais: estaca, solo, defeito, golpe,
  ruído e erros do operador.
- A mesma configuração e a mesma semente dão **bit a bit** o mesmo banco, independentemente do
  número de processos. Isso é coberto pelo teste `test_reprodutibilidade_pela_semente`.

Para refazer uma amostra isolada:

```python
import simulador_pit as sp, json
cfg = json.load(open("banco_pit/config.json"))
idx, refl, sinal, rot = sp.gerar_amostra((0, SEED_DA_LINHA, "trinca", cfg))
```

## 6.5 Sugestões de uso

- **Classificação** em 5 classes (`y`), ou agrupada em íntegra / redução de Z / aumento de Z.
- **Regressão** de `beta_RG`, `z_rel_defeito` ou `severidade`.
- **Estratificação da avaliação** por `comp_sobre_lambda`, `C_fuste_Z0`, `snr_db` e
  `solo_dominante`, para mostrar **onde** o classificador falha.
- **Divisão treino/teste** sempre estratificada pela classe. Para testar generalização, separe
  por solo (por exemplo, treine sem `argila_mole` e teste só nela).
