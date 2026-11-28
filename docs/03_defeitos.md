# 03 — Defeitos

Código: `sortear_defeito`, `_janela`, `fatores_defeito`, `impedancia_defeito`, `faixa_beta`.

## 3.1 Ideia geral

Cada defeito altera uma ou mais propriedades da estaca num trecho de profundidade:

$$
A(z) = A_0\,f_A(z), \qquad E(z) = E_0\,f_E(z), \qquad \rho(z) = \rho_0\,f_R(z)
$$

Os multiplicadores usam uma **função de forma** w(z), que vale 1 dentro do defeito e 0 fora,
com uma **transição cossenoidal** de largura `transicao` nas bordas. Defeitos reais não têm
bordas perfeitamente retas, e a transição suaviza a reflexão.

Cada amostra tem **no máximo um defeito**. O centro do defeito é sorteado uniformemente entre
`z_min` = 0,5 m e 0,92·L.

## 3.2 Os quatro tipos

| Tipo | Multiplicadores | Severidade `sev` significa | Faixa de `sev` | Comprimento | Transição |
|---|---|---|---|---|---|
| **estricção** | f_A = 1 − sev·w | redução de área | 0,10–0,60 | 0,20–2,00 m | 0–35 % do comprimento |
| **bulbo** | f_A = 1 + sev·w | aumento de área | 0,15–1,00 | 0,20–2,00 m | 0–35 % |
| **trinca** | f_A = 1 − sev·w; f_R = 1/f_A | fração da seção fissurada | 0,30–0,95 | 3–30 mm (log-uniforme) | 0 |
| **junta fria** | f_E = 1 − sev·w; f_R = 1 − 0,08·sev·w | redução do módulo E | 0,20–0,70 | 0,05–0,40 m | 0–30 % |

### Detalhes e justificativas

- **Trinca:** só a parte não fissurada transmite esforço, por isso a área efetiva cai. Mas o
  concreto continua lá, então a **massa não muda**, e por isso f_R = 1/f_A (o produto ρ·A fica
  constante). A espessura é sorteada de forma **log-uniforme**, para que trincas de 3 mm e de
  3 cm apareçam com a mesma frequência.
- **Junta fria:** interrupção da concretagem, com contaminação (lama, nata, concreto
  segregado) numa faixa de alguns centímetros. Foi modelada como uma zona de **módulo
  reduzido**, com a densidade um pouco menor (até −8 % na severidade máxima).
- **Estricção e bulbo:** variação de área de trechos longos, típica de estacas moldadas in loco
  (desmoronamento, sobreconsumo de concreto, "cintura" no contato entre solos).

## 3.3 Razão de impedâncias (β de Rausche e Goble) e reflexão teórica

Como Z = A·√(E·ρ), a razão de impedâncias dentro do defeito é:

| Tipo | β = Z_d / Z_0 |
|---|---|
| estricção | 1 − sev |
| bulbo | 1 + sev |
| trinca | √(1 − sev) — EA cai, a massa não |
| junta fria | √((1 − sev)(1 − 0,08·sev)) |

O coeficiente de reflexão de velocidade para onda longa é R = (1 − β)/(1 + β) (capítulo 01).
As duas grandezas são gravadas: `beta_RG` e `R_teorico`. A faixa de β de Rausche e Goble vai
para `faixa_beta_RG`.

> **Atenção:** R é o valor para um defeito **longo** comparado ao pulso. Na trinca e na junta
> fria, a reflexão real é muito menor (ver `comp_sobre_lambda` e o capítulo 08).

## 3.4 Assinaturas

![Uma estaca por classe](../figs/exemplos_classes.png)

Os casos acima são os mesmos para todas as classes: L = 15 m, D = 0,5 m, argila rija, pulso de
1 ms, defeito com topo a 6 m. A curva cinza é o sinal ideal e a azul é o sinal com ruído e com
os erros de campo.

- **Estricção:** lobo positivo no topo e lobo negativo, mais forte, na base. A reflexão
  negativa da base soma com a parte transmitida.
- **Bulbo:** o espelho da estricção: negativo no topo e positivo na base.
- **Trinca de 2 cm e 85 %:** apenas uma pequena "quebra" positiva. É quase invisível com
  ruído.
- **Junta fria de 25 cm e −55 % de E:** lobo positivo moderado.

Duas observações físicas importantes para o classificador:

1. **Estricção, trinca e junta fria dão reflexões do mesmo sinal.** O que as distingue é a
   forma e a duração do lobo, e não o sinal. Quando o defeito é curto comparado ao pulso, elas
   podem ficar **fisicamente indistinguíveis**. Isso é uma limitação do ensaio, não do modelo.
2. **Mudanças de camada do solo também geram reflexões** (ver [04_solo.md](04_solo.md)). Elas
   funcionam como "falsos defeitos" e tornam o problema mais realista.

## 3.5 Varreduras

![Varreduras](../figs/varreduras.png)

- À esquerda: o lobo cresce de forma aproximadamente proporcional a R = (1 − β)/(1 + β).
- À direita: o mesmo bulbo, mais fundo, chega mais atenuado pelo solo. O ganho exponencial
  compensa só em parte.
