# 01 — Fundamentos do PIT

## 1.1 O ensaio

No **PIT** (*Pile Integrity Test*, ensaio de baixa deformação, ASTM D5882), um martelo de mão
golpeia a cabeça da estaca e um acelerômetro, colado na cabeça, registra a resposta. A
aceleração é integrada e vira **velocidade**. A onda de compressão desce pela estaca, sofre
reflexões em toda mudança de seção ou de material e na ponta, e volta à cabeça. O gráfico da
velocidade da cabeça em função da profundidade é o **refletograma**.

"Baixa deformação" quer dizer que as deformações são muito pequenas (da ordem de 10⁻⁶). Por
isso o concreto e o solo se comportam como **elásticos lineares**. Essa hipótese é a base de
todo o modelo deste repositório (ver [04_solo.md](04_solo.md)).

## 1.2 Equação da onda 1D

Chame de u(z, t) o deslocamento axial, com z medido para baixo a partir da cabeça. O
equilíbrio de uma fatia dz da estaca dá:

$$
\rho A\,\frac{\partial^2 u}{\partial t^2} \;=\; \frac{\partial}{\partial z}\!\left(E A\,\frac{\partial u}{\partial z}\right) \;-\; \underbrace{k'\,u \;-\; c'\,\frac{\partial u}{\partial t}}_{\text{reação do solo no fuste, por metro}}
$$

onde ρ é a massa específica do concreto, A a área da seção e E o módulo de elasticidade.
Sem solo e com seção uniforme, a equação vira a equação da onda clássica:

$$
\frac{\partial^2 u}{\partial t^2} = c^2\,\frac{\partial^2 u}{\partial z^2},
\qquad c = \sqrt{E/\rho}\quad(\approx 3\,600\text{–}4\,300\ \text{m/s no concreto})
$$

A solução de **d'Alembert** é a soma de uma onda que desce e outra que sobe, sem mudar de
forma:

$$
u(z,t) = f(z - ct) + g(z + ct)
$$

## 1.3 Impedância

Para uma onda que **desce**, a força normal (compressão positiva) e a velocidade da partícula
são proporcionais:

$$
F_{\downarrow} = Z\,v_{\downarrow}, \qquad F_{\uparrow} = -Z\,v_{\uparrow},
\qquad
Z = \frac{EA}{c} = A\sqrt{E\rho} = \rho\,c\,A \quad [\text{N·s/m}]
$$

**Z** é a **impedância** da seção. Tudo o que o PIT "vê" são **mudanças de Z**: de área
(estricção, bulbo), de módulo (junta fria, concreto ruim) ou de continuidade (trinca).

## 1.4 Reflexão e transmissão

Considere uma onda que desce de um trecho de impedância Z₁ para outro de impedância Z₂.
Impondo, na interface, a continuidade da velocidade e o equilíbrio de forças, obtém-se:

| Grandeza | Reflexão | Transmissão |
|---|---|---|
| velocidade | $R_v = \dfrac{Z_1 - Z_2}{Z_1 + Z_2}$ | $T_v = \dfrac{2Z_1}{Z_1 + Z_2}$ |
| força | $R_F = \dfrac{Z_2 - Z_1}{Z_1 + Z_2}$ | $T_F = \dfrac{2Z_2}{Z_1 + Z_2}$ |

**Regra prática da leitura do refletograma** (com a velocidade do impacto positiva):

| Situação | Z₂ em relação a Z₁ | Reflexão de velocidade |
|---|---|---|
| estricção, trinca, junta fria, concreto ruim | Z₂ < Z₁ | **mesmo sinal** do impacto (positiva) |
| bulbo, alargamento | Z₂ > Z₁ | **sinal oposto** (negativa) |
| ponta livre / solo mole | Z₂ → 0 | R_v = +1 |
| ponta engastada / rocha muito rígida | Z₂ → ∞ | R_v = −1 |

Um defeito de comprimento finito tem **duas** interfaces. Na estricção, por exemplo, o topo
dá um lobo positivo (Z cai) e a base dá um lobo negativo (Z volta a subir). É isso que aparece
na figura abaixo.

![Varreduras](../figs/varreduras.png)

**Duplicação na cabeça.** Depois do golpe, a cabeça é uma extremidade livre (Z₂ = 0). Uma onda
que chega de baixo é refletida com R_v = +1, e a velocidade medida é a soma da onda que chega
com a que é refletida, ou seja, **o dobro**. Assim, numa estaca sem solo e com ponta livre, a
reflexão da ponta aparece com **amplitude 2** em relação ao pico do impacto. O teste
`checar_ponta_livre` confere exatamente isso ([07_validacao.md](07_validacao.md)).

