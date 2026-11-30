# Metas e indicadores do CD

> *EN summary: single source of truth for the DC's KPIs: two years of history, market reference
> (WERC DC Measures, best 20% of respondents) and targets. Every other file links here instead of
> repeating numbers. Targets are proposals by the analyst; Six Sigma is a direction, not a target.*

Este é o **único lugar** do projeto com metas. README, relatórios, POPs e painel apontam para cá.

## Como ler

- **Ano 1** = nov/2024 a out/2025. **Ano-base** = nov/2025 a out/2026 (os últimos 12 meses).
- **Mercado** = referência externa (pesquisa WERC DC Measures, centros de distribuição dos EUA com
  respondentes voluntários; "melhores 20%" é o grupo de melhor desempenho). Mostra onde o CD está,
  **não é meta automática**.
- **Objetivo final** = aonde o CD quer chegar. É uma direção de melhoria, como o Seis Sigma (3,4 defeitos
  por milhão), e não um compromisso com data.
- **Meta 12 meses** = compromisso do próximo período.
- **Regra usada:** objetivo final = nível dos melhores 20% do mercado; meta de 12 meses = metade do caminho
  entre o ano-base e o objetivo. Onde não há referência de mercado, o objetivo é a proposta que já existia
  nas Fases 4 a 10 e a mesma regra vale. Essas propostas foram escolhas do Claude e **ainda vão ser analisadas**.
- Dados simulados em escala 10%. Valores em R$ são estimativas.

## 1. Atendimento ao cliente

| Indicador | Ano 1 | Ano-base | Mercado | Objetivo final | Meta 12 meses |
|---|---|---|---|---|---|
| **Ruptura** (% das unidades pedidas e não entregues; fill rate = 100% − ruptura) | 7,2% | 7,6% | melhores 20%: até 0,2% (pedidos atendidos > 99,8%) [1] | ≤ 0,2% | **3,9%** |
| Ruptura, itens A | 6,8% | 7,3% | | ≤ 0,2% | **3,7%** |
| Ruptura, itens B | 8,0% | 7,9% | | ≤ 0,2% | **4,0%** |
| Ruptura, itens C | 9,6% | 10,1% | | ≤ 0,2% | **5,2%** |
| Ruptura, seco | 9,2% | 9,4% | | ≤ 0,2% | **4,8%** (+ meta específica do Fornecedor 004, § 6) |
| Ruptura, resfriado | 4,0% | 4,7% | | ≤ 0,2% | **2,5%** |
| Ruptura, congelado | 0,6% | 1,3% | | ≤ 0,2% | **0,7%** |
| Linhas de pedido com corte | 8,0% | 8,4% | | acompanhamento | acompanhamento |
| Pedido completo (≥ 98% das unidades) | 55,7% | 55,5% | melhores 20%: > 99,56% [1] | 99,56% | **77,5%** |
| Entrega no prazo (% dos pedidos) | 98,0% | 88,5% | melhores 20%: > 99,48% [1] | 99,48% | **94,0%** |
| **OTIF** (completo **e** no prazo) | 54,7% | 50,0% | os dois componentes acima | ≈ 99,0% | **≈ 73%** (produto das duas metas) |
| OTIF, lojas (B2B) / e-commerce | 24,6% / 68,7% | 18,0% / 63,0% | | acompanhamento | acompanhamento |
| Ciclo do pedido, lojas / e-commerce (dias do pedido à entrega) | 2,6 / 3,1 | 2,7 / 3,4 | sem referência comparável (o WERC mede em horas) | acompanhamento | acompanhamento |
| Pedidos de dezembro separados na noite prevista | | 19% (dez/2025; a simulação dá 17%) | | 90% (o critério usado nas simulações da Fase 6) | **54%** |

**Ruptura:** unidades pedidas e não entregues, de qualquer causa. Item zerado e sem pedido não conta.
A referência do mercado mede pedidos atendidos, não unidades; serve como ordem de grandeza.

## 2. Estoque

