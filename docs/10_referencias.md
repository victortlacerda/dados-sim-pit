# 10 — Referências

Para cada referência, a coluna "Usado para" diz o que foi tirado dela. As marcadas com
**[conferir]** foram citadas de memória e precisam ter volume e páginas confirmados antes de
entrar num artigo.

| Referência | Usado para |
|---|---|
| **Smith, E. A. L. (1960).** Pile-driving analysis by the wave equation. *Journal of the Soil Mechanics and Foundations Division*, ASCE, 86(SM4), 35–61. **[conferir]** | discretização da estaca em massas e molas e integração no tempo (capítulo 02) |
| **Rausche, F., Moses, F. e Goble, G. G. (1972).** Soil resistance predictions from pile dynamics. *JSMFD*, ASCE, 98(SM9), 917–937. **[conferir]** | origem do CAPWAP; contexto (capítulo 01) |
| **Rausche, F. e Goble, G. G. (1979).** Determination of pile damage by top measurements. *Behavior of Deep Foundations*, ASTM STP 670, 500–506. | **método β**: β = Z₂/Z₁ = (1 − α)/(1 + α); colunas `beta_RG` e `faixa_beta_RG` |
| **Rausche, F., Goble, G. G. e Likins, G. E. (1985).** Dynamic determination of pile capacity. *Journal of Geotechnical Engineering*, ASCE, 111(3), 367–383. **[conferir]** | contexto: métodos Case e CAPWAP |
| **Likins, G. E. e Rausche, F. (2014).** Pile damage prevention and assessment using dynamic monitoring and the Beta Method. ASCE Geotechnical Special Publication. **[conferir nº da GSP e páginas]** | revisão do método β |
| **Allnamics (2022).** Validity of the Beta Method to determine pile damage. Artigo de congresso, Zenodo, registro 7148261. **[conferir autores]** | crítica ao método β: falsos positivos e falsos negativos (capítulo 08, experimento 5) |
| **Novak, M. (1974).** Dynamic stiffness and damping of piles. *Canadian Geotechnical Journal*, 11(4), 574–598. **[conferir]** | modelo de fuste em estado plano de deformação; ordem de grandeza de `kfac` |
| **Novak, M., Nogami, T. e Aboul-Ella, F. (1978).** Dynamic soil reactions for plane strain case. *Journal of the Engineering Mechanics Division*, ASCE, 104(4), 953–959. | amortecedor do fuste c' = 2π r ρ_s V_s (limite de alta frequência) |
| **Lysmer, J. e Richart, F. E. (1966).** Dynamic response of footings to vertical loading. *JSMFD*, ASCE, 92(1), 65–91. | ponta: k_t = 4Gr/(1 − ν), c_t = 3,4 r² √(Gρ)/(1 − ν) |
| **ASTM D5882.** Standard Test Method for Low Strain Impact Integrity Testing of Deep Foundations. ASTM International. **[usar a edição vigente]** | definição do ensaio (capítulo 01) |

## Parâmetros sem fonte bibliográfica (calibração deste trabalho)

| Parâmetro | Valor | Motivo |
|---|---|---|
| `amort_novak` | 0,15–0,40 | manter a ponta visível até L/D ≈ 20–30, como na prática (capítulo 04) |
| `kfac` | 2,75 | ordem de grandeza; conferir com Novak (1974) |
| faixas de V_s e ρ_s por solo | tabela do capítulo 04 | valores típicos para gerar variabilidade |
| faixas de severidade e de comprimento dos defeitos | tabela do capítulo 03 | cobrir de defeitos sutis a graves |
| SNR, deriva, modo de cabeça, erros de c e de L | capítulo 05 | ordens de grandeza de campo |
