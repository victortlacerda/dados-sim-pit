# 13 — Método β automático e limite de detecção

Código: `metodo_beta.py` (passo 1) e `analise_detectabilidade.py` (passo 2).
Rodar: `10_metodo_beta.bat` e depois `11_analise_detectabilidade.bat`. O 11 roda o 10
sozinho, se ainda faltar.

Este capítulo responde às duas perguntas que fecham o artigo:

1. **A rede neural é melhor que a prática?** Comparação com o método β de Rausche e Goble
   (1979) aplicado nos mesmos sinais.
2. **O que é limite físico do ensaio e o que é limite do modelo?** Medido pela
   probabilidade de detecção em função de h/λ, |R|, ruído, solo e profundidade.

## 13.1 O método β automático (passo 1)

O método β é a referência da prática para quantificar dano em ensaios de integridade
(capítulo 01, seção 1.8). Para compará-lo com a rede **de forma justa e reproduzível**,
ele foi escrito como um algoritmo que lê cada refletograma do mesmo jeito que um engenheiro
leria. Ele recebe **o mesmo `X_refl`** que a rede.

| Etapa | O que faz | Por quê |
|---|---|---|
| 1. Pulso de impacto | acha o pico inicial e onde o sinal volta abaixo de 10 % dele; a largura w ≈ c·T/2 em z/L | é a "régua" do ensaio: reflexões têm largura da ordem de w |
| 2. Localizar a ponta | maior reflexão entre 0,85 e 1,25·L | o eixo usa c e L **estimados**; a ponta pode aparecer antes de L |
| 3. Janela de busca | de (início)·w até 0,75·w antes da frente da ponta (máx. 0,97·L) | o método β olha só o fuste; logo abaixo da cabeça fica a "zona cega" do PIT |
| 4. Remover tendência | subtrai, dentro da janela, uma média móvel de k·w | a resposta elástica do solo forma uma "bacia" larga depois do impacto, que o engenheiro desconta ao ler o sinal |
| 5. Primeiro lobo | primeiro trecho com \|v\| > limiar; o **sinal** dele dá o tipo | na estricção, o lobo da base (negativo) costuma ser **maior** que o do topo; vale o primeiro, como manda a teoria |
| 6. β | a = extremo do lobo; R_v = a/2; **β = (1 − R_v)/(1 + R_v)** | o fator 2 é a duplicação na cabeça livre (Rausche e Goble, 1979) |
| 7. Profundidade | z_topo ≈ z_pico − w/2 | o pico da reflexão chega meio pulso depois da frente dela |

Sem lobo acima do limiar, a estaca é classificada como íntegra, com β = 1. O método **não
distingue** estricção, trinca e junta fria (as três reduzem a impedância). Por isso é avaliado
em **3 grupos**: íntegra, redução de Z e aumento de Z.

**Calibração justa.** O limiar, o k da tendência e o início da busca são escolhidos no split
de **treino**, numa grade de 9 × 5 × 3 = 135 combinações. É o equivalente a "dar ao engenheiro a
experiência com estacas parecidas". A avaliação usa só o split de teste, o mesmo protocolo da
rede. Na calibração de referência foram escolhidos limiar 0,13, k = 3 e início em 1,25·w.

### Como o algoritmo chegou a essa forma

Durante o desenvolvimento, três versões foram descartadas. Elas estão registradas aqui porque
mostram a dificuldade real de automatizar a leitura do PIT.

1. **Sem remoção de tendência:** a "bacia" negativa do solo virava "aumento de impedância" em
   quase todas as estacas, inclusive nas íntegras (acurácia de cerca de 0,33).
2. **Média móvel no sinal inteiro, com o pico do impacto dentro:** a média contaminada criava
   lobos falsos no começo da janela. A remoção passou a ser feita só depois do impacto.
3. **Janela até 0,97·L fixo:** a frente da reflexão da ponta entrava na janela e virava
   "redução" (41 % de falsos alarmes). Com a ponta localizada pelo próprio sinal, os falsos
   alarmes caíram para 29 %.

![Exemplos do método β](../figs/beta_exemplos.png)

Na figura, a faixa cinza é a janela de busca, a curva azul é o sinal lido depois da remoção de
tendência, a linha laranja é o topo estimado e a tracejada é o topo real.

