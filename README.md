# dados-sim-pit — simulador de PIT e banco de refletogramas sintéticos

> Série **artigos-dados** · pasta local `C:\Users\User\artigos-dados\dados-sim-pit` · situação em 06/12/2026: **banco de 300 000 sinais, CNN, método β e análise de detectabilidade prontos (resultados oficiais em 30/11); artigo a escrever**

## Tema

Simulador do **ensaio de integridade de baixa deformação (PIT)** em estacas, baseado na equação da onda 1D (Smith),
que gera **refletogramas sintéticos rotulados** de estacas íntegras e com defeito (estricção, bulbo, trinca, junta
fria), variando profundidade, severidade, solo e condições do ensaio. Serve para treinar e avaliar classificadores
automáticos de integridade e comparar com o **método β** de Rausche e Goble.

## Objetivos

- Gerar um banco grande e rotulado de refletogramas com física verificada.
- Treinar uma CNN 1D e comparar com Random Forest e com o método β.
- Medir o limite de detecção por tipo de defeito, severidade e espessura relativa ao pulso.
- Testar a generalização fora da distribuição (ruído, solo, geometria).

## Procedimento

1. Simulador 1D (`simulador_pit.py`) e validação física (`01_validar.bat`).
2. Banco de 100 000 estacas × 3 ensaios = 300 000 sinais e bancos fora da distribuição (`03_gerar_banco.bat`, `07_gerar_testes_ood.bat`).
3. Baseline Random Forest, curva de aprendizado e CNN 1D (`treinar_cnn.py`).
4. Método β e análise de detectabilidade (`metodo_beta.py`, `analise_detectabilidade.py`).

## Principais resultados até agora

- CNN: acurácia de 68,9 % em 5 classes e 81,5 % em 3 grupos (íntegra/redução/aumento); Random Forest 50,5 %.
- Índice de Youden: CNN 0,61; método β 0,39; Random Forest 0,26. Falso alarme em íntegras: 23 % (CNN) × 33 % (β).
- Bulbo é detectado em 97 %; trinca é o defeito mais difícil (recall 27 % em 5 classes).
- Fora da distribuição (ruído), a acurácia cai para 44,7 %.

## Organização do repositório

| caminho | conteúdo |
|---|---|
| `README.md` | introdução e rascunho do artigo |
| `ROADMAP.md, DECISOES.md` | etapas e o registro de decisões D01–D42 (+ organização) |
| `simulador_pit.py, treinar_cnn.py, metodo_beta.py, analise_detectabilidade.py` | código |
| `docs/` | capítulos 00–13 (fundamentos, modelo, defeitos, solo, sinal, banco, validação, resultados, referências) |
| `figs/` | figuras geradas pelos scripts |
| `figuras/` | figuras do artigo numeradas |
| `resultados_oficiais/` | métricas e relatórios oficiais |
| `dados/amostra_500/` | amostra pequena do banco |
| `tests/` | testes |
| `referencias/` | referências ABNT |
| `*.bat` | atalhos 00–11 e 99_github |

## Relação com outros repositórios

- **dados-sim-capwap**: mesma base de Smith (alta deformação).

---

# Rascunho do artigo — formato COBRAMSEG 2026

> Regras em [`docs/COBRAMSEG2026.md`](docs/COBRAMSEG2026.md): **4 a 8 páginas**, template oficial, sem divulgação comercial, resumo + abstract, referências ABNT. Texto entre **[colchetes]** indica o que falta escrever; o restante já é texto de rascunho a partir dos resultados do repositório.

**Tema do congresso sugerido:** Fundações / inteligência artificial em geotecnia

**Título:** Detecção de defeitos em estacas pelo ensaio PIT: rede neural treinada em 300 000 refletogramas sintéticos × método β

**Title:** Pile defect detection with low-strain integrity tests: neural network trained on 300,000 synthetic reflectograms versus the β method

**Autores:** [AUTORES — nome completo, filiação (instituição/empresa), cidade, e-mail; coautores, se houver]

## RESUMO

[RESUMO — um parágrafo com contexto, objetivo, método, principais números e conclusão; mesmo conteúdo do abstract; conferir o limite de palavras no template (sugestão: até 200 palavras)]

[Rascunho] Foram gerados 300 000 refletogramas sintéticos de estacas íntegras e com defeito pela equação da onda
unidimensional, variando o tipo, a profundidade e a severidade do defeito, o solo e as condições do ensaio. Uma rede
neural convolucional 1D acertou a classe em 68,9 % dos sinais de teste (cinco classes) e o grupo íntegra/redução/
aumento em 81,5 %, com índice de Youden de 0,61, contra 0,39 do método β de Rausche e Goble. Defeitos finos (trinca)
ficam perto do limite físico de detecção. Fora da distribuição de treino, com mais ruído, a acurácia caiu para 44,7 %.
[completar]

**PALAVRAS-CHAVE:** Ensaio de integridade; PIT; estacas; aprendizado profundo; método β.

## ABSTRACT

[ABSTRACT — tradução fiel do resumo para o inglês, depois que o resumo estiver fechado]

**KEYWORDS:** Integrity test; PIT; piles; deep learning; β method.

## 1 INTRODUÇÃO

[INTRODUÇÃO — o que colocar: uso do PIT, subjetividade da interpretação, objetivo; 0,6 página]

## 2 FUNDAMENTAÇÃO TEÓRICA

[FUNDAMENTAÇÃO — o que colocar: onda 1D, impedância, reflexões, método β; 0,8 página (resumir docs/01)]

## 3 METODOLOGIA

[METODOLOGIA — o que colocar: simulador, defeitos e solo (Tabela 1), banco e divisão, CNN, métricas; 1,5 página]

## 4 RESULTADOS E DISCUSSÃO

[RESULTADOS — o que colocar: Tabela de comparação dos métodos, Figs. 3–6, fora da distribuição; 3,2 páginas]

| métrica | método β | Random Forest | CNN |
|---|---|---|---|
| acurácia em 5 classes | — | 0,505 | 0,689 |
| acurácia em 3 grupos | 0,533 | 0,680 | 0,815 |
| falso alarme em íntegras | 0,331 | 0,548 | 0,229 |
| índice de Youden | 0,388 | 0,259 | 0,607 |

**Tabela 2.** Comparação dos métodos (30 000 sinais de teste).

![Fig. 4](figuras/Fig04_comparacao_metodos.png)

[completar]

## 5 CONCLUSÕES

[CONCLUSÕES — o que colocar: 3 a 4 conclusões; limitações (1D, sem dados reais); 0,4 página]

## AGRADECIMENTOS

[AGRADECIMENTOS — opcional; instituições, licenças de software, quem cedeu dados]

## REFERÊNCIAS BIBLIOGRÁFICAS

[REFERÊNCIAS — ABNT NBR 6023, ordem alfabética; só o que for citado no texto. Lista de trabalho em [`referencias/REFERENCIAS.md`](referencias/REFERENCIAS.md)]

## Orçamento de páginas (meta: 8 páginas no template)

| parte | páginas | figuras/tabelas |
|---|---|---|
| Título, resumo, abstract | 0,6 | — |
| 1 Introdução | 0,6 | — |
| 2 Fundamentação | 0,8 | — |
| 3 Metodologia | 1,5 | Tabela 1 |
| 4 Resultados | 3,2 | Figs. 3–6, Tabela 2 |
| 5 Conclusões | 0,4 | — |
| Referências | 0,9 | — |

