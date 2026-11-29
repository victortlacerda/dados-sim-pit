# 11 — Plano de amostragem para um banco de treino robusto

Este capítulo responde a duas perguntas: **quantos dados** e **como sorteá-los** para treinar
um modelo de aprendizado de máquina robusto, ou seja, um modelo que não só acerta no teste,
mas que continua acertando em condições que não viu no treino.

## 11.1 Resumo do plano

| Item | Valor padrão | Onde muda |
|---|---|---|
| Estacas simuladas (física) | **100 000** (20 000 por classe) | `03_gerar_banco.bat` (1º número) |
| Ensaios por estaca | **3** → **300 000 sinais** | `03_gerar_banco.bat` (2º número) |
| Amostragem | **Sobol embaralhado**, 9 dimensões, separado por classe | `--amostragem` |
| Divisão | **80 / 10 / 10 por estaca**, estratificada por classe | `Config.frac_val`, `frac_teste` |
| Testes fora da distribuição | 3 bancos de 5 000 estacas: ruído, geometria, solo | `07_gerar_testes_ood.bat` |
| Critério de suficiência | curva de aprendizado: dobrar o treino ganha menos de 1 ponto | `06_curva_aprendizado.bat` |
| Formato | partes de 2 000 estacas, float16, **retomável** | `--tam-parte`, `--float16` |

Para rodar tudo, use `RODAR_TUDO.bat`, que já usa esses valores.

## 11.2 Quanto dado? A curva de aprendizado

**Experimento:**

- banco de 20 000 estacas, Sobol, 1 ensaio por estaca;
- Random Forest com 200 árvores;
- treino com 1 k, 2 k, 4 k, 8 k e 16 k sinais;
- teste sempre no **mesmo** split de teste.

Para reproduzir: `gerar --n 20000` seguido de `curva`.

| Sinais de treino | 1 000 | 2 000 | 4 000 | 8 000 | 16 000 |
|---|---|---|---|---|---|
| **Acurácia** | 0,348 | 0,377 | 0,417 | 0,440 | **0,469** |
| recall íntegra | 0,46 | 0,39 | 0,40 | 0,42 | 0,48 |
| recall estricção | 0,40 | 0,40 | 0,52 | 0,53 | 0,59 |
| recall bulbo | 0,39 | 0,56 | 0,64 | 0,68 | 0,71 |
| recall trinca | 0,28 | 0,29 | 0,33 | 0,35 | 0,35 |
| recall junta fria | 0,21 | 0,23 | 0,20 | 0,22 | 0,20 |

Último dobro (8 k → 16 k): **+2,9 pontos percentuais**, veredito `MAIS DADOS AINDA AJUDAM`.
Estricção e bulbo ainda melhoram. Trinca e junta fria quase não saem do lugar, porque o limite
delas é físico (espessura muito menor que o comprimento de onda), e não falta de dados.

![Curva de aprendizado](../figs/curva_aprendizado.png)

**Leitura:** o acerto ainda sobe a cada vez que o treino dobra, sem sinal de estabilização. Em
outras palavras, **o modelo ainda tem fome de dados**. Uma rede neural (CNN 1D) tem muito mais
parâmetros que o Random Forest e costuma precisar de pelo menos uma ordem de grandeza mais
dados para atingir o próprio limite. Daí a escolha de **10⁵ estacas**: 20 000 por classe,
cobrindo 9 parâmetros contínuos, 5 tipos de solo, perfis em camadas e ponta em solo ou rocha.

**Regra prática:** depois de gerar o banco, rode `06_curva_aprendizado.bat`. Se a última linha
disser `MAIS DADOS AINDA AJUDAM`, gere um banco maior numa **pasta nova** (por exemplo,
`gerar --n 200000 --saida banco_pit_200k`). Não dá para "aumentar" um banco existente, porque o
plano Sobol e o split dependem de N.

## 11.3 Como sortear? Sobol em vez de aleatório puro

No sorteio aleatório puro, os pontos se aglomeram em algumas regiões e deixam buracos em
outras. Com 9 parâmetros, os buracos são grandes: há combinações (estaca curta, defeito raso e
pulso longo, por exemplo) que quase não aparecem. A **sequência de Sobol** é de **baixa
discrepância**: os pontos preenchem o hipercubo de forma quase uniforme, e cada parâmetro e
cada par de parâmetros fica bem coberto com o mesmo número de amostras.

**As 9 dimensões do plano** (`DIM_SOBOL` no código):

| u | Parâmetro | Faixa |
|---|---|---|
| 0 | L | 6–24 m |
| 1 | D | diâmetros comerciais válidos para o L sorteado (5 ≤ L/D ≤ 45) |
| 2 | c | 3 600–4 300 m/s |
| 3 | posição do centro do defeito | 0,5 m a 0,92·L |
| 4 | severidade | conforme o tipo (capítulo 03) |
| 5 | comprimento ou espessura | conforme o tipo (a trinca em escala log) |
| 6 | duração do golpe | 0,5–1,5 ms |
| 7 | `amort_novak` | 0,15–0,40 |
| 8 | transição do defeito | conforme o tipo |

- Um plano Sobol **separado para cada classe**, de modo que cada classe tem a sua cobertura
  uniforme.
- O plano é **embaralhado** (*scrambled* de Owen, `scipy.stats.qmc.Sobol`): mantém a
  uniformidade e permite estimar a variabilidade com sementes diferentes.
- Continuam aleatórios os parâmetros discretos ou secundários: o perfil de solo (número de
  camadas, cortes, tipos, V_s e ρ_s), a ponta em rocha, a densidade do concreto e todo o
  ruído.

Para comparar com o método antigo, use `--amostragem aleatoria`.