## 13.2 Análise de detectabilidade (passo 2)

O script junta as previsões dos três métodos **no mesmo conjunto de teste**:

- método β: `resultados_beta/predicoes_teste.csv`;
- Random Forest: `banco_pit/resultados_baseline/predicoes_teste.csv`;
- CNN: `resultados_cnn/predicoes_teste.csv`.

### Definições

| Termo | Definição |
|---|---|
| 3 grupos | íntegra; redução de Z (estricção, trinca, junta fria); aumento de Z (bulbo) |
| Detectado | defeito classificado no grupo certo |
| Falso alarme | estaca íntegra classificada como defeituosa |
| **Índice de Youden** | P(defeito apontado como defeito) − P(falso alarme). Vale 0 para o acaso e 1 para um método perfeito, e **penaliza quem "detecta" à custa de muitos falsos alarmes** |
| h/λ₅₀ | h/λ com 50 % de chance de detecção, pela regressão logística, com as demais variáveis na mediana |

### Regressão logística

$$
P(\text{detecção}) = \sigma\!\left(b_0 + b_1\,\widetilde{\log_{10}(h/\lambda)} + b_2\,\widetilde{|R|} + b_3\,\widetilde{\text{SNR}} + b_4\,\widetilde{C_{fuste}/Z_0} + b_5\,\widetilde{z/L}\right)
$$

O til indica variável padronizada (média 0, desvio 1), de modo que |b_i| compara diretamente a
influência de cada variável. A **AUC** mede o quanto essas variáveis físicas explicam o
acerto: 0,5 é o acaso e 1 é a explicação perfeita.

## 13.3 Resultados de referência (banco de 30 000 estacas × 3, servidor)

> Estes números vêm do banco e da rede da seção 12.6. Os resultados oficiais do artigo saem do
> banco padrão (100 000 estacas), rodando `10_` e `11_` no notebook. Eles ficam em
> `resultados_analise/relatorio_analise.md`.

### Comparação dos métodos (teste, 9 000 sinais)

| Métrica | Método β | Random Forest | **CNN** |
|---|---|---|---|
| Acurácia em 5 classes | — | 0,507 | **0,657** |
| Acurácia em 3 grupos | 0,553 | 0,682 | **0,780** |
| Falso alarme em íntegras | 0,287 | 0,529 | **0,128** |
| Defeitos apontados como defeito | 0,730 | 0,803 | 0,776 |
| **Índice de Youden** | 0,443 | 0,274 | **0,647** |
| Detecção de redução de Z | 0,408 | **0,722** | 0,691 |
| Detecção de aumento de Z (bulbo) | 0,829 | 0,775 | **0,958** |
| MAE de β nos defeitos | 0,301 | — | **0,146** |
| Acerto da faixa de β | 0,406 | — | **0,447** |
| MAE da profundidade (detectados) | 1,07 m (topo) | — | **0,88 m** (centro) |

![Comparação dos métodos](../figs/analise_comparacao.png)

**Fora da distribuição (método β, acurácia em 3 grupos):** ruído forte 0,420 (falso alarme de
0,885!), geometria 0,564 e solo 0,516. Os números da CNN estão na seção 12.6.

### Limite de detecção

| Método | AUC | **h/λ₅₀** | log10(h/λ) | \|R\| | SNR | C_fuste/Z0 | z/L |
|---|---|---|---|---|---|---|---|
| Método β | 0,798 | **0,057** | +1,30 | +0,43 | +0,01 | −0,03 | +0,04 |
| Random Forest | 0,748 | (0,003)² | +0,83 | +0,35 | −0,20 | −0,17 | −0,18 |
| **CNN** | **0,942** | **0,009** | +2,65 | +1,03 | +0,24 | −0,55 | −0,35 |

² Valor artificialmente baixo: o Random Forest "detecta" defeitos finos porque chuta
"defeito" em 53 % das estacas íntegras (veja o índice de Youden).

