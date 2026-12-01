# 12 — Treino da rede neural (CNN 1D)

Código: `treinar_cnn.py`. Rodar: `08_treinar_cnn.bat`, que também faz parte do
`RODAR_TUDO.bat`.

## 12.1 Por que uma CNN, e não o Random Forest?

O Random Forest (capítulo 08) trata os 512 pontos do refletograma como **512 variáveis
independentes**. Para ele, o ponto 200 não tem nenhuma relação com o ponto 201. Assim, uma
estricção a 5 m e a mesma estricção a 9 m são padrões **diferentes**, que precisam ser
aprendidos separadamente. Isso desperdiça dados e explica por que ele confunde estricção com
bulbo, que têm sinais opostos.

Uma **rede neural convolucional 1D** (CNN) desliza pequenos filtros (de 5 a 7 pontos) ao longo
do sinal. O mesmo filtro que reconhece "lobo positivo seguido de lobo negativo" funciona em
qualquer profundidade. Isso se chama **invariância à translação**, e é exatamente o que um
engenheiro faz ao ler um refletograma: procurar formas, onde quer que elas estejam.

## 12.2 Entrada

| Canal | Conteúdo | Por quê |
|---|---|---|
| 0 | refletograma `X_refl` (512 pontos, z/L de 0 a 1,30), com o corte em ±8 e dividido pelo desvio-padrão do treino | escala adequada para a rede; o desvio fica salvo com o modelo |
| 1 | a própria posição z/L de cada ponto (0 → 1,30) | a convolução não sabe **onde** está; este canal devolve essa informação, necessária para estimar a profundidade e para saber onde fica a ponta |

## 12.3 Arquitetura (`PITNet`)

```
entrada 2 × 512
 └─ convolução k=7, passo 2, 24 filtros, BN, ReLU             → 24 × 256
 └─ bloco residual  24 → 32  (conv k5, BN, ReLU, conv k5, BN, +atalho, ReLU, maxpool 2) → 32 × 128
 └─ bloco residual  32 → 48                                   → 48 × 64
 └─ bloco residual  48 → 64                                   → 64 × 32
 └─ bloco residual  64 → 96                                   → 96 × 16
 └─ pooling global: média e máximo ao longo do comprimento    → 192
 └─ dropout 0,2 → densa 128 → ReLU → dropout 0,2
     ├─ cabeça "classe": 5 valores (logits)  → íntegra / estricção / bulbo / trinca / junta fria
     ├─ cabeça "β":      1 valor             → β de Rausche e Goble
     └─ cabeça "z/L":    1 valor             → profundidade relativa do defeito
```

São **179 751 parâmetros**. O que cada peça faz:

- **BN** (*batch normalization*): mantém a escala dos valores estável entre as camadas, e o
  treino converge mais rápido.
- **Bloco residual**: a saída é "entrada + correção", e não uma transformação inteiramente
  nova. Isso facilita o treino de redes com várias camadas.
- **Maxpool 2**: divide o comprimento por 2. Cada camada seguinte "enxerga" um trecho maior do
  sinal; no fim, cada valor resume cerca de 1/16 da estaca.
- **Pooling global** (média e máximo): resume o sinal inteiro num vetor de tamanho fixo. O
  máximo captura "existe um lobo forte em algum lugar" e a média captura o comportamento geral.
- **Dropout**: desliga 20 % dos neurônios aleatoriamente durante o treino, o que reduz o
  sobreajuste.

**Escolha da largura (medida, 2 threads de CPU, lote de 256):**

| Variante | Parâmetros | Sinais por segundo (treino) |
|---|---|---|
| 32→128 canais, sem passo na entrada | 334 567 | 439 |
| 32→128 canais, passo 2 na entrada | 334 567 | 785 |
| **24→96 canais, passo 2 (adotada)** | **179 751** | **1 283** |
| 16→64 canais, passo 2 | 93 239 | 2 025 |

