# 04 — Solo

Código: `SOLOS`, `ROCHA`, `sortear_solo` e o trecho de solo em `montar_modelo`.

## 4.1 Por que não o modelo de Smith?

No GRLWEAP e no CAPWAP, o solo é o de **Smith**: uma mola elastoplástica (o *quake* é o
deslocamento em que o solo plastifica) e um amortecedor proporcional à resistência (damping de
Smith J). Esse modelo foi feito para cravação e ensaio de carregamento dinâmico, ou seja, para
**alta deformação**.

No PIT, os deslocamentos são da ordem de micrômetros, muito menores que o quake (milímetros).
O solo **nunca plastifica**, e o que sobra do modelo de Smith é só a parte elástica. Por isso
foram usados os modelos clássicos de **interação solo-estaca em regime elástico**, que dão a
mola e o amortecedor a partir de propriedades medíveis do solo (G, ρ, ν).

## 4.2 Fuste: Novak

Por metro de fuste:

$$
k' = k_{fac}\cdot G, \qquad
c' = a_N \cdot 2\pi r\,\rho_s\,V_s, \qquad
G = \rho_s V_s^2
$$

- **Amortecedor:** c' = 2π r ρ_s V_s é o limite de **alta frequência** da reação do solo em
  estado plano de deformação (Novak, 1974; Novak, Nogami e Aboul-Ella, 1978). Fisicamente, é a
  energia irradiada como ondas de cisalhamento a partir do fuste. O modelo plano só é realista
  nas altas frequências, que é justamente a faixa do PIT (centenas de Hz a alguns kHz).
- **a_N** (coluna `amort_novak`, faixa de 0,15 a 0,40) é um **fator de calibração deste
  trabalho**, e não da literatura. Com a_N = 1, a ponta ficaria invisível em quase todos os
  solos já com L/D ≈ 20, o que não condiz com a prática, onde a ponta costuma ser vista até
  L/D da ordem de 20–30. A redução representa, de forma simplificada, o acoplamento imperfeito
  entre solo e estaca em baixa deformação (interface, zona amolgada). **No artigo, a_N deve
  ser apresentado como parâmetro calibrado, com análise de sensibilidade.**
- **k_fac = 2,75** é uma ordem de grandeza da parte real da rigidez de Novak. **Também deve
  ser conferido** com os gráficos de Novak (1974) ou calibrado com casos medidos antes de ser
  citado.

> **Não confundir:** `amort_novak` (solo) não tem relação com o **β de Rausche e Goble**
> (`beta_RG`, razão de impedâncias do defeito).

## 4.3 Ponta: análogo de Lysmer

A ponta é tratada como uma sapata circular rígida apoiada num semiespaço elástico (Lysmer e
Richart, 1966):

$$
k_t = \frac{4\,G\,r}{1-\nu}, \qquad c_t = \frac{3{,}4\,r^2\,\rho_s V_s}{1-\nu} = \frac{3{,}4\,r^2\sqrt{G\rho_s}}{1-\nu}
$$

A reflexão da ponta depende de c_t comparado a Z_0:

- c_t < Z_0: reflexão positiva (ponta "livre"). É o caso comum em solo.
- c_t > Z_0: reflexão negativa (ponta "presa"). Acontece em rocha rígida com diâmetro grande.

## 4.4 Tipos de solo

| Tipo | V_s (m/s) | ρ_s (kg/m³) | ν |
|---|---|---|---|
| argila_mole | 70–130 | 1 500–1 700 | 0,48 |
| argila_rija | 180–320 | 1 750–1 950 | 0,45 |
| silte | 130–250 | 1 650–1 850 | 0,40 |
| areia_fofa | 120–200 | 1 600–1 800 | 0,33 |
| areia_compacta | 250–420 | 1 850–2 050 | 0,30 |
| rocha (só na ponta) | 900–2 500 | 2 300–2 650 | 0,25 |

As faixas são valores típicos de bibliografia de dinâmica dos solos, adotados para gerar
variabilidade. **Não são correlações para projeto.**

## 4.5 Perfil

- **60 %** das estacas têm perfil **estratificado**, com 2 a 4 camadas e interfaces sorteadas
  entre 10 % e 95 % de L. Duas camadas seguidas podem ser do mesmo tipo com V_s diferente, o
  que acontece de fato em campo.
- **40 %** têm solo **uniforme**.
- **15 %** têm **ponta em rocha**. Nas demais, a ponta está no solo da última camada.
- `solo_dominante` é o tipo com maior espessura somada ao longo do fuste.
- `perfil_solo` registra cada camada no formato `tipo:z0-z1:Vs`.

Interfaces de camadas com rigidez muito diferente geram reflexões. Elas são, de propósito,
"falsos defeitos" no banco.

## 4.6 Dificuldade de cada caso

A coluna `C_fuste_Z0` = (∑ c_s ao longo do fuste) / Z_0 mede a atenuação de ida e volta,
exp(−C_fuste/Z_0) (capítulo 01, seção 1.7):

| C_fuste/Z_0 | Atenuação ida e volta | Leitura |
|---|---|---|
| 0,5 | 0,61 | ponta clara |
| 1,0 | 0,37 | ponta visível |
| 2,0 | 0,14 | ponta difícil, precisa de ganho alto |
| 3,0 | 0,05 | ponta praticamente perdida |

![Efeito do solo](../figs/efeito_solo.png)
