# 07 — Validação

Rodar: `01_validar.bat` (relatório na tela) ou `05_testes.bat` (testes automáticos com pytest).
As funções ficam no fim de `simulador_pit.py`: `checar_ponta_livre`, `checar_sinais` e
`checar_convergencia`.

## 7.1 Chegada e amplitude da reflexão da ponta

**Caso:** L = 12 m, c = 4 000 m/s, solo praticamente nulo (V_s = 1 m/s, sem amortecedor), golpe
de 1 ms.

**Esperado:**

- chegada do pico em t = 2L/c = 6,000 ms (descontado o atraso de T/2 do pico do meio-seno);
- amplitude **2**, por causa da duplicação na cabeça livre (capítulo 01, seção 1.4).

**Obtido:** chegada em 6,000 ms (erro de 0,00 %) e amplitude 2,00. ✔

## 7.2 Sinal da primeira reflexão de cada defeito

**Caso:** L = 12 m, argila rija, `amort_novak` = 0,1, defeito com topo a 5 m, golpe de 1 ms.
Para isolar o defeito, compara-se o sinal da estaca defeituosa com o da íntegra
(Δv = v − v_íntegra) e mede-se o sinal do primeiro lobo de Δv após 2·z/c.

| Defeito | sev | comprimento | Esperado | 1º lobo obtido | R teórico (onda longa) | |
|---|---|---|---|---|---|---|
| estricção | 0,5 | 1,0 m | + | +0,197 | +0,333 | ✔ |
| bulbo | 0,8 | 1,0 m | − | −0,196 | −0,286 | ✔ |
| trinca | 0,9 | 2 cm | + | +0,055 | +0,519 | ✔ |
| junta fria | 0,6 | 30 cm | + | +0,094 | +0,237 | ✔ |

**Como ler:** a trinca tem R de onda longa alto (0,52), mas só 0,055 de reflexão real, porque
2 cm ≪ λ = 4 m (capítulo 01, seção 1.6). Os números da coluna "obtido" são o **início** do lobo
(o primeiro ponto acima de 30 % do máximo), e não o pico, então valem só pelo sinal.

## 7.3 Convergência da malha

**Caso:** estricção de 0,5 m com redução de 40 %. Compara-se a velocidade da cabeça com
dz = 4 cm e dz = 2 cm contra a referência com dz = 1 cm (diferença máxima, normalizada pelo
pico do impacto).

| dz | max \|v − v_ref\| |
|---|---|
| 4 cm | 0,0118 |
| **2 cm (padrão)** | **0,0039** |

O erro cai cerca de 3 vezes ao reduzir dz pela metade, o que é coerente com convergência de
ordem entre 1 e 2. O dz = 2 cm adotado tem erro abaixo de 0,4 %, bem menor que o ruído de
campo simulado (SNR ≥ 22 dB, ou seja, cerca de 8 %).

## 7.4 Testes automáticos (`tests/test_fisica.py`)

| Teste | O que garante |
|---|---|
| `test_ponta_livre_chega_em_2L_sobre_c` | 7.1, tempo |
| `test_ponta_livre_duplica_na_cabeca` | 7.1, amplitude |
| `test_sinal_das_reflexoes` | 7.2 |
| `test_convergencia_da_malha` | 7.3 |
| `test_reprodutibilidade_pela_semente` | mesma semente → mesma amostra, bit a bit |
| `test_coeficiente_reflexao_teorico` | fórmulas de β e R da seção 3.3 |
| `test_faixas_do_metodo_beta` | faixas de Rausche e Goble |
| `test_split_por_estaca_sem_vazamento` | nenhuma estaca em dois splits; classes e splits nas proporções certas |
| `test_sobol_dentro_das_faixas` | o plano Sobol respeita todas as faixas da `Config` |
| `test_realizacoes_mesma_fisica_ruido_diferente` | K ensaios: mesma estaca, ruídos diferentes |
| `test_laco_compilado_igual_ao_numpy` | versão numba do laço no tempo = versão numpy de referência |

Os testes da rede neural ficam em `tests/test_cnn.py`:

- formato das saídas;
- canal de posição;
- perda sem z na íntegra;
- normalizador ajustado só no treino;
- queda da perda num lote fixo;
- retomada de um treino concluído e arquivamento de resultados antigos em `_v1`.

A retomada **exata** depois de uma interrupção no meio do treino foi verificada à mão: um
treino interrompido por Ctrl+C após a 1ª época e retomado produziu histórico idêntico, bit a
bit, ao de um treino sem interrupção. Ver [12_treino_cnn.md, seção 12.9](12_treino_cnn.md).

Os testes do método β ficam em `tests/test_metodo_beta.py`:

- estaca íntegra ideal → íntegra;
- bulbo ideal → aumento, com β e topo corretos;
- estricção ideal → redução, pelo primeiro lobo;
- fórmula de Rausche e Goble num sinal construído à mão;
- remoção de tendência (tira a rampa e preserva a reflexão).

Resultado atual: **22 passed** (11 do simulador, 6 da rede e 5 do método β).

## 7.5 O que ainda não foi validado

- **Comparação com sinais reais de campo** ou com software comercial. É o passo mais importante
  antes de publicar ([09](09_limitacoes_e_proximos_passos.md)).
- **Calibração de `amort_novak` e `kfac`** com casos medidos.
