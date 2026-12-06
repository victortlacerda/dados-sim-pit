# Roadmap — dados-sim-pit

## Etapas (visão geral)

| # | etapa | situação | onde está |
|---|---|---|---|
| 1 | Simulador 1D e validação física | ✅ | `simulador_pit.py`, docs/02 e docs/07 |
| 2 | Banco de 300 000 sinais + bancos fora da distribuição | ✅ | docs/06 e docs/11 (dados fora do Git) |
| 3 | Baseline, curva de aprendizado e CNN 1D | ✅ | docs/08, docs/12, `resultados_oficiais/` |
| 4 | Método β e detectabilidade | ✅ | docs/13, `resultados_oficiais/relatorio_analise.md` |
| 5 | Validação com refletogramas reais | ⬜ | docs/09 |
| 6 | Rascunho do artigo | ⏳ | README |

## Próximos passos para fechar o artigo

- [ ] Escolher a mensagem principal (CNN × método β × limite físico de detecção).
- [ ] Validar com alguns refletogramas reais publicados.
- [ ] Escrever o texto e conferir as referências [conferir].

Legenda: ✅ feito · ⚠️ feito com pendência · ⏳ em andamento · ⬜ não iniciado

---

## Roadmap detalhado (histórico do projeto)

---

# 09 — Limitações e próximos passos

## 9.1 Limitações do modelo

Cada item abaixo é uma simplificação consciente. No artigo, todas devem ser declaradas.

| Limitação | Efeito | Possível melhoria |
|---|---|---|
| **1D** (ondas planas) | ignora a dispersão geométrica e os modos de seção em diâmetros grandes (D ≳ λ/4); o "modo de cabeça" só imita isso com ruído | comparar com elementos finitos axissimétricos (PLAXIS ou similar) em alguns casos |
| **Um defeito por estaca** | não representa defeitos múltiplos nem defeito combinado com variação de seção | opção de 2 defeitos com rótulo multirrótulo |
| **Trinca linear** | uma trinca aberta não transmite tração; o modelo trata a trinca como mola linear | mola com rigidez só à compressão (não linear) |
| **Solo de Novak simplificado** | amortecedor de alta frequência constante, sem dependência da frequência | funções de impedância completas de Novak, ou modelo de Smith para comparação |
| **`amort_novak` e `kfac` calibrados à mão** | afetam a atenuação e, portanto, a dificuldade do banco | calibrar com sinais reais e fazer análise de sensibilidade |
| **Sem bloco de coroamento** | o PIT é feito em estaca arrasada, sem bloco | — (fora do escopo) |
| **Martelo idealizado** | meio-seno perfeito, sem segundo golpe nem ricochete | sortear formas de pulso e golpes duplos |
| **Concreto homogêneo** | não há variação gradual de c ao longo da estaca (cura, segregação) | perfil aleatório suave de E(z) |
| **Faixas de solo genéricas** | não representam um sítio específico | carregar perfis reais (SPT → V_s por correlação) |

## 9.2 Validação externa (antes de publicar)

1. **Sinais reais**: um conjunto pequeno de refletogramas de estacas conhecidas (escavadas,
   ou com prova de carga e boletim de execução). Comparar visualmente e por ajuste de sinal.
2. **Software comercial**: comparar casos-padrão com um programa de PIT, se houver acesso.
3. **Calibração**: ajustar `amort_novak` e `kfac` para que a atenuação simulada bata com a
   observada.

## 9.3 Roteiro sugerido para o artigo

1. **Introdução**: o PIT, a subjetividade da interpretação e a falta de dados rotulados.
2. **Modelo**: equação da onda 1D (Smith), solo de Novak e Lysmer, defeitos, cadeia de
   processamento (capítulos 01 a 05).
3. **Verificação**: os testes do capítulo 07 e a comparação com sinais reais.
4. **Banco**: tamanho, distribuição dos parâmetros, onde baixar e como reproduzir.
5. **Classificadores**: método β clássico automático × Random Forest × CNN 1D
   ([13](docs/13_metodo_beta_e_detectabilidade.md)).
6. **Detectabilidade**: mapas de acerto por h/λ, C_fuste/Z_0 e SNR, e o limiar h/λ₅₀ por
   regressão logística ([13](docs/13_metodo_beta_e_detectabilidade.md)). Este é o resultado de maior
   valor prático.
7. **Discussão**: limites físicos do ensaio × limites do modelo.

## 9.4 Ideias de extensão

- Ensaio *cross-hole* (CSL) simulado no mesmo banco de defeitos.
- Modo de **alta deformação** com o solo de Smith, ligando ao ensaio de carregamento dinâmico
  (CAPWAP).
- Exportar os sinais em formato compatível com software de PIT, para inspeção por engenheiros.

