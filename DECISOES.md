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

### D24 — CNN 1D como modelo principal; Random Forest só como referência
**Data:** 2026-11-29
**Decisão:** o modelo do artigo é uma CNN 1D (`treinar_cnn.py`). O Random Forest fica como
baseline mínimo.
**Motivo:** a convolução reconhece o mesmo padrão em qualquer profundidade (invariância à
translação), e o Random Forest trata cada ponto do sinal como variável independente.
**Onde:** `treinar_cnn.py`; [docs/12](docs/12_treino_cnn.md).

### D25 — Canal de posição z/L na entrada
**Decisão:** a entrada tem 2 canais: o refletograma e a posição z/L de cada ponto.
**Motivo:** a convolução sabe "o quê", mas não "onde". O canal de posição permite estimar a
profundidade do defeito e reconhecer a ponta.
**Onde:** `tensor_entrada`; [docs/12, seção 12.2](docs/12_treino_cnn.md).

### D26 — Aprendizado multitarefa: classe + β + z/L
**Decisão:** três cabeças de saída com perda única CE + 2·MSE(β) + 2·MSE(z/L, só defeitos).
**Motivo:** obriga a rede a "medir" o defeito, e dá ao artigo respostas quantitativas (quanto
dano, no β de Rausche e Goble, e onde), além da classe.
**Onde:** `PITNet`, `perda_total`; [docs/12, seção 12.4](docs/12_treino_cnn.md).

### D27 — Arquitetura enxuta para CPU (passo 2 na entrada, 24→96 canais)
**Decisão:** 179 751 parâmetros, em vez de 334 567.
**Motivo:** medido: 3 vezes mais rápida em CPU (1 283 contra 439 sinais por segundo com 2
threads), sem perder resolução útil (0,5 % de L por ponto, contra cerca de 25 % de L do pulso).
O treino precisa caber num notebook sem placa de vídeo.
**Onde:** `PITNet`; [docs/12, seção 12.3](docs/12_treino_cnn.md).

### D28 — Seleção do modelo pela validação, com parada antecipada
**Decisão:** salvar só a época com a maior acurácia de validação e parar após 6 épocas sem
melhora. O split de teste é usado uma única vez, no fim.
**Motivo:** evitar escolher o modelo "olhando o teste", o que inflaria o resultado publicado.
**Onde:** `treinar`; [docs/12, seção 12.5](docs/12_treino_cnn.md).

### D29 — PyTorch (versão CPU) como dependência
**Decisão:** `torch>=2.2` no `requirements.txt`. No Windows, o pip instala a versão para CPU.
**Motivo:** é a biblioteca padrão de redes neurais em pesquisa e roda sem placa de vídeo. Os
testes da rede são pulados automaticamente se o torch não estiver instalado.
**Onde:** `requirements.txt`, `tests/test_cnn.py`.

### D30 — `99_github.bat` com confirmação e versão do GitHub prevalecendo na 1ª vez
**Decisão:** na primeira ligação, os arquivos do projeto são substituídos pela versão do GitHub
(com confirmação). Depois, nada é enviado sem um "S" explícito.
**Motivo:** a versão anterior fazia um reset "misto" na primeira vez. Se a pasta tivesse
arquivos de uma versão mais antiga, eles apareceriam como mudanças locais e um envio desfaria
no GitHub as atualizações mais recentes.
Também reconhece o caso em que os arquivos da pasta já são iguais à versão mais nova do GitHub
(cópia feita pelo Claude) e só atualiza o histórico local, sem tentar mesclar.
**Onde:** `99_github.bat`; [docs/00](docs/00_guia_rapido.md).

### D31 — Retomada exata do treino a cada época
**Data:** 2026-11-29
**Decisão:** `estado_treino.pt` (pesos, otimizador, agenda da taxa de aprendizado, histórico,
gerador aleatório) é salvo de forma atômica a cada época. Rodar de novo continua da época
seguinte.
**Motivo:** o primeiro treino no notebook parou depois de 22 de 30 épocas (cerca de 5 h), por
falta de RAM, e não podia ser continuado. Verificado: o resultado retomado é idêntico, bit a
bit, ao de um treino sem interrupção.
**Onde:** `treinar`; [docs/12, seção 12.9](docs/12_treino_cnn.md).