A variante adotada é 3 vezes mais rápida que a primeira, e a capacidade da rede continua
sobrando para o problema. O passo 2 na entrada não perde informação útil: depois dele, cada
ponto vale 0,5 % de L, enquanto o pulso ocupa cerca de 25 % de L.

## 12.4 Aprendizado multitarefa

A rede aprende três coisas ao mesmo tempo, com uma perda única:

$$
\mathcal L = \underbrace{\text{CE}(\text{classe})}_{\text{entropia cruzada}} \;+\; 2\cdot\text{MSE}(\beta) \;+\; 2\cdot\text{MSE}(z/L)_{\text{só defeitos}}
$$

- **Entropia cruzada** com *label smoothing* de 0,05: a rede é treinada para dar 95 % (e não
  100 %) à classe certa, o que evita excesso de confiança em sinais ambíguos (trinca fina
  versus íntegra, por exemplo).
- **β** (`beta_RG`): o mesmo β de Rausche e Goble (capítulo 01, seção 1.8). Na íntegra, β = 1.
- **z/L** (`z_rel_defeito`): só entra na perda para estacas com defeito. Na íntegra, a
  profundidade não existe (NaN) e é ignorada.

**Por que multitarefa?** As três tarefas usam a mesma informação (onde está a reflexão, qual o
sinal dela, qual o tamanho). Aprender β e z/L obriga a rede a "medir" o defeito, e não só a
reconhecer padrões, o que costuma melhorar a própria classificação. De quebra, o artigo ganha
duas respostas quantitativas: **quanto** dano e **onde**.

## 12.5 Procedimento de treino

| Item | Valor | Explicação |
|---|---|---|
| Otimizador | AdamW, decaimento de pesos 10⁻⁴ | padrão moderno; o decaimento de pesos limita pesos grandes (regularização) |
| Taxa de aprendizado | OneCycle, máximo 3·10⁻³, 15 % de aquecimento | sobe no início e desce até quase zero no fim: treino rápido e estável |
| Lote | 256 sinais | equilíbrio entre velocidade e estabilidade em CPU |
| Épocas | até 30 | uma época = o treino inteiro visto uma vez |
| **Parada antecipada** | 6 épocas sem melhorar a **acurácia de validação** | evita treinar além do ponto útil; o modelo salvo é sempre o da melhor época |
| Corte do gradiente | norma 5 | evita passos gigantes em lotes atípicos |
| Aumento de dados | ruído gaussiano de 0,02, só no treino | complementa os ensaios repetidos (capítulo 11, seção 11.4) |
| Semente | 0 | treino reproduzível na mesma máquina |

**Uso dos três splits** (capítulo 11, seção 11.5):

- `treino` ajusta os pesos;
- `val` escolhe a melhor época;
- `teste` é usado **uma única vez**, no fim, para o número que vai para o artigo;
- os bancos `banco_ood_*` medem a robustez.

## 12.6 Resultados (servidor de 2 núcleos)

**Configuração:**

- banco de 30 000 estacas × 3 ensaios (72 000 sinais de treino, 9 000 de validação e 9 000 de
  teste);
- bancos OOD de 2 000 estacas cada;
- semente mestre 12345.

Com o banco padrão de 100 000 estacas, espere resultados iguais ou melhores (capítulo 11).

**Treino:** 17 épocas em 16,9 min (cerca de 58 s por época). A parada antecipada atuou: a
melhor validação (0,665) foi na época 11.

![Curvas de treino](../figs/cnn_curvas_treino.png)

### CNN × Random Forest, mesmo banco e mesmo teste

| Conjunto | Random Forest (40 k sinais de treino) | **CNN 1D** | Ganho |
|---|---|---|---|
| teste (mesma distribuição) | 0,507 | **0,657** | +15,0 pontos |
| `ood_ruido` | 0,361 | **0,441** | +8,0 |
| `ood_geometria` | 0,441 | **0,638** | +19,7 |
| `ood_solo` | 0,477 | **0,621** | +14,4 |