## 11.4 Vários ensaios por estaca (realizações)

Em campo, cada estaca recebe várias batidas, e cada uma dá um sinal ligeiramente diferente. O
simulador faz o mesmo: **resolve a física uma vez** (a parte cara, cerca de 50 ms) e repete K
vezes só o equipamento e o operador virtuais, que custam cerca de 3 ms cada. Mudam o ruído, a
deriva, o modo de cabeça, o c assumido, o L declarado e o ganho.

**Experimento** (8 000 estacas × 4 ensaios; mesmo teste com 1 ensaio por estaca do split de
teste):

| Treino | Sinais | Acurácia |
|---|---|---|
| 6 400 estacas × 1 ensaio | 6 400 | 0,426 |
| 6 400 × 2 | 12 800 | 0,474 |
| 6 400 × 4 | 25 600 | 0,485 |
| 3 200 × 2 (mesmo nº de sinais da 1ª linha, metade do custo) | 6 400 | 0,440 |

**Conclusões:**

1. Os ensaios repetidos ensinam o modelo a **ignorar o ruído**, o que é uma forma de *data
   augmentation* fisicamente fiel.
2. O ganho cai depois de K ≈ 3, então **K = 3** é o padrão.
3. Ensaios repetidos **não substituem** estacas novas: a 4ª linha é melhor que a 1ª, mas a
   diversidade física continua necessária.

**Vazamento.** Os K ensaios de uma estaca são quase iguais. Se um deles fosse para o treino e
outro para o teste, o modelo seria testado numa estaca que "já viu", e o acerto ficaria
inflado. Por isso a divisão é feita **por estaca**: todos os ensaios de um `grupo` vão para o
mesmo `split`. O teste `test_split_por_estaca_sem_vazamento` garante isso.

## 11.5 Treino, validação e teste

| Split | Fração das estacas | Uso |
|---|---|---|
| `treino` | 80 % | ajustar o modelo |
| `val` | 10 % | escolher hiperparâmetros e fazer parada antecipada (*early stopping*) |
| `teste` | 10 % | **medir uma vez só, no fim**. Nunca usar para decidir nada |

O split é sorteado por classe, então cada split tem as 5 classes nas mesmas proporções. Ele
fica gravado na coluna `split` de `rotulos.csv`.

## 11.6 Robustez: testes fora da distribuição (OOD)

Um bom acerto no split `teste` só mostra que o modelo funciona **nas mesmas condições do
treino**. O artigo fica muito mais forte se mostrar o que acontece fora delas.
`07_gerar_testes_ood.bat` gera três bancos que **nunca entram no treino**:

| Banco | Perfil | O que muda | Pergunta |
|---|---|---|---|
| `banco_ood_ruido` | `ood_ruido` | SNR de 12–22 dB (treino: 22–45), mais deriva e modo de cabeça, erro de c de 8 % | o modelo aguenta um ensaio ruim? |
| `banco_ood_geometria` | `ood_geometria` | estacas de 24–32 m (treino: 6–24), L/D até 60 | generaliza para estacas mais longas? |
| `banco_ood_solo` | `ood_solo` | `amort_novak` de 0,40–0,60 (treino: 0,15–0,40), 40 % de ponta em rocha | e se o solo atenuar mais do que o calibrado? |

O `04_baseline.bat` avalia automaticamente nesses bancos, se eles existirem.

**Primeiro resultado (teste rápido):** o Random Forest treinado com 8 000 sinais acerta 0,426
no teste normal e **0,326 no `ood_ruido`**. Isso mostra que o ruído forte derruba o modelo de
referência, e esse é um dos pontos que um modelo melhor (CNN, mais ensaios repetidos) precisa
resolver.

## 11.7 Custo e espaço em disco

**Tempo** (medições reais):

| Máquina | Laço | Ritmo medido | 100 000 estacas × 3 |
|---|---|---|---|
| servidor Linux, 2 núcleos | numpy | 8 000 estacas × 4 em 208 s | ~45 min |
| servidor Linux, 2 núcleos | **numba** | 4 000 estacas × 3 em 20 s | **~8 min** |
| notebook Windows do autor, 7 processos | numpy | 20 000 estacas × 1 em 1 005 s | ~1 h 25 min |
| notebook Windows do autor, 7 processos | **numba** | *a medir* | estimativa: 10 a 20 min |

Os .bat usam todos os núcleos menos um, e a geração mostra o tempo restante a cada parte
concluída. A geração pode ser interrompida a qualquer momento:
rodar de novo o mesmo comando pula as partes prontas (cada parte é gravada de forma atômica,
então nunca fica um arquivo pela metade).

**Disco** (float16, medido):

| Conteúdo | Por sinal | 300 000 sinais |
|---|---|---|
| `X_refl` + `X_tempo` + rótulos | ~4,5 kB | **~1,4 GB** |
| só `X_refl` + rótulos (`--sem-tempo`) | ~1,9 kB | ~0,6 GB |

**Memória RAM para treinar:** o `X_refl` de 300 000 sinais ocupa cerca de 600 MB em float32. O
`carregar_banco` lê só as colunas necessárias do CSV. Para análises com todas as colunas, use
`pandas.read_csv`.

## 11.8 O que ainda pode melhorar na amostragem

- **Amostragem adaptativa**: depois de um primeiro treino, gerar mais estacas onde o modelo
  erra, em geral perto do limiar de detecção (defeitos finos e pouco severos).
- **Defeitos múltiplos** e combinação de defeito com variação de solo na mesma profundidade.
- **Variar a forma do golpe** e simular golpe duplo (hoje só o ruído varia entre os ensaios
  repetidos; o golpe é o mesmo).
