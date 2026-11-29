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

### D15 — Custo real de 50 ms por estaca (correção)
**Data:** 2026-11-28
**Decisão:** a documentação passou a usar cerca de 50 ms por estaca por núcleo.
**Motivo:** o valor anterior (20 ms) foi estimado num caso curto. A medição em 20 000 estacas
com L de 6 a 24 m deu 48 ms.
**Onde:** [docs/02, seção 2.8](docs/02_modelo_numerico.md); [docs/11, seção 11.7](docs/11_amostragem.md).

### D16 — Banco padrão de 100 000 estacas
**Decisão:** o plano padrão passou de 20 000 amostras para 100 000 estacas × 3 ensaios.
**Motivo:** a curva de aprendizado ainda sobe a cada vez que o treino dobra, até 16 000
sinais, e uma CNN precisa de mais dados que o Random Forest.
**Onde:** `03_gerar_banco.bat`, `RODAR_TUDO.bat`; [docs/11, seção 11.2](docs/11_amostragem.md).

### D17 — Amostragem Sobol embaralhada, separada por classe
**Decisão:** os 9 parâmetros contínuos principais vêm de um plano Sobol de baixa discrepância.
**Motivo:** com 9 dimensões, o sorteio aleatório deixa regiões mal cobertas, e o Sobol cobre o
espaço de forma quase uniforme com o mesmo custo. O D é escolhido entre os diâmetros válidos
para o L sorteado, em vez de rejeição.
**Onde:** `DIM_SOBOL`, `planejar`, `sortear_*`; [docs/11, seção 11.3](docs/11_amostragem.md).

### D18 — K ensaios por estaca, com divisão por estaca
**Decisão:** a física é resolvida uma vez e o equipamento e o operador virtuais rodam K vezes
(padrão K = 3). O split é sorteado por estaca (`grupo`).
**Motivo:** medido: de 1 para 2 ensaios, o acerto vai de 0,426 para 0,474, com custo extra de
cerca de 6 %. Sortear o split por linha vazaria a mesma estaca para o teste.
**Onde:** `gerar_grupo`, `planejar`; [docs/11, seções 11.4–11.5](docs/11_amostragem.md).

### D19 — Conjuntos de teste fora da distribuição
**Decisão:** perfis `ood_ruido`, `ood_geometria` e `ood_solo`, gerados à parte, que nunca entram
no treino.
**Motivo:** medir robustez, e não só o acerto nas condições do treino. Primeiro resultado:
0,426 → 0,326 com ruído forte.
**Onde:** `PERFIS`, `07_gerar_testes_ood.bat`, `baseline --ood`; [docs/11, seção 11.6](docs/11_amostragem.md).

### D20 — Gravação em partes, float16 e retomada
**Decisão:** o banco é gravado em partes de 2 000 estacas, com gravação atômica e retomada
automática. Os sinais vão em float16. O `config.json` impede misturar configurações na mesma
pasta.
**Motivo:** 300 000 sinais em float32 ocupariam cerca de 2 GB de RAM numa única matriz, e uma
geração longa precisa sobreviver a interrupções.
**Onde:** `cmd_gerar`, `carregar_banco`; [docs/06](docs/06_banco_de_dados.md).

### D21 — Curva de aprendizado como critério de suficiência
**Decisão:** comando `curva` e `06_curva_aprendizado.bat`, que dizem se mais dados ainda ajudam.
**Motivo:** responder "o banco é grande o bastante?" com medição, e não com opinião.
**Onde:** `cmd_curva`; [docs/11, seção 11.2](docs/11_amostragem.md).

### D22 — Laço no tempo compilado com numba
**Decisão:** o laço no tempo ganhou uma versão escrita elemento a elemento e compilada com numba
(`_laco_puro` → `_laco_rapido`). A versão numpy fica como referência e alternativa.
**Motivo:** no Windows, a versão numpy gerou só cerca de 20 estacas/s com 7 processos (o plano
de 100 000 estacas levaria cerca de 1 h 25 min). A compilação reduz o custo por estaca de cerca
de 52 ms para cerca de 10 ms (física + 3 ensaios). O resultado é idêntico até 10⁻¹³, garantido
pelo teste `test_laco_compilado_igual_ao_numpy`.
**Onde:** `integrar`; `requirements.txt`; [docs/02, seção 2.8](docs/02_modelo_numerico.md).

### D23 — Banco da versão 1 preservado como `banco_pit_v1`
**Decisão:** se o `03_gerar_banco.bat` encontrar um `banco_pit` no formato antigo, renomeia a
pasta para `banco_pit_v1` antes de gerar o novo banco.
**Motivo:** o formato novo (em partes) não pode misturar-se com o antigo, e nenhum dado do
usuário deve ser apagado sem pedido.
**Onde:** `03_gerar_banco.bat`.