## 1.5 Tempo e profundidade

A onda vai até a profundidade z e volta: t = 2z/c. Então:

$$
z = \frac{c\,t}{2}, \qquad t_{\text{ponta}} = \frac{2L}{c}
$$

Em campo, c **não é medido**: é assumido (ou calibrado pela ponta, se ela aparece). Um erro de
5 % em c desloca todo o eixo de profundidade em 5 %. O simulador reproduz esse erro de
propósito ([05_processamento_sinal.md](05_processamento_sinal.md)).

## 1.6 Comprimento de onda e resolução

Um golpe de duração T gera um pulso de comprimento λ = c·T. Com T = 1 ms e c = 4 000 m/s,
λ = 4 m. Defeitos muito mais curtos que λ (uma trinca de 1 cm, uma junta fria de 10 cm)
refletem uma fração pequena do pulso, aproximadamente proporcional a h/λ, onde h é a espessura
do defeito. A reflexão de onda longa R_v é um **limite superior** que esses defeitos nunca
atingem. Por isso o banco registra `comp_sobre_lambda`: essa é uma das variáveis mais
importantes para explicar o desempenho dos classificadores ([08_resultados.md](08_resultados.md)).

## 1.7 Atenuação pelo solo

O amortecedor do solo no fuste (c' por metro) consome energia. Para um amortecimento fraco, a
amplitude decai como exp(−c'·z / 2Z) na ida. Na ida e volta até a ponta, o fator fica:

$$
\frac{A_{\text{ponta}}}{A_0} \approx \exp\!\left(-\frac{C_{\text{fuste}}}{Z_0}\right),
\qquad C_{\text{fuste}} = \int_0^L c'\,dz
$$

É por isso que, em solos rígidos e estacas esbeltas, a ponta "some". O operador compensa isso
com uma **amplificação exponencial** do sinal ao longo do tempo. O banco grava `C_fuste_Z0`, que
mede a dificuldade de cada caso.

![Efeito do solo](../figs/efeito_solo.png)

## 1.8 O método β de Rausche e Goble (1979)

Rausche e Goble (1979) propuseram quantificar o dano pela razão de impedâncias:

$$
\beta = \frac{Z_2}{Z_1} = \frac{1-\alpha}{1+\alpha}
$$

onde α é a amplitude da reflexão do dano dividida pelo **dobro** da amplitude do pulso inicial.
O fator 2 corrige a duplicação na cabeça da seção 1.4, então α corresponde ao R_v da tabela
acima. A classificação usual é:

| β | Faixa | Coluna `faixa_beta_RG` |
|---|---|---|
| 1,0 | uniforme | `uniforme` |
| 0,8 – 1,0 | dano leve | `dano_leve` |
| 0,6 – 0,8 | dano | `dano` |
| < 0,6 | ruptura | `ruptura` |
| > 1,0 | (aumento de seção; fora do escopo original) | `aumento` |

Neste banco, **β é conhecido exatamente** para cada estaca (coluna `beta_RG`), porque é um dado
de entrada da simulação. Isso permite testar o método β (que despreza o solo e supõe defeito
longo) contra um gabarito, como um dos eixos do artigo. Likins e Rausche (2014) revisam o
método. Um trabalho de 2022 (Allnamics, ver [10_referencias.md](10_referencias.md)) discute
falsos positivos e falsos negativos.

## 1.9 Ligação com Smith, GRLWEAP e CAPWAP

- **Smith (1960)** transformou a equação da onda numa cadeia de **massas concentradas e molas**
  e a resolveu passo a passo no tempo. Essa é a discretização usada aqui
  ([02_modelo_numerico.md](02_modelo_numerico.md)).
- **Goble, Rausche e Likins** construíram sobre essa base os métodos de ensaio dinâmico: o
  método Case, o **CAPWAP** (ajuste de sinais, Rausche, Moses e Goble, 1972) e o **GRLWEAP**
  (análise de cravabilidade). O modelo de solo deles é o de Smith: *quake*, resistência última
  R_u e amortecimento J_s, J_t.
- **Diferença intencional deste simulador:** o PIT é de **baixa** deformação. O solo não chega
  a sair do trecho elástico, então quake e R_u não influenciam o resultado. Por isso o solo é
  representado por molas e amortecedores elásticos (Novak no fuste, Lysmer na ponta), em vez do
  modelo de Smith, pensado para alta deformação. A discussão completa está em
  [04_solo.md](04_solo.md).
