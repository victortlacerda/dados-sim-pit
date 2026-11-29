# 08 — Resultados

## 8.1 Classificador de referência (baseline)

> Esta seção registra o **primeiro** baseline, feito antes do plano de amostragem do
> capítulo 11 (sorteio aleatório, sem ensaios repetidos, divisão por linha). Os resultados com
> o banco robusto, a curva de aprendizado e os testes fora da distribuição estão em
> [11_amostragem.md](11_amostragem.md).

**Configuração:**

- banco de 4 000 amostras (800 por classe, semente 12345, sorteio aleatório);
- divisão 75/25 estratificada;
- Random Forest com 300 árvores;
- entrada: `X_refl` bruto (512 pontos), sem nenhuma engenharia de atributos.

Rodar com `04_baseline.bat`.

| Classe | Precisão | Recall | F1 |
|---|---|---|---|
| integra | 0,352 | 0,445 | 0,393 |
| estriccao | 0,611 | 0,480 | 0,538 |
| bulbo | 0,713 | 0,645 | 0,677 |
| trinca | 0,310 | 0,360 | 0,333 |
| junta_fria | 0,288 | 0,255 | 0,271 |
| **acurácia** | | | **0,437** (acaso = 0,200) |

Matriz de confusão (linhas = classe real, colunas = prevista, 200 amostras por classe):

| | integra | estriccao | bulbo | trinca | junta_fria |
|---|---|---|---|---|---|
| **integra** | 89 | 5 | 8 | 60 | 38 |
| **estriccao** | 26 | 96 | 20 | 20 | 38 |
| **bulbo** | 17 | 20 | 129 | 18 | 16 |
| **trinca** | 74 | 12 | 8 | 72 | 34 |
| **junta_fria** | 47 | 24 | 16 | 62 | 51 |

## 8.2 Detectabilidade

![Detectabilidade](../figs/detectabilidade.png)

O gráfico mostra o recall de cada classe de defeito por tercil de severidade.

- **Estricção e bulbo:** o acerto **cresce com a severidade**, de cerca de 0,2 (acaso) a cerca
  de 0,8. É o comportamento esperado para defeitos longos, cuja reflexão é proporcional a R.
- **Trinca e junta fria:** o acerto fica **estável, perto do acaso (0,25–0,40), qualquer que
  seja a severidade**. O que limita não é a severidade, e sim a espessura comparada ao pulso
  (`comp_sobre_lambda` ≪ 1).

## 8.3 Interpretação

1. O bloco **íntegra × trinca × junta fria** concentra quase toda a confusão. Isso é
   coerente com a física: defeitos finos produzem reflexões menores que o ruído e que as
   reflexões das camadas de solo.
2. **Estricção × bulbo** se confundem menos do que deveriam, considerando que têm sinais
   opostos. O Random Forest sobre o vetor bruto não tem invariância à translação (o mesmo
   defeito em outra profundidade cai em outros atributos). **Uma CNN 1D deve resolver boa
   parte disso.**
3. Os 43,7 % são um **piso metodológico**, não o desempenho possível com este banco.

> **Resultado da CNN 1D:** ver [12_treino_cnn.md](12_treino_cnn.md), que cobre o experimento 1
> da tabela abaixo e parte dos experimentos 2, 4 e 6.

## 8.4 Próximos experimentos sugeridos (para o artigo)

| # | Experimento | Pergunta |
|---|---|---|
| 1 | CNN 1D em `X_refl` | quanto se ganha com invariância à translação? |
| 2 | recall por `comp_sobre_lambda`, `C_fuste_Z0`, `snr_db`, `L_D` | onde fica o limite de detecção do PIT? |
| 3 | tarefa de 3 classes (íntegra / redução de Z / aumento de Z) | a confusão é física ou do modelo? |
| 4 | regressão de `beta_RG` | o aprendizado de máquina estima β melhor que o método β clássico? |
| 5 | método β clássico aplicado ao banco | taxas de falso positivo e falso negativo (ver a crítica de 2022) |
| 6 | treino sem um tipo de solo, teste nele | generalização entre solos |
| 7 | variação de `amort_novak` | sensibilidade à calibração do solo |
