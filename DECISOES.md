# Registro de decisões

Cada entrada diz **o que** foi decidido, **por que** e **onde** está no código ou na
documentação. As entradas estão em ordem cronológica.

---

### D01 — Modelo 1D de massas e molas (Smith) em vez de diferenças finitas na EDP
**Data:** 2026-11-28
**Decisão:** discretizar a estaca como uma cadeia de massas concentradas e molas.
**Motivo:** é a formulação clássica de Smith (1960), base do GRLWEAP e do CAPWAP, fácil de
explicar e de auditar. Ela converge para a equação da onda (seção 7.3).
**Onde:** `montar_modelo`, `integrar`; [docs/02](docs/02_modelo_numerico.md).

### D02 — Rigidez por molas em série (integral de dz/EA)
**Decisão:** calcular a rigidez de cada elemento pela flexibilidade integrada em 40 subpontos.
**Motivo:** representar trincas de 3 mm com elementos de 2 cm sem refinar a malha.
**Onde:** `montar_modelo`; [docs/02, seção 2.2](docs/02_modelo_numerico.md).

### D03 — Solo elástico de Novak e Lysmer em vez do solo de Smith
**Decisão:** fuste com k' = kfac·G e c' = a_N·2πrρV_s; ponta com o análogo de Lysmer.
**Motivo:** o PIT é de baixa deformação, então o quake e a resistência última do modelo de
Smith não influenciam. Novak e Lysmer partem de propriedades medíveis do solo.
**Onde:** `montar_modelo`; [docs/04](docs/04_solo.md).

### D04 — Redutor `amort_novak` (0,15–0,40) no amortecedor de Novak
**Decisão:** multiplicar o amortecedor teórico por um fator sorteado.
**Motivo:** com o valor teórico integral, a ponta ficava invisível já com L/D ≈ 20 em quase
todos os solos, o que contraria a prática. **É calibração deste trabalho, sem fonte
bibliográfica.** Deve ser objeto de análise de sensibilidade no artigo.
**Onde:** `Config.amort_novak`; [docs/04, seção 4.2](docs/04_solo.md).

### D05 — Passo de tempo por Gershgorin e amortecedor semi-implícito
**Decisão:** Δt = 0,9·2/ω_max, com ω_max limitado por Gershgorin; amortecedor tratado de forma
semi-implícita.
**Motivo:** estabilidade garantida em qualquer combinação de defeito e solo, sem calcular
autovalores.
**Onde:** `montar_modelo`, `integrar`; [docs/02, seções 2.5–2.6](docs/02_modelo_numerico.md).

### D06 — Imperfeições de campo no sinal
**Decisão:** ruído branco, deriva de integração, modo de cabeça, erro em c (5 %) e em L (2 %),
ganho variável entre operadores.
**Motivo:** um classificador treinado com sinais perfeitos não generaliza para o campo.
**Onde:** `processar`; [docs/05](docs/05_processamento_sinal.md).

### D07 — Ganho exponencial automático baseado em C_fuste/Z0
**Decisão:** G na ponta = exp(C_fuste/Z0), com variação lognormal de 35 %, limitado a [1, 80].
**Motivo:** imitar um operador que amplifica o necessário para enxergar a ponta.
**Onde:** `processar`; [docs/05, seção 5.2](docs/05_processamento_sinal.md).

### D08 — Ganho congelado depois da ponta
**Decisão:** o ganho para de crescer em t = 2L_dec/c_ass.
**Motivo:** na primeira versão, o ganho continuava crescendo e o trecho além da ponta chegava
a valores muito altos, dominando a escala do vetor de entrada do classificador.
**Onde:** `processar` (`np.clip(..., 0, 1)`).

### D09 — Correção do critério de validação do sinal da reflexão
**Decisão:** medir o sinal do **início** do primeiro lobo de Δv, e não o maior pico.
**Motivo:** na estricção, o lobo negativo da base do defeito é maior que o lobo positivo do
topo. O critério antigo pegava o lobo errado e acusava falha numa física que estava correta.
**Onde:** `checar_sinais`; [docs/07, seção 7.2](docs/07_validacao.md).

### D10 — Correção da impedância da trinca: β = √(1 − sev)
**Decisão:** a razão de impedâncias da trinca passou de (1 − sev) para √(1 − sev).
**Motivo:** na trinca, EA cai por (1 − sev), mas a massa não muda. Como Z = √(EA·m'), a
impedância cai com a raiz. A versão anterior gravava um `R_teorico` errado para as trincas.
A simulação em si **não** foi afetada, porque o erro estava só no rótulo.
**Onde:** `impedancia_defeito`; [docs/03, seção 3.3](docs/03_defeitos.md).

### D11 — β de Rausche e Goble como rótulo; renomeação do redutor do solo
**Decisão:** a coluna `Zd_Z0` passou a se chamar `beta_RG`, e foi criada a coluna
`faixa_beta_RG` (uniforme / dano leve / dano / ruptura / aumento). O antigo "beta" do solo
passou a se chamar `amort_novak`.
**Motivo:** ligar o banco à teoria de Goble, Rausche e Likins (o método β), permitir regressão
de β e evitar confusão entre dois "betas" com significados diferentes.
**Onde:** `faixa_beta`, `gerar_amostra`; [docs/01, seção 1.8](docs/01_fundamentos_pit.md).

### D12 — Análise de detectabilidade no baseline
**Decisão:** o `baseline` grava o relatório, as predições do conjunto de teste e o gráfico de
recall por tercil de severidade.
**Motivo:** o número de acurácia sozinho esconde o resultado principal: defeitos finos não
melhoram com a severidade.
**Onde:** `cmd_baseline`; [docs/08](docs/08_resultados.md).

### D13 — Automação por .bat e ambiente virtual próprio
**Decisão:** arquivos `00_` a `05_`, `RODAR_TUDO.bat` e `99_github.bat`, todos usando um `.venv`
dentro da pasta. Os textos dos .bat ficam sem acentos.
**Motivo:** pedido de automação máxima no Windows. O `.venv` isola as bibliotecas. Sem acentos,
o cmd não tem problema de codificação.
**Onde:** raiz; [docs/00](docs/00_guia_rapido.md).

### D14 — Bancos grandes fora do Git
**Decisão:** `banco_pit/` fica no `.gitignore`; só a amostra de 500 vai para o repositório.
**Motivo:** os arquivos são grandes (cerca de 6,5 MB por 1 000 amostras) e o banco é
reproduzível bit a bit pela semente.
**Onde:** `.gitignore`; [docs/06, seção 6.4](docs/06_banco_de_dados.md).
