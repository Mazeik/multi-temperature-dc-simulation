# Fase 4: Diagnóstico e estoque

> *EN summary: the data-driven diagnosis found 11 of the 12 problems planted in the generator (the
> 12th, random putaway without slotting, belongs to Phase 5). Main levers: a per-SKU reorder policy
> (stockouts drive B2B OTIF down to 21%), a per-product minimum shelf life at receiving (the 70% rule,
> applied to the letter, would raise stock-outs; see diary entries 14–16), promotion communication, dock
> scheduling and cold-dock discipline. Safety stocks per group raise service, but the original +2% inventory estimate does not hold: simulating the year day by day, inventory value rises about 29% (diary entry 17).*

> **O que já passou por mim (29/nov/2026):** este resumo é a primeira análise, feita com o Claude em 21/nov.
> Já reanalisei no [diário](../docs/diario_de_analise.md) os achados 2 e 3 (fornecedores, entradas 2 a 9 e
> 13 a 16), 6 (putaway, entradas 11 e 12), 7 (falha de janeiro, entrada 10), 1 (estoque de segurança, entrada 17), 4 (FEFO, entrada 18), a previsão de demanda (entrada 19) e 5 (descontinuados, entrada 20) e 9 (chegadas e tempo de doca, entrada 21). Os
> demais **ainda não foram analisados por mim** e podem ter erros.

Período: nov/2024 a out/2026 · escala 10% · dados 100% fictícios. Detalhes e código nos notebooks
[`04a`](../notebooks/04a_data_quality.ipynb) a [`04e`](../notebooks/04e_expiry_fefo_dead_stock.ipynb);
tabelas em [`reports/phase4/`](phase4/); log de transformações em
[`phase4/transform_log.md`](phase4/transform_log.md).

## Indicadores do período

| Indicador | Valor | Leitura |
|---|---|---|
| Fill rate (unidades) | 92,6% | ruptura de 9,3% no seco |
| OTIF | 52,2% | B2B 21% × e-commerce 66% |
| On time | 92,9% | ~98% fora do pico; 40% em dez/2025 |
| Dock-to-stock | mediana 55 min · p90 138 min | sobe para ~65 min no pico da manhã |
| Recusa no recebimento | 8,4% | 100% por vida útil, concentrada em 2 fornecedores |
| Perdas / expedido | frio 1,31% · recall 0,19% · vencimento 0,16% · avaria 0,07% | frio = R$ 8,4 mi a custo (escala 10%) |
| Acuracidade (contagem cíclica) | 96,0% | meta: ver [metas](../docs/metas_e_indicadores.md) |
| Ocupação média | seco 77% · resfriado 77% · congelado 81% | picos de 110–115% (transbordo) |

## O que os dados mostraram (e a ação proposta)