### D32 — Resultados antigos guardados em `_vN`; treino do artigo refeito do zero
**Decisão:** resultados que não podem ser continuados são movidos para `resultados_cnn_v1`,
`_v2`, …. O treino interrompido foi descartado como resultado final (sem "retomada aproximada").
**Motivo:** o resultado do artigo deve vir de um treino único e reproduzível. O usuário
autorizou recomeçar do zero.
**Onde:** `treinar`; `08_treinar_cnn.bat`.

### D33 — Registro em arquivo e proteção contra suspensão
**Decisão:** `treino.log` com data e hora de cada época, das métricas e de erros ou
interrupções. No Windows, `SetThreadExecutionState` impede a suspensão durante o treino.
**Motivo:** a causa da primeira interrupção não ficou registrada; só foi possível deduzi-la
pelos horários dos arquivos.
**Onde:** `log`, `impedir_suspensao`, `main`.

### D34 — Redução do uso de memória
**Decisão:** filtrar o split durante a leitura do CSV e das partes, normalizar sem cópia e
montar o canal de posição lote a lote.
**Motivo:** o treino com o banco padrão precisava de 5 a 6 GB e passou a precisar de cerca de
3 GB (medido: 1,6 → 1,1 GB com 72 000 sinais, dos quais 0,5 GB são do PyTorch).
**Onde:** `carregar_banco`, `Normalizador`, `com_posicao`; [docs/12, seção 12.9](docs/12_treino_cnn.md).

### D35 — `09_avaliar_cnn.bat`
**Decisão:** avaliar um modelo salvo sem treinar de novo, com relatório e gráficos completos.
**Motivo:** permitir avaliar o modelo da época 22 (em `resultados_cnn_v1`) e qualquer modelo
futuro.
**Onde:** `09_avaliar_cnn.bat`.

### D36 — Método β automático como referência da prática
**Data:** 2026-11-30
**Decisão:** implementar o método β de Rausche e Goble (1979) como algoritmo de leitura dos
mesmos refletogramas: pulso, localização da ponta, janela, remoção de tendência, primeiro
lobo, β = (1 − a/2)/(1 + a/2) e profundidade do topo.
**Motivo:** comparar a rede com "o que o engenheiro faz", de forma reproduzível e nos mesmos
sinais. Avaliado em 3 grupos, porque o método não distingue os tipos de redução.
**Onde:** `metodo_beta.py`; [docs/13, seção 13.1](docs/13_metodo_beta_e_detectabilidade.md).

### D37 — Parâmetros do método β calibrados no treino
**Decisão:** limiar, k da tendência e início da busca escolhidos numa grade de 135
combinações no split de treino. Avaliação só no teste e nos bancos OOD.
**Motivo:** comparação justa, com o mesmo protocolo da rede. Os ajustes feitos à mão durante o
desenvolvimento (remoção de tendência só depois do impacto e janela parando antes da ponta)
corrigiram falhas sistemáticas, vistas nos sinais ideais e na figura de exemplos, e estão
registrados na seção 13.1.
**Onde:** `calibrar`; `parametros.json`.

### D38 — Profundidade do método β comparada ao topo do defeito
**Decisão:** o método β é avaliado contra o topo real do defeito (o que a regra estima), e a
CNN contra o centro real (o que ela aprendeu).
**Motivo:** comparar cada método com o seu próprio alvo; comparar o método β com o centro
inflaria o erro dele em comp/2.
**Onde:** `metodo_beta.metricas`, `analise_detectabilidade.comparar`.

### D39 — Comparação em 3 grupos, índice de Youden e limiar h/λ₅₀
**Decisão:** além das 5 classes, reportar a acurácia em 3 grupos, o falso alarme, o índice de
Youden e a regressão logística da detecção (AUC, coeficientes padronizados, h/λ₅₀).
**Motivo:** separar a falta de detecção da confusão entre tipos de mesmo sinal, e não premiar
quem "detecta" à custa de falsos alarmes (o Random Forest).
**Onde:** `analise_detectabilidade.py`; [docs/13, seção 13.2](docs/13_metodo_beta_e_detectabilidade.md).