**Recall por classe no teste:**

| Classe | Random Forest | **CNN** |
|---|---|---|
| íntegra | 0,471 | **0,872** |
| estricção | 0,629 | **0,711** |
| bulbo | 0,775 | **0,958** |
| trinca | **0,349** | 0,153 |
| junta fria | 0,311 | **0,591** |

![Matriz de confusão](../figs/cnn_matriz_confusao.png)

### β e profundidade (teste)

| Grandeza | Teste | `ood_ruido` | `ood_geometria` | `ood_solo` |
|---|---|---|---|---|
| MAE de β (só defeitos) | 0,146 | 0,240 | 0,158 | 0,164 |
| acerto da faixa de β | 0,446 | 0,328 | 0,444 | 0,423 |
| MAE de z/L | 0,095 | 0,164 | 0,103 | 0,105 |
| MAE de z (m) | 1,42 | 2,46 | 2,90 | 1,57 |

### Detectabilidade

![Detectabilidade](../figs/cnn_detectabilidade.png)

### Leitura dos resultados

1. **A CNN supera o Random Forest em todos os conjuntos**, com 15 pontos a mais no teste,
   usando 72 mil sinais de treino contra 40 mil do Random Forest. Essa diferença de volume não
   explica o ganho: pela curva de aprendizado, o Random Forest ganharia só uns 3 pontos com o
   dobro de dados ([11](11_amostragem.md)). O maior ganho é na geometria fora da distribuição
   (+19,7): a invariância à translação ajuda quando as estacas são mais longas que as do treino.
2. **Bulbo (0,96) e estricção (0,71) são quase resolvidos.** A maior parte dos erros de
   estricção vai para junta fria, que tem reflexão do mesmo sinal (capítulo 03, seção 3.4).
3. **A trinca fica abaixo do acaso e é prevista como íntegra.** Isso não é falha da rede, e sim
   **física**: o gráfico de detectabilidade mostra que todas as trincas do banco têm h/λ entre
   0,001 e 0,007, e nessa faixa a reflexão é menor que o ruído. O Random Forest "acerta" mais
   trincas (0,35) só porque chuta trinca com mais frequência, o que também derruba a precisão
   dele na classe íntegra.
4. **Existe um limiar de detecção nítido em h/λ:** junta fria e estricção passam de cerca de
   0,3 para mais de 0,7 de recall entre h/λ ≈ 0,02 e 0,2. **É o resultado central para o
   artigo:** um mapa quantitativo do que o PIT consegue ou não enxergar.
5. **Robustez:** o ruído forte é o pior caso (0,657 → 0,441), seguido do solo mais amortecido
   (0,621) e da geometria (0,638). Caminhos de melhoria: mais ensaios repetidos e aumento de
   dados com ruído mais forte no treino.
6. **β:** o erro médio de cerca de 0,15 é razoável, mas o acerto da faixa de Rausche e Goble
   (0,45) é baixo, porque as faixas são estreitas (0,2 de largura) perto do limiar entre "dano
   leve" e "uniforme". É uma questão a explorar no artigo, junto com o método β clássico.

### Implicação para o banco

Como as trincas de 3 a 30 mm são fisicamente invisíveis com pulsos de 0,5 a 1,5 ms, há duas
opções para o artigo:

- **Manter** a classe e apresentá-la como o caso-limite que o ensaio não resolve. É honesto e
  informativo.
- **Agrupar** trinca com íntegra numa tarefa "detectável × não detectável".

Uma decisão como essa deve ser registrada no `DECISOES.md` antes de mudar o banco.

## 12.7 Arquivos gerados

