# 02 — Modelo numérico

Código: funções `montar_modelo` e `integrar` em `simulador_pit.py`.

## 2.1 Discretização (Smith, 1960)

A estaca de comprimento L é dividida em **n elementos** de comprimento dz ≈ 2 cm, que ligam
**n + 1 nós**. O nó 0 é a cabeça e o nó n é a ponta.

```
 F(t) ↓
  [m0]──k0──[m1]──k1──[m2]── … ──[mn]   ← nós (massas) e elementos (molas)
   │         │         │           │
  ks,cs     ks,cs     ks,cs      ks,cs + ponta (Lysmer)
   ⏚         ⏚         ⏚           ⏚     ← solo (mola + amortecedor) ligado ao terreno fixo
```

- **Mola do elemento i:** k_i (rigidez axial do trecho i).
- **Massa do nó j:** metade da massa de cada elemento vizinho.
- **Solo:** cada nó recebe a mola e o amortecedor do solo do seu comprimento tributário (dz nos
  nós internos e dz/2 nas extremidades).

Quando dz → 0, essa cadeia converge para a equação da onda do capítulo 01. A seção 7.3 mostra
a convergência.

## 2.2 Como o defeito entra: molas em série

Dentro de cada elemento, o código usa `n_sub` = 40 subpontos. A rigidez e a massa do elemento
são integradas assim:

$$
k_i = \left(\int_{\text{elem. } i} \frac{dz}{E(z)\,A(z)}\right)^{-1},
\qquad
m_i = \int_{\text{elem. } i} \rho(z)\,A(z)\,dz
$$

**Por que molas em série?** Um trecho axial é uma sequência de molas em série, e o que importa
é a **flexibilidade total**. Uma trinca de 5 mm dentro de um elemento de 2 cm não pode ser
representada "reduzindo a área do elemento inteiro": isso multiplicaria o efeito por 4. A
integral de dz/(EA) dá a flexibilidade exata do trecho, qualquer que seja a espessura do
defeito, e por isso **não é preciso refinar a malha** para defeitos finos.

## 2.3 Equação de movimento de cada nó

Com u e z positivos **para baixo**, e a compressão do martelo positiva:

$$
m_j\,\ddot u_j = k_j\,(u_{j+1}-u_j) \;-\; k_{j-1}\,(u_j-u_{j-1}) \;-\; k_{s,j}\,u_j \;-\; c_{s,j}\,\dot u_j \;+\; F(t)\,\delta_{j0}
$$

- O primeiro termo é o elemento de baixo, que, se estiver tracionado, puxa o nó para baixo.
- O segundo é o elemento de cima.
- k_s e c_s são o solo.
- F(t) só atua na cabeça (j = 0).

## 2.4 O golpe

Meio-seno de duração T, sorteada entre 0,5 e 1,5 ms (martelo de mão com ponteira plástica ou
de borracha):

$$
F(t) = \sin\!\left(\frac{\pi t}{T}\right), \quad 0 \le t < T; \qquad F = 0 \text{ depois}
$$

A amplitude é arbitrária (1 N), porque o sistema é linear e o sinal é normalizado depois.

## 2.5 Integração no tempo

O esquema é o **Euler simplético** (velocidade primeiro, depois deslocamento), com o
amortecedor tratado de forma **semi-implícita**:

$$
v^{n+1} = \frac{v^n + \Delta t\, f^n / m}{1 + \Delta t\, c_s / m},
\qquad
u^{n+1} = u^n + \Delta t\, v^{n+1}
$$

onde f^n reúne todas as forças, menos o amortecedor. Tratar o amortecedor de forma
semi-implícita evita instabilidade mesmo nos nós de ponta com amortecimento alto (rocha).

## 2.6 Passo de tempo

O esquema é estável se Δt < 2/ω_max, onde ω_max é a maior frequência natural da cadeia. Em vez
de calcular autovalores, usa-se o **limite de Gershgorin**, que é seguro (superestima ω_max):

$$
\omega_{\max}^2 \le \max_j\, \frac{2\,(k_{j-1} + k_j + k_{s,j})}{m_j},
\qquad
\Delta t = 0{,}9\cdot\frac{2}{\omega_{\max}}
$$

Para uma estaca uniforme, isso dá Δt ≈ 0,9·dz/c, ou seja, cerca de 4,5 µs para dz = 2 cm.

## 2.7 Duração da simulação

A simulação vai até o maior destes dois tempos: a janela fixa de 25 ms, ou o tempo necessário
para cobrir z/L = 1,30 mesmo com um erro de 3 desvios-padrão em c. A velocidade do nó 0 é
gravada a cada passo e reamostrada depois para 50 kHz ([05](05_processamento_sinal.md)).

## 2.8 Custo

Cada estaca exige de 5 000 a 11 000 passos de tempo sobre 300 a 1 200 nós. Há duas versões
do laço no tempo, com o **mesmo esquema numérico**:

| Versão | Função | Custo por estaca (física + 3 ensaios, por núcleo) |
|---|---|---|
| **compilada (numba)**, usada se o numba estiver instalado | `_laco_puro` → `_laco_rapido` | **~10 ms** |
| numpy, de referência | `_laco_numpy` | ~50 ms |

As duas dão o mesmo resultado até cerca de 10⁻¹³ (só muda a ordem das somas em ponto
flutuante), o que é garantido pelo teste `test_laco_compilado_igual_ao_numpy`. A versão numpy
fica como referência legível e como alternativa se o numba não instalar.

Cada ensaio extra sobre a mesma estaca custa só cerca de 2 a 3 ms, porque a física não é
refeita ([11_amostragem.md](11_amostragem.md)). O comando `gerar` paraleliza por estaca com
`multiprocessing`, mostra a cada parte o tempo decorrido e o tempo restante, e informa qual
versão do laço está em uso.

> Medido num servidor Linux. No Windows, o mesmo código rodou cerca de 7 vezes mais devagar
> por processo na versão numpy (20 000 estacas em 17 min com 7 processos), por causa do custo
> fixo de cada operação numpy. A versão compilada reduz justamente esse custo.