| # | Achado | Evidência | Ação |
|---|---|---|---|
| 1 | PP praticado em dias de venda diferente por zona, mas sem reserva para o erro da previsão e o atraso do fornecedor (revisto no diário, entrada 17; a primeira leitura, "sem relação com o prazo", olhava só o estoque na prateleira) | contando as compras a caminho, a posição de pedido acompanha o prazo do item (correlação 0,82; 0,09 só com o estoque na prateleira); falta de 8,2% na simulação do ano de teste | Reserva por grupo (A 99%, B 95%, C 90%, CZ 85%, escolhas do Claude ainda por analisar) sobre a previsão por item: falta de 4,8%; capital +29% (cerca de +R$ 1,0 milhão, não +2%); resfriado sobe de 76% para 95% de ocupação |
| 2 | Fornecedores lentos e instáveis: F007, F009, F011 | atraso médio 2,3–6,4 dias; ~80% dos POs atrasados | Scorecard mensal, SLA, ES maior até normalizar |
| 3 | Regra de 70% de vida útil furada para F004 e F014 | ~90% dos paletes aceitos deles abaixo de 70%; esses lotes geram 72% das unidades vencidas | Validade mínima por produto, com registro de exceções, e reclamação ao fornecedor (revisto no diário, entradas 14 a 16: a trava de 70% aumentaria a falta) |
| 4 | FEFO violado (revisto no diário, entrada 18: a violação é real, mas quase não gera vencimento) | 19,3% dos SKU-dias (15,6% das unidades) saem fora da ordem de validade; só 1,1% das unidades vencidas (teto) poderiam ter sido evitadas e, com FEFO perfeito, o vencido não muda | Não impor FEFO à risca por lote (custo de cumprir acima do benefício); o vencido vem de lote maior que a venda do item, em 004 e 014 (entradas 14 a 16) |
| 5 | Estoque parado de descontinuados (revisto no diário, entrada 20: não escoa, vence; a primeira leitura, "~R$ 100 mil levaram ~18 meses para escoar", contava itens ainda ativos) | sem venda depois da data; 16.436 un (R$ 120 mil) vencidas, 100% do vencido do seco; 9.402 un chegaram depois da decisão (pedidos não cancelados); pico parado R$ 105 mil e 39 paletes | Rito de descontinuação: aviso de 90 dias a todos ao mesmo tempo, compra para chegar zerado, cancelar pedidos e destino da sobra em 30 dias (cerca de −80% da perda, estimativa) |
| 6 | Erros de putaway no turno 2 e em um operador | 2,0% contra 0,65% no turno 1; um operador responde por 520 das 791 correções (diário, entrada 12) | Observar o trabalho antes de concluir; checklist por turno e formulário de observações |
| 7 | Falha da cadeia do frio (cargas de 5 a 20/jan/2026) | 1/3 da perda por frio de 24 meses; exposição na doca dobra, temperatura de caminhão não muda | Registros de temperatura e manutenção da doca; medir a temperatura do produto, não só a do caminhão (diário, entrada 10) |
| 8 | *Ainda não analisado por mim.* Pico de fim de ano satura separação e câmaras | fila antes da liberação sobe de 0,3 para 1,3 dia em dez/2025; ocupação > 100% | Simulação (Fase 6) e mão de obra (Fase 7) |
| 9 | Chegadas concentradas de manhã (revisto no diário, entrada 21, junto com o tempo de doca no frio) | 71% dos paletes chegam 7h–12h porque 78% dos horários são agendados ali; o caminhão é descarregado mais rápido (1 palete a cada 4 min) do que a guarda consegue guardar (5 min no resfriado, 7 no congelado), e o palete espera na doca; 94% da perda no frio vem de lotes acima do limite do POP-01 | Descarga no ritmo da guarda (regra puxada), com os caminhões espalhados de 6h a 17h; piloto de 4 semanas no congelado (até −74% da perda no frio, teto) |
| 10 | *Ainda não analisado por mim.* Promoções não comunicadas ao planejamento | 57% das promoções; fill rate 86% × 97% das comunicadas | Calendário de promoções com aceite do PCP (D-15) |
| 11 | *Putaway sem slotting* | não investigado nesta fase | Fase 5 (slotting) |
| 12 | *Ainda não analisado por mim.* Erros de cadastro | 7 pesos vazios/zero, 4 pesos de centenas de kg, 9 pares de descrição duplicada, 5 sem categoria | Saneamento do cadastro (Fase 9) |

Crônicos, além dos planejados: 26% (resfriado) e 61% (congelado) dos paletes aceitos passam do
tempo máximo de doca (causa e cenário na entrada 21 do diário: descarga mais rápida que a guarda); 15–23% dos caminhões congelados chegam acima de −18 °C e são aceitos.

## Comparação com o gabarito

O gabarito (`CLAUDE.local.md`, `data/ground_truth/`, fora do Git) foi consultado só no fim:
11 de 12 problemas encontrados pelos dados. IDs confirmados: fornecedores lentos {F007, F009,
F011}, vida curta {F004, F014}, o operador com mais erros de putaway, todos os SKUs com erro de cadastro. O item 11
(putaway no primeiro endereço livre) fica para a Fase 5.
Observação: o `true_abc` do gerador mede popularidade, não receita; não é comparável à curva ABC
por receita da 04c.

## Próximos passos

- Montar o dashboard Power BI v1 seguindo [`powerbi/README.md`](../powerbi/README.md).
- Fase 5: slotting (usar ABC/XYZ da 04c) e endereço de picking por lote (FEFO).
- Fase 6: simular o pico 2026/27 com a previsão da 04d (+3% a +7% sobre o ano anterior).