| Indicador | Ano 1 | Ano-base | Mercado | Objetivo final | Meta 12 meses |
|---|---|---|---|---|---|
| Acuracidade de inventário (% endereços sem divergência) | 96,1% | 95,8% | melhores 20%: ≥ 99,5% [2] | 99,5% | **98,5%** (exceção à regra, ver abaixo) |
| Erro da previsão de venda por item (A / B / C) | a medir (Fase 4, problema 1) | | sem referência pública confiável | a definir | a definir |
| Giro de estoque (vezes por ano, a custo) | 45,6 | 53,4 | sem referência confiável para CD de alimentos | a definir (Fase 4, problema 2) | a definir |
| Cobertura de estoque (dias) | 8,0 | 6,8 | | a definir | a definir |
| Ocupação média dos porta-paletes (com transbordo) | 79,8% | 77,0% | mediana 85,7% (2022) [3] | acompanhamento | acompanhamento |
| Dias com transbordo por ano (resfriado / seco / congelado) | 94 / 85 / 72 | 81 / 52 / 62 | melhores 20% usam 100% da capacidade no pico [1] | 0 | **40 / 26 / 31** |
| Saída do lote que vence primeiro (FEFO, % das unidades) | 84,4% nos 24 meses | | sem referência pública | 99% | **91,7%** |

**Exceção à regra:** a regra daria 97,7% de acuracidade. Mantive 98,5% porque o programa de inventário cíclico
da Fase 9 (cerca de R$ 120 mil por ano) já foi dimensionado para esse nível, e ele é mais exigente que a regra.

Ocupação média alta **não** é meta: o problema é o transbordo no pico (ocupação acima de 100%).

## 3. Recebimento e fornecedores

| Indicador | Ano 1 | Ano-base | Mercado | Objetivo final | Meta 12 meses |
|---|---|---|---|---|---|
| Doca até o estoque (horas, mediana) | 0,9 | 0,9 | melhores 20%: < 3,1 h [4] | manter abaixo de 3,1 h | manter |
| Paletes resfriados acima de 30 min na doca | 23,8% | 27,1% | sem referência pública | 5% | **16,1%** |
| Paletes congelados acima de 15 min na doca | 58,7% | 62,7% | sem referência pública | 5% | **33,9%** |
| Espera p90 da carreta resfriada no pátio (min) | | 348 (Fase 10, não recalculado) | | 240 | **294** |
| Exceções aceitas na doca sem registro de quem autorizou | | sem medição | | 0 | 0 |
| Paletes recusados no recebimento | 8,8% | 8,1% | | acompanhamento | acompanhamento |
| Pedidos de compra recebidos no prazo | 56,9% | 57,5% | o WERC 2026 lista o indicador entre os 12 principais, sem valor público [4] | acompanhamento | acompanhamento |

## 4. Perdas

| Indicador | Ano 1 | Ano-base | Mercado | Objetivo final | Meta 12 meses |
|---|---|---|---|---|---|
| Perda por frio (a custo, % da receita do frio) | | 4,1% (2,5% sem a falha de janeiro) | supermercados, congelados: 1,8% a 2,0% de quebras e perdas [5] | 1,0% | **2,6%** |
| Resfriado / congelado (perda por frio sem janeiro) | | 1,1% / 5,7% | | acompanhamento | acompanhamento |
| Perda total (% das unidades expedidas) | 1,2% | 2,2% | | acompanhamento | acompanhamento |
| Unidades vencidas (% das expedidas) | 0,22% | 0,10% | | acompanhamento | acompanhamento |

## 5. Produtividade, qualidade do processo e custo

| Indicador | Ano-base | Mercado | Objetivo final | Meta 12 meses |
|---|---|---|---|---|
| Linhas por hora no e-commerce | 35 (Fase 10, ainda não analisado por mim) | melhores 20%: 70 ou mais [6] | 70 | **52** |
| % das visitas de separação atendidas na face de picking | 26% (Fase 10, idem) | sem referência pública | 85% | **55,5%** |
| Erros de putaway por mil paletes, turno 2 / turno 1 | ~20 / 6,5 (diário, entrada 12) | sem referência pública | menos de 2 | **11** (turno 2) |
| Custo por pedido das lojas | R$ 499 (Fase 10, idem) | sem referência pública | | −10% |
| Custo por unidade no e-commerce | R$ 1,87 (Fase 10, idem) | sem referência pública | | −25% |