| Faixa de h/λ | Defeitos | CNN | Método β |
|---|---|---|---|
| < 0,01 | 1 752 | 0,288 | 0,175 |
| 0,01 – 0,03 | 444 | 0,565 | 0,180 |
| 0,03 – 0,1 | 1 530 | 0,866 | 0,446 |
| 0,1 – 0,3 | 1 923 | 0,970 | 0,761 |
| > 0,3 | 1 551 | 0,971 | 0,750 |

![Detecção × variáveis](../figs/analise_detectabilidade.png)

![Mapa h/λ × |R|](../figs/analise_mapa_hl_R.png)

**Dentro do grupo "redução"** (defeitos que a CNN detectou como redução), qual tipo ela
atribui:

| Real \ previsto | estricção | trinca | junta fria |
|---|---|---|---|
| estricção | **0,74** | 0,01 | 0,25 |
| trinca | 0,02 | **0,51** | 0,46 |
| junta fria | 0,13 | 0,14 | **0,72** |

## 13.4 Leitura dos resultados

1. **A rede supera a prática em tudo o que importa.**
   - Índice de Youden de 0,65, contra 0,44 do método β.
   - Menos da metade dos falsos alarmes (13 % contra 29 %).
   - Metade do erro em β (0,15 contra 0,30).
   - O método β é razoável para bulbos (0,83) e fraco para reduções de impedância (0,41).
2. **A rede enxerga defeitos cerca de 6 vezes mais curtos.** O h/λ₅₀ é de 0,009 contra 0,057.
   Entre h/λ = 0,01 e 0,1, a rede detecta de 57 % a 87 %, e o método β, de 18 % a 45 %.
3. **O limite físico existe e é o mesmo para todos.** Abaixo de h/λ ≈ 0,01 (trincas de mm),
   nenhum método passa de 30 %. Esse é o limite do **ensaio**: a reflexão de um defeito tão
   fino é menor que o ruído e que as reflexões das camadas de solo.
4. **Grande parte do "erro" em 5 classes não é falta de detecção.** De 5 classes para 3
   grupos, a CNN sobe de 0,657 para 0,780. A confusão restante fica **dentro** do grupo
   "redução": estricção × junta fria (25 %) e trinca × junta fria (46 %). As três têm reflexão
   do mesmo sinal; o que as separa é a forma do lobo, e para defeitos curtos ela é quase igual.
5. **O que influi na detecção, em ordem** (coeficientes da CNN): h/λ (+2,65) ≫ |R| (+1,03) >
   amortecimento do solo (−0,55) > profundidade (−0,35) > ruído (+0,24). Ou seja, a
   **geometria do defeito em relação ao pulso** domina, e o solo e a profundidade vêm depois.
6. **Para a prática:** um pulso mais curto (martelo mais leve ou ponteira mais dura) reduz λ e
   aumenta h/λ. É a recomendação física que sai deste mapa.

## 13.5 Limitações desta comparação

- O método β automático é **uma** implementação reproduzível da leitura manual, com três
  parâmetros calibrados. Um especialista humano experiente pode fazer melhor em casos
  individuais, por exemplo usando informação da obra. No artigo, isso deve ser dito
  explicitamente.
- O método foi criado para **redução** de impedância. Aplicado a bulbos (β > 1), ele está fora
  do escopo original.
- Todos os números são em sinais sintéticos. A validação com sinais reais é o próximo passo
  (capítulo 09).

## 13.6 Arquivos gerados

| Pasta | Arquivo | Conteúdo |
|---|---|---|
| `resultados_beta/` | `parametros.json` | parâmetros escolhidos e a grade completa de calibração |
| | `relatorio.txt`, `metricas.json` | métricas no teste e nos bancos OOD |
| | `predicoes_teste.csv`, `predicoes_<ood>.csv` | por sinal: grupo, β e topo do defeito, reais e estimados; amplitude do lobo e largura do pulso |
| | `exemplos.png`, `metodo_beta.log` | uma estaca por classe, como o método a leu; registro |
| `resultados_analise/` | `relatorio_analise.md` | **relatório pronto** com todas as tabelas e figuras (abre no navegador ou no VS Code) |
| | `metricas_analise.json` | as mesmas métricas, em formato de máquina |
| | `comparacao_metodos.png`, `detectabilidade_variaveis.png`, `mapa_hl_R.png` | figuras |
| | `analise.log` | registro |