### D40 — `99_github.bat` junta as mudanças por commit e rebase
**Data:** 2026-11-30
**Decisão:** a sincronização passa a ser: baixar, registrar as mudanças locais num commit,
reaplicá-las sobre a versão do GitHub (rebase) e mostrar só o que sobrar. Sem "S", o commit é
desfeito e as mudanças ficam só na pasta. Num conflito real, tudo é desfeito.
**Motivo:** a versão da D30 falhava com "untracked working tree files would be overwritten"
quando a pasta tinha arquivos novos copiados pelo Claude e, ao mesmo tempo, uma diferença
legítima (figuras regeneradas no PC). O git recusava, mesmo com arquivos idênticos. Com o
commit e o rebase, arquivos idênticos se anulam. Testado aqui em três cenários: arquivos
copiados com figura regenerada, mudança local sem conflito e conflito real.
**Onde:** `99_github.bat`; [docs/00](docs/00_guia_rapido.md).

### D41 — Atualizar do GitHub como padrão; imagens não são copiadas pela ponte
**Data:** 2026-11-30
**Decisão:** o `99_github.bat` mostra as diferenças e oferece [A] atualizar do GitHub
(padrão), [E] enviar ou [C] cancelar. Em envios, conflitos só em `.png` ficam com a versão do
GitHub. O Claude não copia mais imagens para o PC pela ponte do app: elas chegam pelo
`99_github.bat` (opção A).
**Motivo:** a junção da D40 falhou com conflitos "add/add" nas figuras. A investigação, feita
reconstruindo aqui o commit do PC a partir dos objetos do git, mostrou que as PNGs gravadas
pela ponte do app ganham um bloco de metadados de proveniência (chunk `caBX`, 5 758 bytes): a
imagem é idêntica, mas os bytes não. Como na prática só o Claude altera os arquivos do
projeto, "atualizar do GitHub" é o caminho natural e não tem conflito.
**Onde:** `99_github.bat`; [docs/00](docs/00_guia_rapido.md).

### D42 — Resultados oficiais registrados no repositório
**Data:** 2026-11-30
**Decisão:** os relatórios e as métricas do treino oficial (notebook, banco padrão) e da
análise de detectabilidade foram copiados para `resultados_oficiais/`, e as figuras para
`figs/oficial_*.png`. Os números de desenvolvimento (servidor, 30 000 estacas) continuam
documentados à parte, como referência.
**Motivo:** os resultados do artigo precisam estar versionados e rastreáveis. As pastas
`resultados_*` locais ficam fora do Git e podem ser refeitas a qualquer momento.
**Onde:** `resultados_oficiais/`; [docs/12, seção 12.10](docs/12_treino_cnn.md);
[docs/13, seção 13.3](docs/13_metodo_beta_e_detectabilidade.md).

---

## Decisões de organização (06/12/2026)

### O01 — Estrutura padrão da série artigos-dados (README = introdução + rascunho do artigo; ROADMAP.md; DECISOES.md; docs/; figuras/; referencias/)
- **Por quê:** deixar todos os repositórios com a mesma cara e o artigo pronto para preencher no formato COBRAMSEG 2026
- **Onde:** raiz do repositório; regras em docs/COBRAMSEG2026.md

### O02 — O README técnico anterior foi preservado em docs/README_tecnico.md (links corrigidos)
- **Por quê:** o README da raiz passou a ser o texto do artigo; o manual de uso continua disponível
- **Onde:** docs/README_tecnico.md

### O03 — figuras/ guarda cópias numeradas na ordem do artigo; os scripts não foram alterados
- **Por quê:** organizar as imagens sem arriscar quebrar caminhos dos scripts já validados
- **Onde:** figuras/README.md (índice com legenda, origem e script) e organizar_figuras.py

### O04 — figuras/ com cópias das figuras oficiais de figs/
- **Por quê:** numeração do artigo sem mexer nos scripts
- **Onde:** figuras/README.md