| Arquivo | Conteúdo |
|---|---|
| `modelo.pt` | pesos da melhor época, desvio de normalização, configuração e classes |
| `estado_treino.pt` | estado completo da última época (pesos, otimizador, agenda da taxa de aprendizado, histórico, gerador aleatório), para retomar |
| `treino.log` / `avaliacao.log` | registro com data e hora de cada época, das métricas e de qualquer erro |
| `historico.csv` | por época: perdas (total, classe, β, z), acurácia e erro médio absoluto de β e z/L na validação, taxa de aprendizado e tempo |
| `curvas_treino.png` | gráfico do histórico |
| `relatorio.txt`, `metricas.json` | métricas completas do teste e de cada banco OOD |
| `matriz_confusao.png` | matriz de confusão do teste, normalizada por linha |
| `detectabilidade.png` | recall por quintis de h/λ e de severidade, para cada tipo de defeito |
| `predicoes_teste.csv` | por sinal de teste: classe real e prevista, probabilidade, β e z/L reais e previstos |

Para só avaliar um modelo já treinado, sem treinar de novo, use `09_avaliar_cnn.bat` (ou
`09_avaliar_cnn.bat resultados_cnn_v1` para o modelo de outra pasta). Em linha de comando:

```
python treinar_cnn.py --avaliar resultados_cnn/modelo.pt --banco banco_pit --ood banco_ood_ruido
```

## 12.8 Como ler os resultados

- **Acurácia × F1 macro:** com classes balanceadas, os dois ficam próximos. O F1 macro pune
  classes com recall muito baixo.
- **MAE de β nos defeitos:** é o erro médio na razão de impedâncias. Um MAE de 0,10 quer dizer
  que um β real de 0,70 ("dano") é estimado, em média, entre 0,60 e 0,80.
- **Acerto da faixa de β:** compara a faixa de Rausche e Goble obtida do β previsto com a
  faixa verdadeira. Um β previsto a menos de 0,05 de 1,0 conta como "uniforme".
- **MAE de z:** o erro de localização do defeito, em z/L e em metros.
- **Detectabilidade × h/λ:** este é o gráfico central para o artigo, porque separa o que é
  limite físico do ensaio do que é limite do modelo.

## 12.9 Treinos longos: retomada, registro, memória e suspensão

Com o banco padrão (240 000 sinais de treino), cada época leva cerca de 13 minutos num notebook
com 8 threads, e o treino completo leva de 4 a 6 horas. Por isso há quatro proteções.

| Proteção | Como funciona |
|---|---|
| **Retomada exata** | A cada época, `estado_treino.pt` guarda pesos, otimizador, agenda da taxa de aprendizado, histórico e o estado do gerador aleatório, gravado de forma atômica. Rodar o mesmo comando de novo continua da época seguinte. Testado: o histórico de um treino interrompido e retomado é **idêntico, bit a bit,** ao de um treino sem interrupção. |
| **Nada é apagado** | Se a pasta tem resultados que não podem ser continuados (versão anterior do script, parâmetros diferentes ou `--recomecar`), eles são movidos para `resultados_cnn_v1`, `_v2`, … e o treino começa do zero. |
| **Registro em arquivo** | `treino.log` grava cada época com data e hora, as métricas finais e, se o programa cair, o erro completo. Também registra uma interrupção por Ctrl+C ou o fechamento da janela. O `.bat` copia o registro para `logs\treino_cnn.log`. |
| **Sem suspensão** | No Windows, o programa pede ao sistema para não entrar em suspensão enquanto treina (`SetThreadExecutionState`), e desfaz o pedido ao terminar. Isso **não** impede a suspensão ao fechar a tampa do notebook. |

**Memória.** O treino com o banco padrão usa **cerca de 3 GB de RAM**: uns 0,5 GB do
PyTorch, uns 2 GB dos sinais de treino e validação e o restante para a rede. Para chegar
nisso:

- `carregar_banco` filtra o split durante a leitura do CSV e de cada parte;
- a normalização é feita no próprio array, sem cópia;
- o canal de posição é montado lote a lote, em vez de duplicar o banco inteiro.

