# Comparação dos métodos e limite de detecção

Banco: `banco_pit` — split de teste, 30000 sinais. Gerado por `analise_detectabilidade.py` (ver docs/13).

## 1. Comparação dos métodos

| Métrica | Método β | Random Forest | CNN |
|---|---|---|---|
| Acurácia em 5 classes | — | 0.505 | 0.689 |
| Acurácia em 3 grupos (íntegra / redução / aumento) | 0.533 | 0.680 | 0.815 |
| Falso alarme em estacas íntegras | 0.331 | 0.548 | 0.229 |
| Defeitos apontados como defeito (qualquer tipo) | 0.719 | 0.807 | 0.837 |
| **Índice de Youden** (linha acima − falso alarme; 0 = acaso) | 0.388 | 0.259 | 0.607 |
| Detecção de redução de Z (estricção, trinca, junta) | 0.395 | 0.729 | 0.779 |
| Detecção de aumento de Z (bulbo) | 0.810 | 0.763 | 0.966 |
| MAE de β nos defeitos | 0.307 | — | 0.115 |
| Acerto da faixa de β (Rausche e Goble) | 0.396 | — | 0.505 |
| MAE da profundidade, defeitos detectados (m)¹ | 1.06 | — | 0.74 |

¹ Método β: comparado ao topo real do defeito (é o que a regra estima); CNN: comparada ao centro real (é o que ela aprendeu).

**Detecção no grupo certo, por classe original:**

| Classe | Método β | Random Forest | CNN |
|---|---|---|---|
| integra | 0.669 | 0.452 | 0.771 |
| estriccao | 0.637 | 0.881 | 0.980 |
| bulbo | 0.810 | 0.763 | 0.966 |
| trinca | 0.162 | 0.571 | 0.461 |
| junta_fria | 0.387 | 0.734 | 0.895 |

![Comparação](../figs/oficial_analise_comparacao.png)

## 2. Limite de detecção (regressão logística)

P(detecção) ajustada com variáveis padronizadas. Coeficiente maior em módulo indica variável mais influente. h/λ₅₀ é o h/λ com 50 % de chance de detecção, com as demais variáveis na mediana.

| Método | AUC | h/λ₅₀ | log10(h/λ) | \|R\| | SNR | C_fuste/Z0 | z/L |
|---|---|---|---|---|---|---|---|
| Método β | 0.794 | 0.068 | +1.29 | +0.42 | -0.03 | +0.07 | +0.08 |
| Random Forest | 0.736 | 0.002 | +0.73 | +0.40 | -0.16 | -0.22 | -0.05 |
| CNN | 0.930 | 0.005 | +2.22 | +0.93 | +0.35 | -0.23 | -0.13 |

![Detecção × variáveis](../figs/oficial_analise_detectabilidade.png)

![Mapa h/λ × |R|](../figs/oficial_analise_mapa_hl_R.png)

## 3. Limite físico × limite do modelo (CNN)

| Faixa de h/λ | Defeitos | Detectados pela CNN | Detectados pelo método β |
|---|---|---|---|
| 0 – 0.01 | 5895 | 0.455 | 0.160 |
| 0.01 – 0.03 | 1317 | 0.730 | 0.194 |
| 0.03 – 0.1 | 5178 | 0.921 | 0.417 |
| 0.1 – 0.3 | 6066 | 0.976 | 0.747 |
| 0.3 – 10 | 5544 | 0.988 | 0.735 |

**Dentro do grupo "redução" (defeitos detectados como redução pela CNN), qual tipo ela atribui?** Linhas: tipo real; colunas: tipo previsto.

| | estricção | trinca | junta fria |
|---|---|---|---|
| estriccao | 0.76 | 0.01 | 0.22 |
| trinca | 0.02 | 0.59 | 0.38 |
| junta_fria | 0.09 | 0.14 | 0.77 |

