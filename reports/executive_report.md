# Relatório executivo: Sapucaí Distribution Center (SDC)

> *EN summary: one-page board report. Half the orders ship late or incomplete (OTIF 52%): 84% of the
> missing units come from five suppliers (loads rejected for short shelf life and late deliveries). Within
> DC costs, the biggest leak is cold-chain product loss on the docks; lost sales from stock-outs are larger
> but are not in the cost program. A 12-month, three-wave
> program worth R$ 6.4M/yr at run-rate (p50, market-adjusted view) needs R$ 1.7M of capex and pays back in
> month 5. Four decisions are requested from the board.*

> **O que já passou por mim:** os achados de fornecedores, perda de frio e regra de validade foram reanalisados
> no [diário](../docs/diario_de_analise.md). Os números das Fases 5 a 10 (slotting, simulação, mão de obra,
> custos e programa) **ainda não foram analisados por mim**.

**Empresa e dados fictícios** (projeto de portfólio, feito com apoio de IA). Ano-base nov/2025–out/2026, escala
cheia. Valores em R$ são estimativas de ordem de grandeza e servem para comparar decisões, não para orçamento.
Detalhes técnicos nos resumos das fases em [`reports/`](.).

## 1. Situação

Serviço medido nos 24 meses simulados (nov/2024 a out/2026); custo e perda de frio no ano-base.

| Indicador | Hoje |
|---|---|
| OTIF (pedido completo e no prazo) | 52% (B2B 21%) |
| Fill rate (unidades) | 92,6% |
| Acuracidade de inventário | 96% |
| Perda por frio (a custo) | 4,1% da receita do frio |
| Pedidos de dezembro na noite prevista | 19% (dez/2025; a simulação dá 17%) |
| Custo do CD | R$ 96,7 mi/ano (3,5% da receita); R$ 54,3 mi com perda de frio de mercado |

Metas e referência de mercado: [`docs/metas_e_indicadores.md`](../docs/metas_e_indicadores.md).

## 2. O que os dados mostram

1. **A falta de produto vem de 5 fornecedores.** Eles respondem por 84% das unidades não entregues: 53%
   por cargas recusadas por validade curta (004 e 014) e 31% por atraso de entrega (007, 009 e 011). Sem
   eles, o fill rate seria de 98,3%. Basta uma linha faltar para o pedido B2B, que tem ~32 linhas, deixar
   de ser completo. Nos atrasos, o ponto de pedido também não acompanha o prazo real de entrega (ainda não
   analisado por mim; fica para a Fase 4, estoque de segurança).
2. **Palete frio espera demais na doca, e o congelado perde muito.** Passam do tempo máximo 27% dos
   resfriados e 63% dos congelados. A perda é de 4,1% da receita do frio, mas cerca de 40% vem de uma falha
   de duas semanas em jan/2026 (cargas de 5 a 20/jan). Sem ela, o resfriado fica em 1,1% e o congelado em 5,7%. Entre os custos do
   CD, é a maior perda de dinheiro.
3. **A separação já está no limite no pico.** Sem preparo, o Natal +40% gera ~8 dias de fila. O slotting
   resolve a maior parte sem contratar ninguém.
4. **A regra de validade no recebimento não funciona como está.** Dois fornecedores entregam lotes abaixo
   de 70% de vida útil, e os lotes aceitos abaixo de 70% somam 72% das unidades vencidas. Mas, se fosse
   aplicada à risca, a regra levaria a falta dos itens do 004 a 78–93%. Uma validade mínima por produto
   reduz a falta do seco de 8,8% para 3,0% nos itens A, sem aumentar o vencimento (diário, entradas 15 e
   16). Três fornecedores atrasam sistematicamente e um causou os dois recalls.
5. **O pedido pequeno de e-commerce não paga a operação.** Abaixo de R$ 25 (1 em cada 4 pedidos), a margem
   empata com o custo de separar e embalar.

## 3. Programa proposto (12 meses)