Medido em 72 000 sinais de treino: o pico caiu de 1,6 GB para 1,1 GB, dos quais 0,5 GB são só
do PyTorch. **Rode um treino de cada vez**: dois treinos pesados em paralelo (este e o de
taludes, por exemplo) podem esgotar a RAM.

**Pausa pelo console do Windows.** Clicar dentro da janela do cmd ativa o modo "Selecionar", e
o Windows **pausa** o programa até alguém apertar Esc. O `.bat` avisa isso na tela.

### Registro: primeiro treino no notebook (29/11/2026)

- **Banco:** padrão (100 000 estacas × 3 ensaios), 30 épocas, 8 threads.
- **Andamento:** das 11:00 às 15:53, 22 épocas, entre 12,5 e 13,5 min cada, sem pausas.
- **Interrupção:** o processo parou depois da época 22, por **falta de RAM**: outro treino
  pesado rodava ao mesmo tempo, e a versão do script na época ainda não tinha as reduções de
  memória acima. Também não havia retomada nem registro em arquivo, e foi esse episódio que
  motivou as proteções desta seção.
- **Modelo salvo (época 22):** validação de 0,692. Avaliado no conjunto de teste do banco de
  30 000 estacas (seção 12.6), que tem estacas nunca vistas por esse modelo:

| Conjunto | Acurácia | MAE de β (defeitos) | MAE de z |
|---|---|---|---|
| teste | **0,685** | 0,115 | 1,21 m |
| `ood_ruido` | 0,449 | 0,217 | 2,46 m |
| `ood_geometria` | 0,652 | 0,127 | 2,54 m |
| `ood_solo` | 0,628 | 0,139 | 1,42 m |

  Recall no teste: íntegra 0,79, estricção 0,75, bulbo 0,96, trinca 0,25 e junta fria 0,68.
  O banco maior melhorou todos os números em relação à seção 12.6 (0,657 → 0,685 no teste).

- **Decisão:** o treino será refeito **do zero** (os arquivos antigos ficam em
  `resultados_cnn_v1`), para que o resultado do artigo venha de um treino único e
  reproduzível, sem emendas.

## 12.10 Treino OFICIAL (notebook, 29–30/11/2026)

| Item | Valor |
|---|---|
| Banco | padrão: 100 000 estacas × 3 ensaios (240 000 sinais de treino, 20 000 de validação, 30 000 de teste) |
| Duração | 30 épocas em 3 h 42 min (cerca de 7 min por época, 8 threads), sem interrupções, com a versão de baixo consumo de memória |
| Melhor época | 29 (validação de 0,693). A validação estabilizou em cerca de 0,69 a partir da época 18 |
| Teste | **acurácia de 0,689**, F1 macro de 0,680 |
| β | MAE de 0,121 (0,115 só nos defeitos); acerto da faixa de β de 0,505 |
| Profundidade | MAE de 0,080 em z/L, cerca de 1,18 m |

| Conjunto | Acurácia | MAE de β (defeitos) | MAE de z |
|---|---|---|---|
| teste | **0,689** | 0,115 | 1,18 m |
| `ood_ruido` | 0,447 | 0,225 | 2,50 m |
| `ood_geometria` | 0,657 | 0,131 | 2,49 m |
| `ood_solo` | 0,640 | 0,133 | 1,37 m |

Recall no teste: íntegra 0,771, estricção 0,748, bulbo 0,966, trinca 0,274 e junta fria 0,686.

![Curvas do treino oficial](../figs/oficial_cnn_curvas_treino.png)

![Matriz de confusão oficial](../figs/oficial_cnn_matriz_confusao.png)

![Detectabilidade oficial](../figs/oficial_cnn_detectabilidade.png)

A comparação com o método β e com o Random Forest, e o limite de detecção, estão em
[13_metodo_beta_e_detectabilidade.md, seção 13.3](13_metodo_beta_e_detectabilidade.md).