## 6. Meta específica: Fornecedor 004

O Fornecedor 004 (seco) tem uma meta própria, **fora da regra geral**, por causa do impacto financeiro:
ele gera R$ 22,3 milhões de margem em 24 meses (escala 10%, estimativa), mas o corte em excesso nos
produtos dele custa até R$ 5,0 milhões dessa margem (valor máximo). Um único fornecedor pesa o suficiente
para ter acompanhamento separado.

| Indicador | Hoje | Meta |
|---|---|---|
| Corte (unidades pedidas e não entregues) nos produtos do 004 | 22,3% (24 meses) | cerca de 10% |

Ação, dono e prazo: [`plano_fornecedor_004.md`](plano_fornecedor_004.md). A ruptura do seco (§ 1) inclui
o 004; a meta específica acompanha o fornecedor separadamente.

## 7. Simulado de recall

Indicadores do simulado semestral de recall (notebook 09b). Hoje o resultado já atinge todos os níveis.

| Indicador | Resultado nos dados | Objetivo final |
|---|---|---|
| Balanço de massa | 100% nos dois recalls | 100% |
| Tempo para listar os clientes atingidos | segundos (consulta por lote no banco) | até 4 horas |
| Endereços com o lote identificados para bloqueio | 100% | 100% |

## Contexto do varejo brasileiro (não comparável diretamente)

A ruptura **na gôndola** dos supermercados ficou em torno de 11% a 12% em 2025 e 2026 (Índice de Ruptura
Neogrid) [7]. Ela mede a falta na loja, não no CD, por isso não entra nas tabelas.

## Fontes

1. WERC DC Measures 2020, via [Yale: Top 12 distribution center metrics](https://s3.amazonaws.com/scg-lm/pdfs/yale_wp_Top_12_distribution_center_metrics_021021.pdf).
2. WERC DC Measures 2025, via [Yale: Top 12 DC metrics (infográfico)](https://www.yale.com/globalassets/coms/yale/north-america/documents/white-papers/snack-drawer/YALE-1520_WERC-DC-Metrics-infographic.pdf).
3. WERC DC Measures 2022, mediana citada por [KSP 3PL](https://ksp3pl.com/ksp-blog/3pl-fulfillment-statistics) (fonte secundária).
4. WERC DC Measures 2026, via [Yale: Improving DC metrics](https://www.yale.com/4a4034/globalassets/coms/yale/north-america/documents/white-papers/yal-1558_werc2026updates_improvingdcmetricswhitepaper.pdf).
5. [ABRAS, Avaliação de Perdas no Varejo Brasileiro de Supermercados (2019)](https://static.abras.com.br/pdf/perdas_atual%202019.pdf): congelados, quebras + perdas de 1,8% a 2,0% do faturamento.
6. WERC DC Measures 2025, citado por [S2BI Analytics](https://s2bianalytics.com/how-a-distribution-center-works/) (fonte secundária).
7. Índice de Ruptura Neogrid, via [Giro News](https://gironews.com/tag/robson-munhoz/).

## Como os números foram calculados

Script: [`src/baseline_kpis.py`](../src/baseline_kpis.py) (só lê `data/sdc.db`; definições de `sql/02_kpis.sql`).
Classe ABC por receita pedida, calculada dentro de cada ano (cortes de 80% e 95%): 121 itens A no ano-base.
Conferido: a soma das faltas por classe e por causa bate com a falta total (2.127.973 unidades no ano-base).
Regra das metas: meta = (ano-base + objetivo) ÷ 2, com uma exceção (acuracidade, § 2).
Os valores brutos estão em [`reports/baseline_kpis.csv`](../reports/baseline_kpis.csv) e [`reports/baseline_causa_ruptura.csv`](../reports/baseline_causa_ruptura.csv).