| Onda | O que muda | Ganho em regime p50 (R$ mi/ano) | CAPEX (R$ mi) |
|---|---|---|---|
| 1 · 0–3 meses | Kit de doca fria + POP de recebimento, agendamento de docas, slotting, validade mínima por produto no recebimento, reabastecimento por mínimo, inventário cíclico ABC | 4,6 | 0,8 |
| 2 · 3–6 meses | Carrinho multi-volume no e-commerce, estoque de segurança por SKU | 0,7 | 0,1 |
| 3 · 6–12 meses | +1 doca fria por câmara (condicional) | 1,1 | 0,8 |
| **Total** | | **6,4** (faixa p10–p90: 5,5–7,3) | **1,7** |

- **Ano 1:** R$ 4,4 mi de ganho (p50), payback no mês 5. O ganho supera o investimento em todos os
  10 mil cenários simulados.
- **Visão dos dados** (sem ajustar a perda de frio): R$ 14,8 mi/ano em regime. O número defendido é o
  conservador, de R$ 6,4 mi.
- **Fora do programa:** a venda perdida. A margem das unidades não entregues chega a cerca de R$ 75 milhões
  por ano (valor máximo, supondo que todo corte vira venda perdida). Só a regra por produto recupera cerca de
  R$ 25 milhões por ano (estimativa a partir da base de 10%).
- *Revisão de 27/nov/2026:* a trava de 70% no WMS (I06) foi substituída pela validade mínima por produto. A
  trava valia R$ 0,7 milhão por ano em vencimento evitado, mas não descontava a falta de produto que causaria.
  A regra nova não reduz o vencimento e ficou com valor zero no programa: o ganho dela é a venda recuperada,
  acima. Por isso o programa caiu de R$ 7,1 para R$ 6,4 milhões por ano.
- **Habilitadoras sem valor no total:** telemetria e manutenção preventiva das câmaras (a falha de jan/2026
  custou cerca de R$ 20,7 milhões no ano, quase 40% da perda de frio), 8D com o fornecedor do recall e FEFO dirigido pelo WMS.

## 4. Decisões pedidas à diretoria

| # | Decisão | Por quê | Prazo |
|---|---|---|---|
| 1 | Aprovar o kit de doca fria (R$ 760 mil), começando por um piloto em 2 docas | Maior ganho e maior incerteza do programa; o piloto mede a fração da perda evitável | Imediato |
| 2 | Autorizar a validade mínima por produto no recebimento (no lugar da regra de 70%), com registro de exceções e acompanhamento de um trimestre, e renegociar com os fornecedores F004, F014 e F010 | Falta de produto, vencimento e recalls vêm de poucos fornecedores | 30 dias |
| 3 | Avaliar pedido mínimo ou frete por faixa no e-commerce | Pedidos < R$ 25 não pagam o custo de servir | Onda 2 |
| 4 | Pedir orçamentos reais para a estrutura das câmaras (ampliação seletiva × estantes móveis) e para a doca extra | A decisão depende do preço; o drive-in foi descartado porque quebra o FEFO | Mês 6 |

## 5. Riscos e como acompanhar

| Risco | Mitigação |
|---|---|
| O kit evita menos perda que o previsto | Piloto em 2 docas e KPI diário de tempo de doca; mesmo com 20% de perda evitada, ele se paga |
| Validade mínima menor aumenta o vencimento ou a devolução | Indicadores mensais por item e gatilho de revisão (diário, entrada 16) |
| Equipe não adere aos POPs | Treinamento, auditoria por turno e KPI com dono |
| Premissas de custo erradas | Calibrar com a contabilidade real; o ranking das ações é mais robusto que os valores |

Painel mensal: 11 KPIs com linha de base e dono ([`phase10_summary.md`](phase10_summary.md) § 5); as metas estão em [`docs/metas_e_indicadores.md`](../docs/metas_e_indicadores.md).
Os principais são o tempo de doca no frio, a perda por frio, o % de visitas atendidas na face, as linhas por
hora no e-commerce, a acuracidade, o fill rate, o custo por pedido e o custo por unidade.
