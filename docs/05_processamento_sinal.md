# 05 — Processamento do sinal

Código: `processar` e `passa_baixa`.

A simulação fornece a velocidade "verdadeira" da cabeça. Um classificador treinado só com
sinais perfeitos falharia em campo. Por isso, cada amostra passa por um **equipamento virtual**
e por um **operador virtual**, com as imperfeições típicas do ensaio.

## 5.1 Etapas, na ordem

| # | Etapa | Detalhe | Coluna gravada |
|---|---|---|---|
| 1 | reamostragem | interpolação linear para fs = 50 kHz | — |
| 2 | normalização | divide pelo pico do impacto (janela de 0 a 2T) | — |
| 3 | ruído branco | gaussiano, SNR sorteada entre 22 e 45 dB | `snr_db` |
| 4 | deriva de integração | a₁·τ + a₂·τ², com τ = t/t_fim, amplitude até 3 %. Representa o erro acumulado ao integrar a aceleração | `deriva` |
| 5 | modo de cabeça | senoide amortecida, f ≈ (0,5 a 0,9)·c/(πD), amplitude até 8 %, decaimento de 0,5 a 2 ms. Representa o sensor fora do centro e a vibração lateral da cabeça | `modo_cabeca` |
| 6 | passa-baixa | Butterworth de 4ª ordem, 4 kHz, fase zero; depois renormaliza | — |
| 7 | c assumido | c_ass = c·(1 + N(0; 0,05)) | `c_assumida` |
| 8 | L declarado | L_dec = L·(1 + N(0; 0,02)) | `L_declarado` |
| 9 | ganho exponencial | ver 5.2 | `ganho` |
| 10 | eixo de profundidade | z = c_ass·t/2, reamostrado em 512 pontos de z/L_dec = 0 a 1,30 | — |

As etapas 3 a 5 são aplicadas **antes** do filtro, como acontece no equipamento real.

## 5.2 Ganho exponencial

O operador amplifica o sinal ao longo do tempo para compensar a atenuação do solo. O simulador
imita um operador "razoável":

$$
G_{\text{ponta}} = \exp\!\left(\frac{C_{\text{fuste}}}{Z_0}\right)\cdot e^{\,\mathcal N(0;\,0{,}35)},
\qquad 1 \le G_{\text{ponta}} \le 80
$$

$$
g(t) = \exp\!\left[\ln G_{\text{ponta}}\cdot \operatorname{clip}\!\left(\frac{t-T}{t_{\text{ponta}}-T},\,0,\,1\right)\right],
\qquad t_{\text{ponta}} = \frac{2L_{dec}}{c_{ass}}
$$

- O ganho **começa depois do golpe** (t > T), para não distorcer o pulso inicial.
- O ganho **congela depois da ponta**. Sem isso, o trecho além da ponta explodia e dominava a
  escala do sinal (decisão registrada em [DECISOES.md](../DECISOES.md)).
- O termo aleatório lognormal representa a variação entre operadores.

![Processamento](../figs/processamento.png)

## 5.3 As duas saídas por amostra

| Saída | Forma | Eixo | Ganho | Uso típico |
|---|---|---|---|---|
| `X_refl` | 512 pontos | z/L_declarado de 0 a 1,30 | **com** ganho | o que o engenheiro vê; entrada principal do classificador |
| `X_tempo` | 1 250 pontos (25 ms a 50 kHz) | tempo absoluto | **sem** ganho | modelos que aprendem o próprio pré-processamento; estacas de comprimentos diferentes sem reescala |

Na `X_tempo`, estacas curtas terminam antes dos 25 ms (o resto é a resposta tardia) e as
longas podem ser cortadas. Para estacas de até cerca de 24 m, 25 ms cobrem 2L/c com folga.

## 5.4 Modo "ideal"

As funções aceitam `ruido=False`. Nesse modo as etapas 3, 4, 5, 7 e 8 são desligadas e o ganho
fica sem o termo aleatório. É o modo usado nas curvas cinza das figuras e na validação.
