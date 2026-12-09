# Diário de investigação

> EN summary: A running log of how I investigated the data: my first intuition (as someone from process and quality, not warehousing), what the numbers showed, what they could not show, and how each idea would be tested. Entries are hypotheses until marked as confirmed. Numbers come from the 10% scale dataset (seed 42), so volumes are ~10% of the real scale.

Cada entrada separa o que foi palpite, o que foi evidência e o que ainda é hipótese. Os números vêm da base em escala 10% (semente 42), então os volumes são ~10% do volume real.

---

## 1. OTIF de dezembro/2025 caiu pelo prazo, não pela quantidade

**Minha primeira ideia:** falta de pessoal para a demanda. É o que costuma acontecer num pico.

**O que os dados mostram**
- O OTIF de dez/2025 foi 24,6%, e o `on_time` caiu para 40% (nos outros meses fica em ~98%). Quase todo o atraso está na espera antes da separação: o tempo entre o pedido entrar e ser liberado subiu de ~0,3 para ~1,7 dia. O trecho "liberado → expedido" ficou fixo em 1 dia.
- Pedido médio (seg a sáb): 2.524 linhas/dia em novembro, 3.046 em 8–21/dez. A separação (movimentos de PICK por dia) subiu de 2.448 para 2.710 e parou aí.
- A partir de 19/dez (dia de maior volume, 3.513 linhas), 100% dos pedidos saem atrasados por 3 semanas. A fila só esvazia quando o volume cai, a partir de ~8/jan.
- Não há PICK no turno 1, então não houve turno extra no pico. A divisão entre turnos ficou igual (56% / 44%).

**O que os dados não mostram:** quantos separadores estavam escalados. Esse número só existe como premissa em `config/parameters.yaml`, não nas tabelas.

**Hipóteses concorrentes**
1. Falta de pessoal (minha primeira ideia): coerente com o teto de ~2.700 PICK/dia e sem turno extra.
2. Reabastecimento que não acompanhou o pico: ficou em ~50 movimentos/dia enquanto o pedido subiu 20%, e o corte passou de ~5% para 8–9%.
3. Equipamento (retráteis) ou layout.

**Como testar:** simular na Fase 6 (SimPy) com mais separadores e ver se a fila some; perguntar a escala real no galpão.

**Status:** hipótese plausível, não confirmada.

---

## 2. Corte de 24 a 26/dez: falta de produto no seco, concentrada em um fornecedor

**Primeira leitura:** o corte de 16 a 24% nesses dias parecia consequência da fila. Os dados dizem que é um problema à parte.

**O que os dados mostram**
- O corte subiu só no seco: 27,2% em 24–26/dez contra 7,9% no resto de dezembro. Resfriado (7,2%) e congelado (1,4%) ficaram no normal.
- O Fornecedor 004 responde por ~41 mil das ~66 mil unidades cortadas nesses 3 dias (corte de 67% nos SKUs dele). O Fornecedor 007 também ficou alto (38%).
- O Fornecedor 004 (SUP-004, seco, 51 SKUs de mercearia, higiene, bebidas, matinais e biscoitos, prazo nominal de 6 dias) tem recusa crônica: ~57% dos paletes são recusados em todos os meses de nov/2024 a out/2026, com vida útil restante média de ~58%.
- O corte dos SKUs dele é alto o tempo todo (13% a 18% no 4º trimestre/2025, 48% em fev/2026), contra ~3% dos demais fornecedores. O pico de 24–26/dez é o ponto mais alto de um problema que já existia.

**Hipótese:** como mais da metade do que o 004 entrega é recusada no recebimento, o CD fica cronicamente sem os SKUs dele, e o pico de Natal expôs isso.

**Pontos em aberto:** o porquê de a vida útil restante ser baixa (fabricante, transporte ou data de fabricação no pedido?), e se o estoque dos SKUs do 004 chegou a zerar ou ficou parado em outro endereço.

**Status:** hipótese não confirmada.

> *Correção (23/nov):* uma versão anterior desta entrada dizia que o 004 teve 0 recusas de nov a jan. Estava errada: a consulta usou o `supplier_id` 4 (que é o Fornecedor 005) no lugar do `supplier_id` 3 (Fornecedor 004). Os números acima foram refeitos com o identificador correto.

---

## 3. A recusa de 57% do Fornecedor 004: o problema pode estar no critério

**Minha primeira ideia:** investigar o critério de aceitação. Será que 70% de vida útil restante faz sentido para todos os produtos? Qual é o giro desses SKUs? E por que o fornecedor foi escolhido e mantido com tanta recusa? Deve haver um motivo.

**O que os dados mostram**
- A regra de 70% não é aplicada de forma uniforme. Em todos os outros fornecedores do seco, nenhum palete com vida restante ≤ 70% foi aceito. No 004, 5.290 paletes foram aceitos nessa faixa (41% dos que chegaram com ≤ 70%), e essa proporção é parecida em qualquer doca, dia da semana, ano e faixa de vida restante (de 40% a 70%). Nada nos dados explica *quais* passaram.
- O critério é mais rígido do que o mínimo de venda cadastrado. Os 7.778 paletes recusados do seco tinham todos vida restante acima do `min_sale_days` do SKU (que equivale a 25% da vida útil; o pior palete recusado tinha 31,6%).
- O giro é alto. Os SKUs do 004 vendem ~229 unidades/dia por SKU, contra ~94 dos demais do seco (2,5 vezes). Os 51 SKUs (11% do seco) respondem por ~24% das unidades demandadas (estimativa minha).
- Por que foi mantido (hipótese): é o mais pontual do seco (atraso médio de 0,14 dia contra 1,31 dia nos demais) e tem alto volume. O custo unitário é ~15% maior, com preço de venda proporcional (margem igual).

**O que os dados não mostram:** quem autorizou os paletes aceitos abaixo de 70% e por quê. A tabela não tem campo de aprovação ou exceção.

**Como testar:** perguntar no recebimento se existe liberação por exceção; simular na Fase 6 um critério por SKU (por exemplo, baseado no giro e no `min_sale_days`) e medir o corte, a perda por vencimento e o risco de vencer no estoque.

**Status:** hipótese plausível, não confirmada. Ponto de atenção: aceitar menos vida útil reduz a ruptura, mas aumenta o risco de vencimento, então a decisão precisa dos dois números.

---

## 4. Por que o Fornecedor 004 entrega com ~58% de vida útil restante

**Minha primeira ideia:** se o critério de 70% pode estar errado (entrada 3), falta entender por que o produto chega "velho". Na minha experiência, mandar lote velho costuma ser limpeza de estoque parado do fornecedor. Falta de controle de FIFO seria esporádica; sendo constante, parece deliberado. Se for acordo de preço, o que decide é o histórico com o cliente: sem muitas reclamações, faz sentido financeiramente; com muitas, o ganho de um lado piora o outro.

**O que os dados mostram**
- Não é transporte nem prazo. O prazo nominal do 004 (6 dias) é menor que o dos demais do seco (média de 8,3 dias), e ele é o mais pontual (atraso médio de 0,14 dia contra 1,31).
- O lote já sai velho. A idade do lote na chegada (chegada menos fabricação) é de 178 dias em média no 004 (42% da vida útil consumida), contra ~50 dias (12%) nos demais do seco. A vida total do lote é igual (425 contra 414 dias).
- É constante, não esporádico. A idade média fica entre 176 e 180 dias em todos os semestres de 2024 a 2026, e 76% a 80% dos paletes chegam com mais de 90 dias, contra 11% nos outros fornecedores. O palete mais novo do 004 (44 a 51 dias) tem a idade média dos demais. Isso apoia a leitura de que é deliberado.
- O cliente não reclama mais. Devoluções por 1.000 unidades expedidas: 7,3 nos SKUs do 004 e 7,3 nos demais do seco. Devolução por "validade curta": 1,5 contra 1,45. Não há sinal de insatisfação maior com esses produtos.
- Mas o custo aparece em outro lugar. A baixa por vencimento é de 0,93 unidade por 1.000 expedidas no 004, contra 0,39 nos demais (2,4 vezes), e o corte por falta de produto é de 22% nos 24 meses contra 5% nos demais do seco (entradas 2 e 5).

**O que os dados não mostram:** a política de expedição do fornecedor (FIFO ou não), se há acordo de idade máxima do lote em contrato e o preço efetivamente praticado por lote.

**Como testar / ação possível (5W2H):** pedir a data de fabricação no pedido de compra; incluir no contrato uma idade máxima do lote na saída (por exemplo, 20% da vida útil); auditar o estoque do fornecedor; quantificar em R$ o corte (receita perdida) contra a economia de preço (entrada 5).

**Status:** hipótese plausível e coerente com o padrão de lote constantemente velho, não confirmada. Relacionado às entradas 2 e 3.

---

## 5. Compensa manter o Fornecedor 004? O trade-off em R$

**Minha primeira ideia:** se a gestão mantém o fornecedor mesmo com tanta recusa, o trade-off deveria compensar. Mas pode não compensar, e a gestão só não ter visto isso ainda.

**Premissas (são estimativas):** valores do dataset em escala 10% (multiplicar por ~10 para a escala completa, de forma linear); período de 24 meses (nov/2024 a out/2026); o "corte em excesso" é a diferença entre o corte do 004 (22,3%) e o dos demais do seco (5,3%, que já inclui o Fornecedor 007, também alto), e é tratado como venda perdida (limite superior), pois parte dos clientes pode comprar depois ou aceitar substituto; margem = preço − custo unitário cadastrado.

**O que os dados mostram**

| 24 meses (dataset 10%) | Fornecedor 004 | Demais do seco |
|---|---|---|
| SKUs | 51 | 398 |
| Corte | 22,3% | 5,3% |
| Receita expedida | R$ 70,0 mi | R$ 204,3 mi |
| Margem gerada | R$ 22,3 mi (31,9%) | R$ 62,2 mi (30,4%) |

- Manter compensa em termos absolutos. O 004 gera R$ 22,3 mi de margem em 24 meses, com margem percentual um pouco maior que a dos outros. Cortá-lo sem substituto perderia esse valor. O fornecedor também é o mais pontual.
- Mas está deixando dinheiro na mesa. O corte em excesso é de ~1,46 milhão de unidades, o que representa R$ 16,5 mi de receita e R$ 5,0 mi de margem em 24 meses (cerca de R$ 2,5 mi por ano no dataset; ~R$ 25 mi por ano na escala completa, como ordem de grandeza). Isso equivale a ~23% da margem atual do próprio 004.
- A baixa por vencimento é pequena perto disso. O excesso sobre a taxa dos demais é de ~3,5 mil unidades, ou R$ 13,6 mil no dataset. O argumento de "lote velho vence no estoque" é fraco; o custo real do lote velho é a recusa e o corte.
- O prêmio de preço é irregular. O custo unitário do 004, por categoria, comparado com os demais: Higiene e Limpeza +38%, Matinais e Cereais +23%, Bebidas +8%, Mercearia +1%, Biscoitos e Doces −4%. Não há desconto que compense o lote velho; por isso a hipótese de "acordo de preço" se enfraquece.

**O que os dados não mostram:** o preço de um fornecedor alternativo para esses SKUs, o custo de manusear e devolver os paletes recusados e se o corte vira venda perdida de fato.

**Leitura:** a gestão provavelmente não errou ao manter o fornecedor, mas pode estar deixando de capturar parte do ganho por não tratar a recusa e o corte como um custo do fornecedor.

**Cenários (margem recuperada em 24 meses, dataset 10%):** recuperar 25% do corte em excesso = R$ 1,3 mi; 50% = R$ 2,5 mi; 75% = R$ 3,8 mi. As alavancas são (a) critério de aceitação por SKU, com base em giro e `min_sale_days`; (b) idade máxima do lote na saída, em contrato; (c) fornecedor secundário para os SKUs de maior giro.

**Minha proposta (como analista de logística):** fortalecer a relação com o fornecedor. Uma das bases de supply chain é a parceria com fornecedores, então eu proporia uma aproximação com o 004 para trabalharmos juntos e reduzir os 22% de corte. Levar para a conversa os dados da recusa, o custo para os dois lados e um acordo sobre a idade do lote.

**Status:** análise financeira sustentada nos dados, com as premissas acima; a causa (limpeza de estoque) continua não confirmada. A proposta de parceria é uma recomendação a validar com a gestão.

Plano de ação completo e roteiro da conversa com o fornecedor: [docs/plano_fornecedor_004.md](plano_fornecedor_004.md).

---

## 6. Como reduzir a falta de produto no seco sem aumentar o vencimento

**Minha primeira ideia:** aceitar lote mais velho só faz sentido se o produto girar rápido, e não só no CD: preciso saber com o comercial e com o cliente quanto tempo o produto fica na prateleira dele. Senão eu só "jogo a bomba para frente": o produto vence na casa do cliente e vira devolução. Se o giro também for rápido no cliente, eu proporia reduzir o critério dos 70% para esses produtos.

**Como melhorei a ideia:** destrinchar o fornecedor por item. Quais são os mais velhos? Qual o impacto de cada um (curva ABC)? Dá para trocar os piores itens por outros fornecedores e manter os melhores?

**O que os dados mostram** (51 itens do 004, 24 meses, dataset 10%; tabela completa em [reports/abc_fornecedor004.csv](../reports/abc_fornecedor004.csv))

| Classe (margem em R$) | Itens | Margem | Corte |
|---|---|---|---|
| A | 6 | R$ 17,6 mi (79%) | 18,7% |
| B | 11 | R$ 3,5 mi | 32,8% |
| C | 34 | R$ 1,15 mi (5%) | 32,8% |

- Um único item (SKU000447) responde por 46% da margem do fornecedor.
- Não existe item "pior" em idade ou recusa. A vida restante média na chegada fica entre 57% e 62% em todos os itens; a recusa tem mediana de 58% (de 36% a 69%). Quanto mais recusa, mais corte (correlação de 0,81): o problema é do fornecedor inteiro, não de poucos itens.
- A regra dos 70% não separa o velho do novo. As cargas aceitas chegam com 58,8% de vida restante; as recusadas, com 57,6%. 90% das aceitas estavam abaixo de 70%, e das cargas abaixo de 70% cerca de 40% passam. Isso indica aplicação inconsistente, o que combina com a falta de registro de quem autoriza (entrada 3).
- Em dias, a idade muda muito. Itens de 180 dias de validade chegam com ~76 dias de fabricado (104 restantes); itens de 720 a 1.080 dias (higiene e limpeza) chegam com ~368 dias (506 restantes). A regra em porcentagem recusa produtos que ainda têm mais de um ano de validade.

**O que os dados não mostram:** o giro dos produtos no cliente e o tempo de prateleira lá; se existe outro fornecedor com produto equivalente (cada item tem um único fornecedor no cadastro).

**Conferência e premissas:** a margem total (R$ 22,31 mi) e o corte (22,3%) batem com a entrada 5. A margem usa preço e custo atuais do cadastro (estimativa). Dois itens estão sem categoria (SKU000212 e SKU000312) e três estão descontinuados; foram mantidos e sinalizados.

**Leitura e próximos passos:**
1. Proteger os 6 itens A: regra por dias restantes (não só em %) e registro de quem autoriza as exceções.
2. Rever o critério dos 70% por produto, só onde o giro for rápido no CD e no cliente (o dado do cliente vem do comercial).
3. Os itens C (R$ 1,15 mi, corte de 33%) são candidatos a trocar de fornecedor, se o comercial confirmar que há equivalente.
4. Testar o critério por produto na simulação (Fase 6), medindo corte, mercadoria vencida e ocupação.

**Status:** análise sustentada nos dados; a leitura sobre a aplicação inconsistente da regra deve ser confirmada com o recebimento. As propostas são recomendações a validar com a gestão.

---

## 7. Por que o item mais importante do 004 ficou sem estoque no Natal

**Pergunta:** no corte de 24 a 26/dez no seco, o estoque estava em outro lugar e não foi encontrado, ou faltou de verdade?

**Minha primeira ideia:** me parecia estranho que um armazém cometesse um erro tão básico, então eu primeiro verificaria se o estoque não estava em outro local. Depois investigaria se o lote que chegou foi uma avaria ou algo comum, e por que chegou um lote "velho" tão perto de uma data de pico. Eu proporia uma exceção à regra em datas de pico para esses itens: eles são consumidos quase de imediato (entre o Natal e a virada do ano), então não há necessidade de seguir a regra exatamente como descrita. Eu me reuniria com o setor que administra o que é aceito e recusado (provavelmente a qualidade) para montar um regime de exceção.

**O que os dados mostram** (SKU000447, maior item do 004, margem de R$ 10,2 mi; dataset 10%)
- O estoque do 004 caiu 75% antes do Natal (118 mil unidades em 10/dez para 29 mil em 28/dez), enquanto os demais do seco ficaram estáveis. Em 24/dez, 19 dos 48 itens do 004 estavam sem estoque (40%), contra 11% nos demais do seco. O corte seguiu o estoque: 64,5% nos itens zerados, 51,4% nos com até 500 unidades, 0% nos com 500 a 5.000.
- Não havia estoque escondido. Só existiu um lote em estoque; de 1/dez a 5/jan só há separação (PICK) e entrada (PUTAWAY), sem realocação, ajuste, baixa ou recall. O estoque foi de 17,6 mil (23/dez) para 5,8 mil (24/dez) e zero de 25 a 28/dez; a separação do dia 25 levou exatamente as 5.820 unidades restantes. As contagens cíclicas do item (4/dez e 10/jan) bateram com o sistema, mas nenhuma é da semana do Natal.
- Causa: a carga de 23/dez foi recusada inteira. Pedido 42381, 35.328 unidades (~3 dias de venda no pico), chegou no prazo e foi recusado por vida útil (45,2% restante). Havia ~1,6 dia de venda em estoque e o pedido seguinte só chegou em 29/dez. O corte do item foi 65% no dia 24 e ~100% nos dias 25 e 26.
- A carga ainda era vendável: 45,2% de 180 dias são ~81 dias de validade, contra 45 dias de mínimo de venda do item.
- Não foi avaria nem lote fora do comum. O motivo foi só vida útil, sem baixa por avaria no período. Entre os 105 pedidos do item, a carga de 23/dez foi a 3ª mais velha (média 58,2%; faixa de 41,2% a 72,0%), mas as duas mais velhas (41,2% e 43,6%) foram aceitas em jul e ago/2026, e uma de 46,4% também; uma de 47,1% foi recusada. A regra não é aplicada de forma consistente (reforça as entradas 3 e 6).
- Hipótese (a confirmar na Fase 4): cada pedido de dezembro cobria só 3 a 3,5 dias de venda no pico, com 6 a 8 dias entre pedido e chegada.

**Leitura e próximos passos:**
1. Não foi erro de armazém, foi decisão de regra: o critério de aceitação não considera a cobertura de estoque nem a data de pico.
2. Regime de exceção em datas de pico e quando a cobertura estiver abaixo de poucos dias (definir a regra com a qualidade, incluindo quem autoriza e como registrar).
3. Perguntar ao fornecedor por que manda lote mais velho perto do pico ([plano do Fornecedor 004](plano_fornecedor_004.md)).
4. Medir na simulação (Fase 6) o ganho do regime de exceção: corte evitado contra risco de vencimento.

**Limites:** o estoque diário vem do sistema; as contagens esparsas não confirmam o físico na semana do Natal.

---

## 8. Fornecedor 007: atraso crônico e o custo de aumentar o estoque de segurança

**Pergunta:** o 007 também teve corte alto em 24 a 26/dez (38,4%). Qual é a causa e vale aumentar o estoque de segurança?

**Minha primeira ideia:** eu faria um estudo do cenário de aumento do estoque de segurança, olhando (1) o custo com o fornecedor, (2) o aumento do custo de estocagem e se há espaço para estocar, e (3) o giro do item: armazenar mais deixaria produto parado e geraria vencimento? Depois compararia: o custo de aumentar o estoque de segurança, com esses detalhes, é maior ou menor que o custo do corte?

**O que os dados mostram** (Fornecedor 007 = `supplier_id` 6, 62 itens, 60 ativos; dataset 10%)

| | Fornecedor 004 | Fornecedor 007 |
|---|---|---|
| Cargas recusadas | 57% | 0,1% |
| Idade do lote na chegada | 178 dias | 49 dias |
| Atraso médio na entrega | 0,14 dia | 6,4 dias |
| Corte em 24 meses | 22,3% | 16,3% |

- Os demais do seco (sem o 004 e o 007) têm corte de 3,2% em 24 meses. Atenção: o "5,3% dos demais do seco" das entradas 2 e 5 inclui o 007; sem o 004 e o 007 o número é 3,2%.
- O problema é prazo, não validade. 81% dos pedidos do 007 chegam atrasados (o SUP-009 tem padrão parecido, 80% e 5,1 dias, a olhar depois). O atraso aparece nos 24 meses (média de 5 a 7 dias; de 8 dias antes a 30 dias depois do previsto). O prazo combinado é 9 dias; no ano-base (nov/25 a out/26) o real foi 15,0 dias em média, desvio de 6,7, p95 de 26 (demais do seco: 8,6 dias, desvio de 2,9).
- O corte do 007 não é só de Natal: fica entre 6% e 33% em todos os meses (dez/25: 19,7%), contra 1% a 7% nos demais do seco. Em 24 a 26/dez foi 38,4%.
- O corte segue o estoque, como no 004: em 24/dez, 17 dos 60 itens estavam sem estoque (corte de 82%); itens com até 500 unidades, 63%; com 500 a 5.000, 3%; acima de 5.000, 0%.
- Margem do 007: R$ 9,6 mi em 24 meses.

Cenário de estoque de segurança (60 itens ativos, ano-base, nível de serviço de 95%; script em [src/scenario_safety_stock_supplier007.py](../src/scenario_safety_stock_supplier007.py), resultado em [reports/ss_fornecedor007.csv](../reports/ss_fornecedor007.csv))
- Modelo (premissas, são estimativas): o planejamento atual é tratado como se usasse prazo de 9 dias sem variação (esse dado não está nos registros). O estoque de segurança necessário usa o prazo real (média e desvio) e a variação da demanda diária (demanda pedida, não a separada). Fórmulas: nominal = z × desvio da demanda × √9; real = z × √(prazo médio × desvio² da demanda + demanda média² × desvio² do prazo); z = 1,28 (90%), 1,65 (95%) e 2,05 (98%). Acréscimo = real − nominal.
- Custos (`parameters.yaml`): capital empatado a 15% ao ano; espaço a R$ 344 por posição de palete ao ano (aluguel do seco × área ÷ posições); sem alteração de preço do fornecedor.
- Benefício (limite superior): margem do corte acima de 3,2% (nível dos demais do seco), supondo que todo corte vira venda perdida e que o estoque o elimina.

| Nível de serviço | Acréscimo (un) | Paletes | Capital | Custo/ano (capital + espaço) | Benefício máx./ano | Custo ÷ benefício |
|---|---|---|---|---|---|---|
| 90% | 40.391 | 95 | R$ 239 mil | R$ 69 mil | R$ 851 mil | 8% |
| 95% | 52.066 | 107 | R$ 309 mil | R$ 83 mil | R$ 851 mil | 10% |
| 98% | 64.689 | 123 | R$ 383 mil | R$ 100 mil | R$ 851 mil | 12% |

- Espaço: em média sobram ~374 posições no seco, mas nos picos não: os dias com transbordo passariam de 5 para 54 no ano (+107 paletes). Aumentando só onde vale mais (18 itens com 80% do benefício) são +44 paletes, custo de R$ 50 mil por ano contra R$ 675 mil de benefício, e 14 dias de transbordo.
- Giro e vencimento: nenhum item corre risco. A cobertura mediana é de ~14 dias (máxima de 62), contra janela de venda de 111 a 227 dias (vida útil × vida restante na chegada − mínimo de venda). O 007 entrega produto fresco.
- Sensibilidade: se o ponto de pedido também cobrir a diferença de 6 dias na média do prazo (15 − 9), o acréscimo sobe para ~89 mil unidades, 151 paletes e R$ 131 mil por ano; continua compensando, mas pesa mais no espaço (73 dias de transbordo).
- Resposta à pergunta: aumentar o estoque de segurança custa cerca de 10% do que o corte faz perder; o limite é o espaço nos picos, não o dinheiro nem o vencimento.

Conferência: os 60 itens ativos entraram; o corte do ano-base (15,8%) é coerente com o de 24 meses (16,3%); nenhum item com dado vazio. Valores em escala 10% (multiplicar por ~10, de forma linear, para a escala completa). Não modelado: custo de transbordo, mudança de frete e eventual custo de pedidos maiores.

**Leitura e próximos passos:**
1. O 007 deve ser tratado por pontualidade (e planejado com o prazo real), não por qualidade do lote.
2. Aumentar o estoque de segurança de forma direcionada (itens que concentram o benefício) e conversar com o 007 sobre pontualidade.
3. Olhar o SUP-009 (padrão de atraso parecido).
4. Validar na Fase 4 (ponto de pedido) e na Fase 6 (simulação).

**Status:** estimativa sustentada nos dados, com as premissas acima; a causa do atraso do fornecedor não está nos dados.

---

## 9. Fornecedor 014 (resfriado): o mesmo problema do 004 em produto de vida curta

**Pergunta:** o 014 recusa 55% das cargas no resfriado. É problema de frio, de prazo ou de idade do lote, e o que fazer?

**Minha primeira ideia:** em produto de vida curta é mais complicado mudar as regras de aceitação, mas pode ser possível. Antes, eu quero entender se é possível o fornecedor expedir em até 2 dias após a produção, ou seja, se o produto pode chegar ao galpão com mais vida útil. Eu pensaria nisso primeiro, antes de mexer na regra. O regime de exceção já abarcaria esse produto, mas aí teria de haver exceções demais.

**O que os dados mostram** (Fornecedor 014 = `supplier_id` 13, 5 itens ativos, 2.099 cargas; dataset 10%)

| | Fornecedor 014 | Demais do resfriado |
|---|---|---|
| Cargas recusadas | 54,9% | 0% |
| Vida útil restante na chegada | 58% | 88% |
| Idade média do lote na chegada | ~23 dias (42% da vida) | ~5 dias (12%) |
| Temperatura média do caminhão | 3,17 °C | 3,14 °C |
| Exposição na doca (min) | 15,7 | 23,3 |
| Atraso médio na entrega | 0,16 dia | 0,61 dia |
| Corte em 24 meses | 38,6% | 2,9% |
| Corte em 24 a 26/dez | 47,5% | 5,6% |

- Não é frio nem pontualidade. Todas as 1.153 recusas foram por vida útil.
- Itens (vida útil): suco SKU000506 (21 dias, concentra a margem, corte de 40,6%), laticínio SKU000468 (30), laticínios SKU000471 e SKU000522 (60) e frios SKU000477 (90).
- Os recusados ainda eram vendáveis: todos tinham mais dias de validade que o mínimo de venda (no suco, ~12 dias contra 6).
- A regra dos 70% não separa o velho do novo: as aceitas chegam com 58,7% e as recusadas com 57,9% de vida restante; 87% das aceitas estavam abaixo de 70%; das cargas abaixo de 70%, 42% passam. Só ~7% dos pedidos cumprem o critério de 70% hoje, mas 45% das cargas são aceitas (946 de 2.099; unidades diferentes, pedido e carga), outro sinal de aplicação inconsistente.
- Estoque no Natal: 108 unidades em 24/dez, com 3 dos 5 itens zerados.
- Dinheiro (estimativa, limite superior): margem do 014 de R$ 1,60 mi em 24 meses; o corte em excesso (acima de 2,9%) custa ~R$ 0,9 mi, cerca de 56% da margem do próprio fornecedor (no 004 era 23%).
- A causa está antes do transporte: o lote foi fabricado antes de o pedido ser feito (em média 4,5 dias antes no suco e 33,5 dias antes nos frios, por item). O fornecedor despacha estoque parado, e o transporte leva ~4 dias (4,1 a 4,2 em todos os itens).

Cálculo da proposta (ordem de grandeza, a confirmar): a idade máxima do lote para passar nos 70% é 30% da vida útil: suco 6,3 dias, laticínio de 30 dias 9, laticínios de 60 dias 18, frios 27. Com expedição em até 2 dias após a produção e ~4 dias de transporte, o lote chegaria com ~6 dias e passaria em todos os itens (no suco, por pouco). Só reduzir 2 dias na idade atual faria passar apenas 22% dos pedidos; o ganho vem de o fornecedor passar a expedir produto recém-fabricado.

Isso precisa ser acordado com o fornecedor. Os dados não dizem se o 014 consegue produzir sob pedido ou expedir em até 2 dias após a produção; hoje ele despacha estoque produzido semanas antes. É uma condição a negociar (prazo máximo entre produção e expedição, por item), não uma premissa. O plano do 004 pode usar o mesmo argumento: o lote chega com 42% da vida gasta, os outros chegam com 12%.

**Leitura e próximos passos:**
1. Primeiro, conversar com o 014 sobre expedir em até 2 dias após a produção (acordo a fechar com o fornecedor; inclui capacidade, custo e frete).
2. Só depois mexer na regra de aceitação. Em produto de vida curta o regime de exceção cobriria quase toda carga, então corrigir na origem é mais sólido.
3. Se for ajustar a regra, usar dias restantes por item (mínimo de venda mais folga), não só porcentagem.
4. Levantar com o comercial o tempo de prateleira no cliente (resfriado vence rápido).
5. Medir na simulação (Fase 6) o corte evitado contra o risco de vencimento.

**Limites:** o 014 tem só 5 itens e R$ 1,6 mi de margem; o preço dele não tem desconto que compense (o laticínio custa em média R$ 8,74 contra R$ 5,76 nos demais, mas são itens diferentes, então não dá para concluir). O transporte de ~4 dias é o observado nos dados.

---

## 10. Por que a perda de frio disparou em janeiro de 2026

**Pergunta:** a perda de frio em jan/2026 foi de 9,84% do expedido, contra ~1% nos outros meses. O que aconteceu?

**Minha primeira ideia:** primeiro eu verificaria os registros de manutenção e de temperatura da doca, porque não é normal a perda subir tanto. Mas é estranho ser só uma parte: se a doca ou o resfriamento tivessem falhado, eu esperaria perder tudo ou quase tudo. Por isso também falaria com os fornecedores, para saber se aconteceu algo do lado deles.

Também sugiro à Qualidade um piloto com os 7 fornecedores de frio: medir a temperatura ao abrir o caminhão, antes de descarregar, com a tolerância definida pela Qualidade. Fora da tolerância, fazer uma inspeção mais detalhada ou devolver. Se essa checagem já existe, o ponto é garantir que seja cumprida.

**O que os dados mostram** (dataset 10%, valores a custo):
- Perda de frio em jan/26: 216.109 unidades, R$ 2,30 milhões, contra cerca de R$ 0,23 milhão num mês típico (mediana). Os 9,84% dividem a perda por tudo o que foi expedido, inclusive o seco; só sobre o frio expedido são 26%.
- Nas cargas recebidas de 5 a 20/jan, 453 de 1.181 paletes frios foram perdidos (R$ 2,21 milhões, 126 produtos). Resfriado: 34 em cada 100 (resto do período: 1). Congelado: 44 em cada 100 (resto: 8). A baixa vem em geral no dia seguinte, quase sempre o palete inteiro.
- Tempo fora do frio na doca (mediana): 47 a 54 min, contra 18 a 21. Mas o tempo não explica tudo: com até 20 min, perderam-se 16% na janela contra 0,3% fora dela.
- Perda parcial dentro do mesmo caminhão (5 a 18/jan): de 70 caminhões com 4 paletes ou mais, 68 perderam só uma parte, 1 tudo e 1 nada.
- A perda subiu nos 7 fornecedores de frio; em 6 passou de 37 em cada 100 paletes e o outro ficou em 24 (só 17 paletes). Um fornecedor sozinho não explica.
- No resfriado, cargas que chegaram entre 4 e 8 °C perderam 41 a 50 em cada 100, contra 26 a 36 nas mais frias. No congelado não há padrão claro.

Sobre a proposta do piloto:
- A checagem já está prevista no [POP-01](sops/POP-01_recebimento_refrigerado.md): congelado aceita até -18 °C, quarentena de -18 a -15, recusa acima de -15; resfriado aceita de 0 a 8 °C. Falta confirmar se é cumprida.
- Na base não há carga fria recusada por temperatura nos 24 meses, e cerca de 1 em cada 6 paletes de congelado entrou acima de -18 °C.
- Sozinha, a checagem não teria evitado a perda de janeiro: as cargas estavam abaixo do limite de recusa. Vale medir também a temperatura do produto, não só a do caminhão.

**Hipótese (não confirmada):** algo falhou no recebimento nessas duas semanas (refrigeração da doca ou porta aberta, por exemplo), e a demora piorou o efeito. A base não tem temperatura da doca, das câmaras nem do produto.

**Próximos passos:**
1. Registros de temperatura e manutenção da doca, hora a hora.
2. Saber como se decide que um palete está perdido.
3. Temperatura do produto na saída do fornecedor e na chegada.
4. Piloto de verificação com a Qualidade.
5. Cumprir o tempo máximo de doca do POP-01.

---

## 11. Paletes fora da estante mesmo com vaga

**Pergunta:** em cerca de 1 a cada 5 dias há palete fora da estante, e alguns dias passam de 100% da capacidade. Por quê?

**Minha primeira ideia:** primeiro eu procuraria entender com o responsável da área por que há paletes no chão mesmo com espaço nas estantes. A resposta mais óbvia seria que os lugares vazios são reservados para outro SKU, que está para chegar ou que tem mais espaço planejado do que precisa. Isso explica só parte: dias acima de 100% apontam para erro na programação de compra ou na previsão de demanda. Eu verificaria três pontos: o responsável, a previsão de demanda e a programação de pedidos comparada com a previsão.

**O que os dados mostram** (dataset 10%, 731 dias):
- Dias com palete fora da estante: seco 137, resfriado 175, congelado 134. Acima de 100% da capacidade: 36, 12 e 22.
- Nesses dias as estantes não estavam cheias (mediana: seco 92%, resfriado 82%, congelado 89%).
- Os endereços de separação têm produto fixo; os de reserva não (cada um recebeu de 8 a 65 produtos em 24 meses).
- Vagas vazias ao fim do dia (mediana, reserva / separação / paletes fora): seco 87 / 22 / 53; resfriado 42 / 3 / 14; congelado 21 / 0 / 10.
- Quando um palete foi guardado fora, já havia reserva suficiente na noite anterior em 81% dos casos no seco, 94% no resfriado e 90% no congelado.
- 91% dos paletes guardados fora voltam para a estante, em geral no dia seguinte.
- Compras, no seco: em ago/25 chegaram 1.869 paletes para 1.365 pedidos pelos clientes (compra de 1.980 contra média mensal de 1.566), com atraso de fornecedor estável. Set/25 teve 15 dias acima de 100%. Abr/25 teve sobra parecida sem passar de 100%, porque o armazém estava mais vazio.

O que revi: eu achava que armazéns assim separavam o espaço por SKU. Aqui isso vale só para a separação, então a vaga reservada para outro produto não explica a maior parte dos paletes fora.

**O que os dados não mostram:** o motivo de o palete ficar fora e a previsão de demanda (a base não guarda nenhum dos dois). Eu consideraria falta de tempo ou de pessoal para guardar; na minha experiência, essa justificativa às vezes esconde um problema de método, então eu mediria antes de concluir.

**Próximos passos (5W2H):**

| Item | Plano |
|---|---|
| O quê | Registrar o motivo de cada palete deixado fora da estante |
| Por quê | Há vaga e mesmo assim o palete fica fora |
| Onde | Seco, resfriado e congelado |
| Quando | A cada turno, por 2 semanas |
| Quem | Líder da área |
| Como | Marcar "sem vaga", "vaga de outro produto", "falta de tempo ou de pessoa" ou "outro" |
| Quanto | Planilha simples, sem investimento (só o tempo da equipe; estimativa) |

Além disso: antes de liberar uma compra, comparar o que vai chegar com os lugares livres.

---

## 12. Acuracidade do estoque: onde o sistema e a prateleira não batem

**Pergunta:** em 4.431 contagens, 179 não bateram (4,0%). Onde estão os erros e por que acontecem?

**Minha primeira ideia:** antes de tudo, é preciso saber como a contagem é feita (por blocos ou prateleiras) e onde estão os erros; se ela não for por áreas, recomendo planejar uma contagem por áreas para localizar o problema. Para um produto encontrado fora do lugar, eu verificaria onde ele deveria estar: no mesmo corredor, em outro local ou em outro setor.

**O que os dados mostram** (dataset 10%, 24 meses):
- Motivos registrados: erro de contagem 114, produto encontrado onde não era esperado 49, guardado no lugar errado 11, não encontrado 5.
- A contagem é por endereço, cerca de 7 por dia, espalhados, e não por blocos.
- No seco, o corredor 2 tem 5,8 diferenças a cada 100 contagens, contra 3,2 no corredor 1. O trecho das posições 12 a 22 chega a 8,6 (25 em 292, amostra pequena).
- Os 49 produtos achados fora do lugar eram todos do mesmo setor; 19 vinham de outro corredor. No corredor 2 do seco, 19 dos 31 eram do corredor 1. (O endereço de origem foi deduzido da correção feita pelo sistema no mesmo dia.)
- De 84.743 paletes guardados na reserva, 791 tiveram o endereço corrigido depois (0,9%).
- A taxa é de 2,0% no turno 2 contra 0,65% no turno 1. Um dos quatro operadores responde por 520 dos 791 casos (2,4% contra cerca de 0,4% nos demais), nos três setores.

Sobre o operador: a concentração não prova falha da pessoa. Pode ser treinamento, equipamento, coletor ou o tipo de tarefa que recebe. É preciso observar o trabalho antes de concluir.

**Minha proposta:** contagem e armazenagem são atividades distintas, mas a solução é relativamente simples: ao final da contagem, quem conta preenche um formulário de observações, enviado ao responsável da área, que analisa os problemas e age para evitar a recorrência. Acredito que o erro de guarda decorra de falhas na informação que chega à equipe. Recomendo um checklist diário, entregue no início do turno, com o que vai chegar e onde será armazenado. Se possível, identificar cada rua com uma cor, repetida no checklist.

**O que os dados não mostram:** a causa do erro, a informação que a equipe recebe e como as correções fora da contagem são descobertas.

**Próximos passos:**
1. Contar de uma vez as posições 12 a 22 do corredor 2 do seco (cerca de 130 endereços, estimativa) e um trecho de comparação no corredor 1.
2. Formulário com campos fixos (onde foi achado, onde deveria estar, produto, data, turno), também usado por quem separa pedidos, com resposta do responsável em até uma semana.
3. Piloto do checklist com cores no turno 2, comparando antes e depois.
4. Observar o trabalho e reforçar o treinamento do procedimento de guarda.
5. Avaliar a leitura do código do endereço na guarda, com alerta do sistema se estiver errado.

---

## 13. Fornecedor 009: o prazo combinado não é o prazo real

**Pergunta:** o 009 atrasa em 80 de cada 100 pedidos. O que fazer?

**Minha primeira ideia:** o prazo combinado de 7 dias não reflete o processo real do fornecedor, de cerca de 12 dias: o atraso é a regra, não a exceção. Eu ajustaria o estoque de segurança à realidade e, em paralelo, iniciaria um trabalho com o fornecedor para reduzir o prazo de entrega.

**O que os dados mostram** (Fornecedor 009 = `supplier_id` 8, seco, 24 itens; dataset 10%, 24 meses):
- Prazo combinado de 7 dias; real de 12,1 em média. Em nenhum mês a média ficou perto de 7 (de 10,6 a 15,3).
- Nenhuma carga recusada. De cada 100 unidades pedidas pelos clientes, 18 não são entregues (nos demais do seco, sem o 004, o 007 e o 009, cerca de 2).
- 98% das unidades não entregues foram pedidas quando o item estava sem estoque.
- Margem dos itens do fornecedor (preço menos custo): R$ 3,2 mi.

**Teste da ideia** (ano-base nov/25 a out/26; estimativas):
- Planejar com 12 dias fixos não basta: só 54 de cada 100 pedidos chegam em até 12 dias; para 95, são 21 dias.

| Planejamento | Estoque de segurança (un) | Custo por ano |
|---|---|---|
| 7 dias (premissa do planejamento atual) | 5.949 | referência |
| 12 dias fixos | 7.790 | + R$ 10 mil |
| 12 dias com a variação | 18.091 | + R$ 26 mil |
| Meta: 12 dias, variando a metade | 11.410 | + R$ 16 mil |
| Meta: 9 dias, variando a metade | 10.645 | + R$ 15 mil |

- O cenário com variação exige cerca de R$ 85 mil a mais em estoque; o benefício máximo é de R$ 333 mil de margem por ano. Nenhum item ficou com risco de vencimento.
- Premissas: meta de não faltar em 95% das vezes; custo de capital de 15% ao ano; cálculo estático, ainda não simulado.

**Proposta (5W2H):**
- O quê: ajustar o estoque de segurança e trabalhar prazo e regularidade com o fornecedor.
- Por quê: reduzir a falta de produto causada pelos atrasos.
- Quem: PCP/estoque (ajuste) e Compras (fornecedor).
- Onde: parâmetros do planejamento e reunião com o fornecedor.
- Quando (sugestão): ajuste imediato; reunião em até 2 semanas; acompanhamento mensal.
- Como: mostrar o histórico, entender a causa do atraso e combinar prazo e variação máximos. Como a reserva calculada é quase o dobro do estoque médio atual, o aumento deve ser feito em etapas, começando pelos itens que mais faltam, e revisto conforme o fornecedor regularizar o prazo.
- Quanto (estimativa): cerca de R$ 85 mil em estoque e R$ 26 mil por ano.

**O que os dados não mostram:** por que o prazo cadastrado é de 7 dias e qual a causa do atraso no fornecedor.

---

## 14. Regra dos 70%: por que redesenhar a regra de aceitação

**Pergunta:** a regra de 70% de vida útil está funcionando? E por que o 004 não envia produtos mais novos?

**Minha primeira ideia:** a regra de 70% me parece arbitrária e precisa ser redesenhada, não apenas por causa da idade dos produtos do 004, mas porque ela gerou outros problemas que contribuíram para a empresa faturar menos do que poderia. Proponho critérios próprios para secos, refrigerados e congelados, considerando o giro de cada item. Em paralelo, combinaria com o fornecedor o envio de produtos com mais vida útil restante, com uma meta a estudar com Qualidade e Compras (80% como referência inicial).

Os problemas ligados à regra (dataset 10%, 24 meses):
- Venda não atendida (valor máximo): R$ 21,3 mi nos itens do 004 e R$ 3,0 mi nos do 014 (resfriado), os dois fornecedores com mais da metade dos paletes recusados.
- Aplicação inconsistente: dos paletes aceitos, 90 de cada 100 (004) e 87 de cada 100 (014) estavam abaixo de 70%.
- Vencimento: os itens do 014 somam 71 de cada 100 unidades vencidas no galpão (R$ 400 mil a custo). Ou seja, a regra barra muito e ainda deixa passar o que vence.
- A regra não é a única causa: o lote já sai velho do fornecedor.

Por que o 004 envia lote velho (seco):
- Não é demora nossa no pedido. Quando o pedido é feito, o lote já tem 136 dias de fabricado (mediana), contra 32 nos demais do seco.
- Pedir a cada 3 ou a cada 30 dias dá praticamente a mesma idade, e isso se repete em todos os trimestres (132 a 141 dias).
- É compatível com estoque parado no fornecedor, mas não prova intenção: pode ser produção em lotes grandes ou pouca saída.
- Hoje só 8 de 13.621 paletes chegam com 80% ou mais de vida útil.

Giro e novo mínimo (estimativas): mínimo = prazo mínimo de venda + dias para vender o que chega + folga. Um pedido típico dos itens A do 004 dura de 7 a 10 dias. O resultado depende da folga:

| Folga | Paletes do 004 que passariam |
|---|---|
| 30 dias | 99 de cada 100 |
| 60 dias | 80 de cada 100 |
| 90 dias | 59 de cada 100 |

- Premissas: giro pelo pedido típico dividido pela venda pedida por dia; não considera o estoque que já está na frente. Efeito no vencimento ainda não simulado.

**Proposta:**
1. Qualidade e Compras definem a folga de cada grupo, mais exigente onde há vencimento (resfriado).
2. Simular o vencimento antes de mudar a regra.
3. Perguntar ao fornecedor quando o lote é produzido e quanto tempo fica parado, e combinar idade máxima na saída, em etapas.
4. Registrar quem autoriza cada exceção e rever a regra em data marcada.

**O que os dados não mostram:** o motivo de o lote ficar parado no fornecedor, nem quanto da venda não atendida se deve à regra e quanto ao fornecedor.

---

## 15. Piloto da nova regra de aceitação

**Pergunta:** até onde dá para afrouxar a regra de aceitação sem prejudicar o cliente, as perdas, o espaço e o resultado?

**Minha primeira ideia:** antes de mudar a regra para todos, fazer um piloto com os 10 itens da curva A que têm maior retorno possível e afrouxar a folga até o ponto de equilíbrio. O limite mais importante é o cliente: o produto precisa chegar a ele com validade suficiente para ele vender.

Como testamos (dataset 10%, 24 meses; estimativas):
- Refizemos os 24 meses dia a dia, item por item, com os pedidos reais dos clientes. O modelo foi calibrado para reproduzir o corte real de cada item.
- Para o cliente, medimos as unidades entregues com validade abaixo do prazo mínimo de venda.
- Testamos a regra de 70% aplicada à risca, folgas de 150 a 0 dias, aceitar todas as cargas e uma validade mínima fixa por produto.

**O que os dados mostram:**
- Seco (8 itens, todos do 004): o equilíbrio é uma folga de 18 dias. Quem define é o item com a validade mais curta (SKU000447, 180 dias): com menos de 18 dias começa a vencer; com mais, o corte volta a subir. Com 18 dias:
  - o corte cai de 15–46% para 0–1,5%;
  - nenhum vencimento;
  - o cliente não piora;
  - cerca de 42 paletes a mais em média na zona seca;
  - ganho líquido estimado de R$ 4,45 milhões (limite superior).
- Resfriado (SKU000471, do 014): a regra também recupera a venda. Com a validade mínima fixa, 99 de cada 100 cargas passam e o corte cai de 31% para menos de 1%, sem aumento de vencimento. O outro item do 014 no piloto (SKU000506) ficou fora: o modelo não conseguiu reproduzir o vencido real dele.

Quatro achados que mudam o desenho da regra:
1. A regra de 70% aplicada à risca derrubaria o galpão: o corte iria para 78–93% nesses itens. Hoje são as exceções, sem registro, que mantêm a venda. A regra não está sendo seguida porque não funciona.
2. Espiral de recusa: quando a regra considera o tamanho da carga que chega, uma recusa aumenta o pedido seguinte. O pedido maior leva mais dias para ser vendido e é recusado de novo. No SKU000447, o corte chega a 56% com folga de 45 dias e a 96% com 60. A regra não pode depender do pedido "inflado" pela recusa anterior.
3. Uma folga proporcional de 10% da vida útil dá o mesmo resultado em todos os itens secos. É mais simples de explicar e aplicar do que um número de dias igual para tudo.
4. Uma premissa que caiu: testamos exigir que o cliente recebesse, além do mínimo de venda, o tempo entre os pedidos dele (como "tempo para vender"). No resfriado, isso dava uma validade mínima maior que a vida inteira do produto, e o corte iria de 3% para 49% nos itens A. Os dados não sustentam essa exigência: as devoluções por validade são praticamente iguais em todas as áreas (cerca de 0,15% das unidades vendidas), e o intervalo entre pedidos é irregular, ou seja, não mede quanto tempo o cliente leva para vender. Sem essa parcela, o corte do resfriado fica em 2,6%.

**Proposta: regra em 2 níveis** (para não pesar na operação diária):
1. Itens A (119, 80% das vendas): validade mínima na chegada calculada por produto, recalculada uma vez por mês: mínimo de venda + dias para vender um pedido normal + 10% da vida útil (de 36% a 40% da vida útil nos itens secos do piloto). Não olha o estoque do dia nem o tamanho da carga, então não tem espiral. No teste, corte de 0–1,8% no seco, sem vencimento.
2. Itens B e C: regra da área: mínimo de venda + 10% da vida útil, sem cálculo item a item.
- Na doca, o operador vê um número por item (tela ou etiqueta). Toda exceção é registrada com o nome de quem autorizou, e a regra é revista em data marcada.
- Para proteger o cliente, acompanhar todo mês as devoluções por validade; se subirem, rever o mínimo do item.
- Fica para depois, só se fizer falta: regra por cliente na expedição (lotes mais curtos para quem vende mais rápido).

**O que os dados não mostram:** o tempo real que o cliente leva para vender e o custo de usar o overflow no pico, quando a zona seca já passa de 98%.

---

## 16. A regra de aceitação nos 119 itens da curva A

**Pergunta:** a regra de validade mínima por produto, testada no piloto, funciona em todos os itens da curva A?

**Minha primeira ideia:** o resultado mostra uma otimização interessante, mas que exige cautela. Antes de considerar a regra consolidada, esses itens precisam de acompanhamento constante por pelo menos um trimestre.

**O que os dados mostram** (dataset 10%, 24 meses; estimativas; 112 dos 119 itens reproduzidos pelo modelo; curva A pela receita vendida, unidades entregues × preço, até 80% do acumulado):

| Área | Itens | Falta de produto: hoje → com a regra | Vencido (unidades) | Ganho estimado em 24 meses |
|---|---|---|---|---|
| Seco | 62 | 8,8% → 3,0% | 4.971 → 0 | R$ 4,99 milhões |
| Resfriado | 30 | 3,0% → 2,6% | 1.279 → 1.424 | R$ 0,15 milhão |
| Congelado | 20 | 0,5% → 0,6% | 0 → 0 | cerca de zero |

- Nenhum item piorou. Melhoraram 11: os 10 itens secos do Fornecedor 004 e um resfriado do 014 (SKU000471).
- Quase todo o ganho vem do 004 (R$ 4,97 milhões). Nos outros fornecedores a regra não muda o resultado.
- A validade mínima calculada fica em torno de 37% da vida útil no seco e no congelado e de 44% no resfriado; 99 a 100 de cada 100 cargas passam.
- O cliente não piora: as unidades entregues abaixo do prazo mínimo de venda ficam iguais (0,33% no resfriado e praticamente zero no seco).
- Pontos de atenção: o vencido do resfriado sobe 145 unidades (11%) e a zona seca precisa de cerca de 47 paletes a mais em média.
- A regra não resolve a falta de produto do 007 (até 23%) e do 009 (até 21%): ali a causa é o atraso de entrega, que tem plano próprio (entradas 8 e 13).
- Sete itens resfriados ficaram fora, porque o modelo não reproduziu o vencido real deles; entre eles o SKU000506, do 014.

**Proposta: implantar com acompanhamento de pelo menos um trimestre**
- Indicadores mensais, por item: falta de produto, vencido, devoluções por validade, ocupação da zona seca e exceções autorizadas na doca.
- Gatilhos para rever o mínimo do item: vencido ou devoluções por validade acima do patamar de hoje por dois meses seguidos.
- Quem: Qualidade/Recebimento (regra e exceções), PCP/Estoque (indicadores) e Compras (fornecedores 004 e 014).
- Quando: revisão mensal; decisão de manter, ajustar ou recuar ao fim do trimestre.

**O que os dados não mostram:** o comportamento real dos clientes com validade mais curta e o custo do espaço extra nos picos.

---

## 17. Estoque de segurança ligado ao erro da previsão

**Pergunta:** quanto estoque de reserva cada item precisa para cobrir o erro da previsão e o atraso do fornecedor, e quanto isso custa em dinheiro e em espaço?

**Minha primeira ideia:** a proteção deve mudar por grupo. Nos itens A, o ideal é não faltar, mesmo que sobre estoque; nos B e C, aceito alguma falta, porque estoque demais de item C ocupa espaço que os A e B precisam. A reserva dos A cobre o erro da previsão e o atraso do fornecedor; a dos B e C, só o erro da previsão. Como o espaço já é um problema, minha segunda ideia foi comprar quantidades menores com mais frequência, para girar o estoque mais rápido, desde que o custo logístico compense. As compras são geradas pelo sistema e o frete é pago por nós, direta ou indiretamente (no preço do produto).

**Como testei:** refiz o ano de nov/2025 a out/2026 dia a dia, com a venda real de cada dia, o estoque real de partida e os prazos e recusas sorteados entre as compras reais de cada fornecedor no mesmo mês. Só a regra de compra muda; a previsão é a do problema anterior (regressão com nível dos últimos 180 dias, sem dias de promoção, e média móvel de 52 semanas nos itens CZ). A reserva é o erro da previsão no prazo de entrega multiplicado por um fator de proteção: A 99, B 95, C 90 e CZ 85 em cada 100 compras sem faltar (A 99 é minha escolha; B, C e CZ são escolhas do Claude, ainda vão ser analisadas). A regra de hoje, simulada, reproduz o estoque real (548 mil unidades contra 547 mil) e uma falta de 8,2% (real: 7,6%). Scripts: [src/safety_stock_forecast.py](../src/safety_stock_forecast.py) e [src/safety_stock_simulation.py](../src/safety_stock_simulation.py); resultado em [reports/phase4/04g_estoque_seguranca_resumo.csv](../reports/phase4/04g_estoque_seguranca_resumo.csv).

**O que os dados mostram** (dataset 10%, ano de teste; estimativas; 5 repetições por cenário, variação de cerca de 0,3 ponto na falta):

| Cenário | Falta de produto | Capital médio em estoque | Dias acima da capacidade (seco / resfriado / congelado) |
|---|---|---|---|
| Regra atual (simulada) | 8,2% | R$ 3,58 milhões | 5 / 0 / 13 |
| Reserva por grupo | 4,8% | R$ 4,63 milhões | 69 / 131 / 94 |
| Reserva por grupo, A com 99,5 | 5,2% | R$ 4,86 milhões | 78 / 169 / 115 |

- Fora os fornecedores com recusa crônica (004 e 014), a falta cai de 3,1% para 0,4% nos A, de 5,0% para 1,8% nos B e de 8,3% para 4,1% nos C. Nos atrasados: 007, de 13,8% para 2,1%; 009, de 17,4% para 3,1%.
- No 004 (29% para 24%) e no 014 (37% para 25%) a falta continua alta: reserva não resolve recusa de carga.
- O capital sobe 29% (cerca de R$ 1,04 milhão), quase todo nos itens A (+103 paletes; B +4; C +2). Reduzir a reserva do C liberaria quase nada de espaço: quem ocupa é o A.
- A 99,5 não reduz a falta e ocupa mais espaço: fica 99.
- O prazo que entra na conta é o prazo médio real do fornecedor. Com o prazo combinado, B e C ficam piores que hoje.
- Ganho máximo: até R$ 3,6 milhões de margem por ano (supondo que toda falta vira venda perdida). O capital a mais custa cerca de R$ 157 mil por ano (15% ao ano).
- A estimativa de +2% de capital da primeira análise (resumo da Fase 4) não se sustenta: simulando o ano, o capital sobe 29%. O ponto de pedido também não é "sem relação com o prazo": contando as compras já a caminho, a posição de pedido acompanha o prazo do item (correlação de 0,82; o 0,09 do resumo olhava só o estoque na prateleira). O que falta à regra de hoje é a reserva, não o prazo.

**Compras menores no resfriado (o gargalo de espaço):**

| Quantidade por compra | Ocupação média | Dias acima da capacidade | Compras por ano | Caminhões por ano | Falta no resfriado |
|---|---|---|---|---|---|
| Como hoje | 95% | 131 | 9.428 | 1.389 | 1,4% |
| 75% | 90% | 75 | 12.035 | 1.415 | 1,5% |
| 50% | 85% | 21 | 17.621 | 1.441 | 1,7% |

- Os fornecedores do resfriado já entregam quase todo dia, com caminhões de 4 a 6 paletes na mediana (a maior carga registrada é 26). Comprar menos de cada vez quase não aumenta os caminhões (+2% a +4%); o que aumenta é o número de compras (+28% a +87%).
- Custo do frete (estimativa, valor de mercado): R$ 8,72 por km rodado, média nacional de agosto de 2026 (Índice de Frete Rodoviário da Edenred Repom), sem o adicional de carga refrigerada, vezes 300 km de ida e volta (premissa minha, a confirmar) = R$ 2.616 por viagem.
- Custo de cada compra a mais, gerada pelo sistema (estimativa): não achei referência brasileira. Usei dois pontos: R$ 0 (compra totalmente automática, só o frete conta) e R$ 82 (US$ 14 × R$ 5,87, cotação de 18/nov/2026), o extremo baixo do intervalo de US$ 14 a mais de US$ 54 por pedido de compra publicado pelo APQC. O valor de US$ 55 da mediana do APQC cobre o processo inteiro, inclusive a entrega física, e por isso foi descartado.

| Por ano (dataset 10%) | 75% | 50% |
|---|---|---|
| Caminhões a mais | 25 | 51 |
| Frete a mais | R$ 66 mil | R$ 134 mil |
| Compras a mais (R$ 0 / R$ 82 cada) | R$ 0 / R$ 214 mil | R$ 0 / R$ 673 mil |
| Dinheiro parado a menos (15% ao ano) | R$ 11 mil | R$ 25 mil |
| Margem perdida pela falta um pouco maior | R$ 22 mil | R$ 63 mil |
| Custo líquido | R$ 77 mil a R$ 291 mil | R$ 172 mil a R$ 846 mil |
| Dias acima da capacidade evitados | 56 | 110 |
| Custo por dia evitado | R$ 1,4 mil a R$ 5,2 mil | R$ 1,6 mil a R$ 7,7 mil |

O frete quase não muda, porque os caminhões já chegam vazios. O custo está em quantas compras a mais o sistema e o recebimento absorvem. Reduzir a quantidade só compensa se um dia acima da capacidade no frio custar mais que a última linha da tabela.

**Onde o projeto para:** a escolha entre 100%, 75% e 50% depende do que custa um dia acima da capacidade no resfriado, e o projeto não tem esse número: não há custo de transbordo, de câmara de terceiros ou de perda de validade para o frio. Além disso, o simulador mede a ocupação, mas não trava o estoque pela capacidade, então não mostra o que acontece no recebimento, na guarda e na separação quando o espaço acaba. Sem esses dois dados, qualquer escolha seria palpite. Fica em aberto como pergunta para a empresa: quanto custa, de fato, um dia acima da capacidade no resfriado?

**Fonte do único custo de espaço do projeto (R$ 344 por posição de palete ao ano, seco), usado nas entradas 8 e 13:** é uma premissa do projeto, não um dado da operação nem de mercado. A conta está em [src/scenario_safety_stock_supplier007.py](../src/scenario_safety_stock_supplier007.py) (linha 10): R$ 24 por m² por mês × 16.500 m² × 12 meses ÷ 13.824 posições de palete do seco = R$ 343,75. As 13.824 posições vêm do layout ([docs/layout.md](layout.md)). O aluguel de R$ 24 e a área de 16.500 m² vêm da configuração do projeto (`config/parameters.yaml`), definidos na construção, e ainda não revisei como foram escolhidos; não constam em [docs/assumptions.md](assumptions.md). Como referência de mercado, o aluguel pedido de galpões logísticos de alto padrão no Brasil foi de R$ 30,4 por m² por mês no primeiro semestre de 2026 (JLL) e de R$ 35,10 no terceiro trimestre (Binswanger). Com R$ 35,10 o custo subiria para cerca de R$ 503 por posição ao ano (+46%). Esse valor não entra em nenhuma conta desta entrada; está aqui para explicar por que não há custo equivalente para o frio.

**O que os dados não mostram:** o custo real de uma compra gerada pelo sistema, se o fornecedor aceita pedidos menores, se o frete do fornecedor é cobrado à parte ou já está no preço, e se os 300 km são realistas.

*Nota de 7/dez: a previsão usada nesta entrada tinha informação do futuro (classes ABC/XYZ e promoções). Refeita sem isso, o capital sobe cerca de 32% em vez de 29%; a falta e a ocupação ficam praticamente iguais. Ver a entrada 19.*

---

## 18. Quanto do vencido vem de FEFO violado, e quanto custa furar o FEFO

**Pergunta:** quanto das 81.421 unidades vencidas vem de separar fora da ordem de validade (FEFO, "vence primeiro, sai primeiro") e, indo um passo atrás, quanto custa furar o FEFO no total, não só em um item? A resposta diz se dá para flexibilizar a regra ou se é preciso seguir à risca.

**Minha primeira ideia:** olhar o volume de pedidos do item que venceu: se o item é de giro rápido, provavelmente foi falha do FEFO. E antes de decidir qualquer coisa, responder quanto custa furar o FEFO, em dinheiro e somando tudo, porque é isso que diz se dá para flexibilizar. Para a regra de flexibilização, escolhi olhar a validade restante do lote velho: pode-se pular o lote velho se ele ainda tiver pelo menos X dias de validade restante.

**Como testei:** primeiro conferi o que o dado chama de "vencido": o lote é baixado sempre 1 dia depois de perder o prazo mínimo de venda (não depois da data de validade), e nenhuma separação saiu de lote abaixo desse mínimo. Os movimentos fecham com o estoque de cada um dos 62.611 lotes (diferença zero). Depois fiz três medidas: (1) o teto, contando só as unidades de lotes mais novos separados enquanto o lote velho que viria a vencer ainda estava vendável; (2) o contrafactual, refazendo lote a lote os 24 meses com a mesma venda de cada dia, mudando só qual lote sai (o real e as regras usam o mesmo motor, e o real reproduz exatamente as 81.421 unidades e R$ 571.534); (3) a demanda cortada, para ver se unidades que venceram poderiam ter atendido pedidos não atendidos. A regra de tolerância X conta a validade restante do lote velho menos o mínimo de venda do produto. Scripts em [src/fefo_expiry/](../src/fefo_expiry/) (00 a 06); resultados em [reports/phase4/fefo/](../reports/phase4/fefo/).

**O que os dados mostram** (dataset 10%, 24 meses; estimativas; valores a custo do produto):

| Medida | Resultado |
|---|---|
| Vencido no período | 81.421 un, 234 lotes, R$ 571.534 (resfriado 65.071 un; seco 16.350; congelado 0) |
| Vencido dos fornecedores 004 e 014 | 64.367 un (79%) |
| Teto: unidades que poderiam ter saído se o lote velho fosse pego antes | 931 un (1,1%), R$ 6.734 (1,2%), em 7 dos 234 lotes |
| Contrafactual com FEFO perfeito | 81.421 un e R$ 571.534: nada muda; 12 lotes mudam, 667 un deixam de vencer e 667 un passam a vencer em outros |
| Demanda cortada com lote que depois venceu em estoque | 0 un (7,4% do pedido é cortado, 83% disso sem nenhum estoque vendável) |

- Com a venda fixa, o vencido total não depende da ordem de saída: é o que entrou menos o que saiu menos as outras perdas. O FEFO só mudaria o vencido se as unidades poupadas atendessem pedidos hoje cortados, e isso não acontece: nenhum corte do item ocorreu enquanto um lote que depois venceu estava vendável em estoque.
- **Minha ideia do giro rápido não se confirma.** O terço de itens de giro mais rápido concentra 61.690 das 81.421 unidades vencidas, mas o teto de FEFO nele é de 0,5% (no giro lento, 3,5%). Os itens rápidos vencem porque o lote é enorme, não porque foi separado fora da ordem.
- **Causa dos lotes vencidos** (estimativa, critério por lote): lote maior que a venda do item na janela de venda, 107 lotes, 68.712 un, R$ 466 mil (84%); lote que cabia, mas sobrepôs outros lotes, 124 lotes, 12.117 un, R$ 101 mil (15%); FEFO violado, 3 lotes, 592 un, R$ 4.227 (0,7%). A causa é compra maior que a venda possível na janela, concentrada em 004 e 014, que chegam com pouca validade (entradas 14 a 16).
- A primeira análise (resumo da Fase 4) mostrava FEFO violado em 19,3% dos SKU-dias (15,6% das unidades). Isso continua certo como medida de violação, mas quase não vira vencimento.

**Quanto custa furar o FEFO:**

| Custo | Resultado |
|---|---|
| Vencimento causado pela violação | perto de zero: teto de R$ 6,7 mil em 24 meses, líquido R$ 0 no contrafactual |
| Devolução por validade curta (EXPIRING_SOON) | 73.088 un, todas descartadas, R$ 550.719 a custo (R$ 789.411 a preço); a taxa é plana em todas as faixas de validade restante na saída (0,13% a 0,16%) e a validade mediana das linhas devolvidas é igual à das demais: nos dados, não depende do FEFO |
| Reclamação ou perda de cliente por validade curta | sem dado |

**Quanto custa cumprir o FEFO à risca:** não há dado de tempo, então o custo por ocorrência é **premissa minha** (R$ 5, 10 e 20, em torno de 10 a 20 minutos de operador). Uma ocorrência é um dia em que a separação de um item teve de ir a lote diferente do real. A maior parte das unidades já sai da reserva (77%), então o esforço é buscar outro palete, e não um reabastecimento extra.

| Regra | Ocorrências em 24 meses | Custo a R$ 5 / R$ 10 / R$ 20 | Unidades que mudam de lote | Vencido |
|---|---|---|---|---|
| X = 14 dias | 310 | R$ 1,6 mil / 3,1 mil / 6,2 mil | resfriado 0,4%; seco 0 | igual |
| X = 30 dias | 1.926 | R$ 9,6 mil / 19,3 mil / 38,5 mil | resfriado 2,5%; seco 0,4% | igual |
| X = 60 dias | 3.903 | R$ 19,5 mil / 39,0 mil / 78,1 mil | resfriado 5,6%; seco 1,2% | igual |
| FEFO à risca | 47.783 | R$ 239 mil / 478 mil / 956 mil | resfriado 5,6%; seco 14,9%; congelado 19,7% | igual |

O benefício máximo possível é R$ 6.734. Cumprir à risca só compensaria se cada ocorrência custasse menos de R$ 0,14; com X = 30 dias, menos de R$ 3,50.

**O que isso significa:** não precisa seguir o FEFO à risca para proteger o vencido: a ordem de saída não é o que faz o produto vencer. O vencido pede atacar o tamanho da compra e a validade que o fornecedor entrega (entradas 14 a 16). Flexibilizar é barato e seguro nestes dados, mas não há impacto significativo: o vencido é igual em todas as regras testadas. Antes de abrir mão do FEFO na operação real, ainda falta medir o que o cliente faz com produto de validade mais curta.

**O que os dados não mostram:** o custo real de buscar outro palete (tempo, deslocamento, endereço), reclamações e perda de clientes por validade curta, e o que acontece com as perdas por falha de frio quando o lote que sai muda (com FEFO à risca, 3.411 unidades de baixas ligadas a um lote específico não teriam estoque nele; não avaliei o efeito). A classificação de causa e a demanda por item são estimativas.

---

## 19. Previsão de demanda por item

**Pergunta:** qual método de previsão erra menos a venda de cada item durante o prazo de entrega, e quanto isso vale em dinheiro?

**Minha primeira ideia:** usar uma regressão com o histórico de vendas e as datas especiais (Natal e promoções), em vez de repetir só a média do passado. Quanto mais simples o método, melhor, e ele precisa ser testado de forma justa: a previsão de cada dia só pode usar o que se sabia até o dia anterior.

**Como testei:** "andando no tempo". Cada dia de nov/2025 a out/2026 é uma previsão: uso só o que se sabia até a véspera e comparo com o que o item vendeu de fato nos dias seguintes. O erro que importa é o do total vendido durante o prazo de entrega (resfriado e congelado 4 dias, seco 10), somado e ponderado pela venda (item grande pesa mais). Demanda = quantidade pedida, para não esconder o corte. Itens divididos em grupos ABC (receita) e XYZ (variação da venda diária). Métodos comparados: ingênuo (mesmo dia da semana passada), média móvel de 4 e de 52 semanas, suavização exponencial, Croston (venda intermitente) e a regressão (dia da semana, Natal, pós-Natal e três faixas de desconto de promoção; nível do item pelos últimos 180 dias, sem os dias de promoção). Promoção em três cenários: nunca avisada, como hoje (só as 43% avisadas ao planejamento, 14 dias antes) e avisada com 1 mês para todas. Script: [src/forecast_backtest.py](../src/forecast_backtest.py); resultado em [reports/phase4/04f_forecast_summary.csv](../reports/phase4/04f_forecast_summary.csv).

**Primeira versão e correção (7/dez):** a primeira versão deste teste (30/nov) tinha informação do futuro: as classes ABC/XYZ vinham do próprio ano de teste, o nível do item foi escolhido entre seis versões no mesmo ano, e a regressão aprendia com promoções que o planejamento só soube depois. Refiz sem isso: as classes são recalculadas a cada 28 dias com os 365 dias anteriores, uma promoção só conta se o planejamento já sabia dela naquele dia, e o script não escolhe nada no ano de teste (as versões aparecem lado a lado). O erro subiu de 0 a 1 ponto; a conclusão geral não mudou. Os números abaixo são os da versão refeita.

**O que os dados mostram** (dataset 10%, 599 itens, 365 dias de teste; estimativas):

| Itens A (erro no prazo) | Como hoje | Aviso de 1 mês |
|---|---|---|
| Ingênuo | 22,7% | 22,7% |
| Média móvel 52 semanas | 18,6% | 18,6% |
| Regressão, nível de 180 dias | 17,8% (viés +0,9%) | 15,0% (viés +1,2%) |

| Grupo | Classes | Regressão (como hoje / aviso de 1 mês) | Média móvel 52 sem. |
|---|---|---|---|
| A | AX, AY | 17,8% / 15,0% | 18,6% |
| B | BY, BZ | 22,9% / 21,6% | 23,9% |
| C | CY, CZ | 32,6% / 31,8% | 33,3% |

- A regressão ganha da média móvel, mas por pouco quando as promoções são como hoje: 0,8 ponto nos itens A, 1,0 nos B e 0,7 nos C. Com aviso de 1 mês, o ganho nos A sobe para 3,6 pontos. O argumento mais forte é o aviso das promoções, não a regressão.
- Quanto menos o item vende, menos previsível ele é: o erro vai de cerca de 18% (A) a 33% (C). Para os itens C, a previsão não é a principal alavanca; eles pedem mais reserva (entrada 17).
- Croston perde em todos os grupos (A 21,4%, C 39,2%): ele não considera o dia da semana, e esse efeito pesa mais do que a irregularidade da venda.
- No grupo CZ a regressão e a média móvel empatam (37,1% contra 38,0%); pela regra "quanto mais simples, melhor", uma média móvel de 52 semanas serve (escolha do Claude).
- Escolher o nível do item é um trade-off, não uma vitória: com o nível de todo o histórico, o erro nos A é menor (16,6%), mas a previsão fica baixa (viés −2,6%, risco de falta); com 180 dias o viés é perto de zero (+0,9%). Mantive os 180 dias como decisão declarada, tomada depois de ver o teste de 30/nov.
- As classes mudam: 49 dos 599 itens terminam o ano em outro grupo (178 mudanças em 14 atualizações). Os tamanhos dos grupos no início do teste são AX 10, AY 112, BY 116, BZ 48, CY 44 e CZ 270.
- O erro de 1 dia é bem maior (30% nos A, 80% nos C): a previsão serve para o prazo, não para o dia.

**Correção da entrada 17 (estoque de segurança):** a entrada 17 foi feita com a previsão da primeira versão. Rodei de novo com a previsão sem informação do futuro (e com cada item protegido pelo grupo em que estava naquele dia). O resultado confirma a entrada, com um número que muda: o capital em estoque sobe cerca de **32%** (R$ 4,73 milhões), e não 29% (R$ 4,63 milhões). A falta com a reserva por grupo fica em cerca de 4,8% a 5,0%, dentro do ruído da simulação (cerca de 0,3 ponto com 5 repetições; com 20 repetições, 4,93% antes e 4,77% depois). A ocupação do resfriado fica em 95% (131 para 135 dias acima da capacidade) e a do seco sobe de 80,7% para 82,7%. A 99,5 nos itens A continua não compensando: R$ 245 mil a mais de capital para 0,15 a 0,2 ponto a menos de falta. Os scripts da entrada 17 foram atualizados e as notas estão em [reports/phase4/04g_estoque_seguranca_resumo.csv](../reports/phase4/04g_estoque_seguranca_resumo.csv).

**O que os dados não mostram:** se o aviso de 1 mês é possível (hoje só 43% das promoções chegam ao planejamento); se o planejamento de hoje usa alguma previsão (não encontrei na base a previsão que a empresa usou); e o efeito da previsão sobre o vencido.

**Limites:** demanda = quantidade pedida; preço do item constante para a receita da curva ABC; 16 itens saíram do catálogo antes do teste e continuam recebendo previsão (somam 0,1 a 0,5 ponto de erro); a escolha de 180 dias foi feita depois de ver o teste de 30/nov; escala 10%.

**Próximos passos (5W2H):**

| Item | Plano |
|---|---|
| O quê | Pedir ao comercial o aviso das promoções com 1 mês de antecedência |
| Por quê | Reduz o erro dos itens A em 2,8 pontos (17,8% para 15,0%) e deixa o viés perto de zero |
| Onde | Comercial e planejamento (PCP) |
| Quando | A definir (sugestão: antes da próxima campanha grande) |
| Quem | Comercial (avisa) e PCP (usa na previsão) |
| Como | Lista de promoções com item, datas e desconto, enviada ao planejamento |
| Quanto | Sem investimento; só o processo (estimativa) |

Além disso: acompanhar por grupo o erro e o viés da previsão todo mês, e rever o método se o viés ficar acima de 5% por dois meses seguidos.

---

## 20. Estoque de itens descontinuados: por que todo o vencido do seco vem deles

**Pergunta:** o que acontece com o estoque de um item quando ele sai do catálogo, quanto isso custa e como evitar? A primeira análise (achado 5 da Fase 4) dizia que 18 itens secos descontinuados somavam cerca de R$ 100 mil e 50 paletes parados, que levaram cerca de 18 meses para escoar, e propunha liquidação ativa.

**Minha primeira ideia (processos e PCP):** avisar os clientes com três meses de antecedência. A descontinuação é decidida pelo giro e pelo retorno do produto, então provavelmente pelo setor de vendas: o comercial avisa o operacional, que planeja a descontinuação, e o operacional avisa as Compras.

**Como testei:** contei o estoque de cada item só **depois** da sua data de descontinuação, as baixas depois da data e o que chegou depois dela; olhei a venda semanal em três janelas antes da data; e simulei dois grupos de cenários: (1) cancelar os pedidos em aberto e/ou continuar vendendo por N dias no ritmo dos 91 dias anteriores; (2) parar de comprar no dia do aviso (30, 60 ou 90 dias antes), com a venda real até a data. Script: [src/discontinued_stock.py](../src/discontinued_stock.py); resultados em [reports/phase4/descontinuados/](../reports/phase4/descontinuados/).

**O que os dados mostram** (dataset 10%, 24 meses; estimativas; valores a custo do produto):

- **Nada escoou por venda.** Os pedidos dos 18 itens param na véspera da data de descontinuação; depois dela não há nenhum pedido. O estoque saiu por **baixa por vencimento**: 16.436 unidades, R$ 120 mil, em 17 itens. Dois itens (SKU000136 e SKU000340) ainda tinham 1.038 unidades no fim da base.
- **Todo o vencido do seco vem daqui:** R$ 120.301 dos R$ 120.312 vencidos no seco (100%) e 21% de todo o vencido do galpão (o resto é do resfriado, entrada 18).
- **Os R$ 100 mil da primeira análise mediam outra coisa:** eram uma foto de nov/2024, quando vários desses itens ainda estavam ativos e vendendo. Contando só o que ficou depois da data, o pico parado é de R$ 105 mil e 39 paletes (jul/2025).
- **Mais da metade chegou depois da decisão:** 9.402 unidades aceitas (R$ 55 mil), em 13 itens, foram recebidas depois da data, com mediana de 5 dias. Eram pedidos feitos antes que não foram cancelados. "Não houve compra depois da descontinuação" é verdade, mas esconde isso.
- **O estoque no dia da decisão era pequeno:** cobria uma mediana de 8 dias de venda normal (ritmo dos 91 dias anteriores).
- **Os lotes chegaram bons e ficaram parados:** mediana de 87% de vida útil no recebimento; a baixa acontece em média 240 dias depois da descontinuação. Houve cerca de 8 meses para devolver, transferir ou liquidar.
- **Espaço:** os parados ocupam em média 1,5% das posições do seco. Nos 137 dias em que o seco transbordou havia em média 20 paletes parados contra 76 de transbordo; em 22 desses dias, tirá-los teria evitado o transbordo.
- **A venda não vinha caindo antes da data:** dos 7 itens com 26 semanas de histórico, 3 caíam; a mediana das últimas 4 semanas sobre o início é 1,06. Na vida real, quem é descontinuado por giro já vinha vendendo menos. Isso é um limite da simulação.

| Cenário (estimativa) | Perda que sobra | Contra hoje |
|---|---|---|
| Hoje | R$ 127 mil | 100% |
| Só cancelar os pedidos em aberto | R$ 72 mil | 57% |
| Escoar 14 dias, sem cancelar | R$ 51 mil | 40% |
| Cancelar e escoar 14 dias | R$ 24 mil | 19% |
| Cancelar e escoar 30 dias | R$ 21 mil | 16% |

O que sobra é um item só, o SKU000159, que estava sem venda havia 90 dias quando foi descontinuado: para ele a liquidação ou devolução continua necessária. O escoamento supõe que a venda continua no ritmo dos últimos 3 meses; como nos dados ela para na data, é um teto, não uma previsão. Cancelar os pedidos não depende dessa suposição, mas supõe que todos podiam ser cancelados (parte já podia estar no caminhão).

**Teste da minha ideia (aviso com três meses):**

| Parar de comprar no dia do aviso | Itens testáveis | Sobra parada | Pedido do cliente não atendido até a data |
|---|---|---|---|
| 30 dias antes | 17 | R$ 139 | 47% |
| 60 dias antes | 15 | zero | 73% |
| 90 dias antes | 13 | zero | 79% |

- O aviso resolve o estoque parado, mas, se o Compras simplesmente parar de comprar ao recebê-lo, o item acaba em poucas semanas e o cliente fica sem produto: troca perda por falta. O aviso precisa significar "comprar só o necessário para chegar zerado na data final"; com prazo de entrega de 4 a 10 dias, o Compras só para de fato nas últimas 1 a 2 semanas. Os três meses servem para o cliente se planejar.
- A cadeia comercial → operacional → Compras tem duas passagens, e cada uma é um ponto onde o aviso atrasa; foi o que aconteceu nos dados (pedidos não cancelados). Melhor um aviso único, ao mesmo tempo, para operacional, PCP e Compras.
- Avisado com antecedência, o cliente pode trocar de produto antes e comprar menos, e a sobra aumenta. Os dados simulados não mostram isso; por isso o plano de compras do período precisa ser revisto toda semana.

**O que isso significa:** o estoque parado dos descontinuados é uma falha de processo, não de compra excessiva: a decisão não chega a tempo a quem compra e ninguém é dono da sobra. É uma perda pequena perto do frio (cerca de R$ 8,4 milhões), mas é a única causa de vencido no seco e a correção é barata.

**Próximos passos (5W2H):**

| Item | Plano |
|---|---|
| O quê | Rito de descontinuação: aviso com 90 dias, plano de compras para chegar zerado, cancelamento dos pedidos que passarem do plano e destino da sobra em até 30 dias |
| Por quê | Todo o vencido do seco (R$ 120 mil em 24 meses, escala 10%) vem de descontinuados; cancelar e escoar reduz a perda em cerca de 80% (estimativa) |
| Onde | Comercial, PCP, Compras e operação do seco |
| Quando | Na próxima descontinuação |
| Quem | Comercial decide, avisa clientes, operacional, PCP e Compras ao mesmo tempo e é dono da sobra; PCP faz e revisa o plano toda semana; Compras cancela os pedidos |
| Como | Aviso único com lista de tarefas e responsável por cada uma; indicador mensal de valor parado em itens descontinuados |
| Quanto | Sem investimento; só o processo |

**O que os dados não mostram:** como a venda cai na vida real antes e depois do aviso; se os pedidos em aberto podem ser cancelados (custo e prazo com o fornecedor); quanto se recupera em liquidação ou devolução; e quem decide a descontinuação nesta empresa (a cadeia acima é a minha proposta).

---

## 21. Por que o palete frio fica parado na doca (achado 9 e tempo de doca)

**Pergunta:** por que tantos paletes resfriados e congelados passam do tempo máximo na doca, quanto isso custa e o que fazer? A primeira análise registrou duas coisas separadas: 71% dos paletes chegam entre 7h e 12h (achado 9, com a proposta de redistribuir o agendamento "sem custo") e, à parte, que 26% dos paletes resfriados e 61% dos congelados passam do limite do [POP-01](sops/POP-01_recebimento_refrigerado.md) (30 min no resfriado e 15 min no congelado, da descarga até a guarda).

**Minha primeira ideia:** dar prioridade na doca ao resfriado e ao congelado, por serem os mais sensíveis. O amontoado da manhã pode vir (possibilidade, não certeza) de um planejamento ruim da reposição. Um galpão não recebe só até as 11h: deve haver equipe à tarde, e uma terceira equipe em turnos A, B e C, das 6h até o começo da noite, poderia ser melhor que hora extra todo dia. Depois de ver a causa: o gargalo é a guarda, não a descarga; a descarga tem de andar no ritmo da guarda (se a guarda leva 5 min por palete, a descarga leva pelo menos isso; no congelado, 7 min), com prioridade ao congelado, e os caminhões espalhados ao longo do dia.

**Como testei:** separei o tempo de cada palete em espera do caminhão, descarga e guarda; ordenei os paletes de cada caminhão pela hora de descarga; liguei a perda por quebra do frio de cada lote ao tempo na doca, à temperatura do caminhão e, para tirar o efeito de "dia ruim", comparei lotes do mesmo caminhão. Por fim simulei a descarga no ritmo da guarda: cada palete espera como o primeiro da fila hoje, a perda vem da taxa de cada faixa de tempo, e a fila na porta é calculada com uma porta por zona fria, com as chegadas reais e com os caminhões espalhados de 6h a 17h. Script: [src/dock_time.py](../src/dock_time.py); resultados em [reports/phase4/doca/](../reports/phase4/doca/).

**O que os dados mostram** (dataset 10%, 24 meses; estimativas; valores a custo do produto):

- **O amontoado vem da agenda, não da reposição.** Os pedidos de compra são emitidos de forma parecida de segunda a sábado e os caminhões chegam de forma parecida ao longo da semana; o amontoado é dentro do dia e igual para quase todos os fornecedores. 78% dos horários agendados estão entre 7h e 11h59, e 71% dos paletes chegam nessa janela. A minha ideia do planejamento da reposição não se confirma.
- **Há equipe à tarde, mas pouca carga para ela:** o turno 1 (cerca de 6h a 14h) guarda 79% dos paletes, e o turno 2 (14h a 21h), 21%. São 4 operadores de guarda, que atendem as três zonas.
- **A causa do palete parado:** o caminhão é descarregado inteiro, um palete a cada 4 min, mas a guarda leva 5 min por palete no resfriado e 7 min no congelado. A fila cresce a cada palete descarregado:

| Posição do palete no caminhão | Resfriado: tempo na doca | acima de 30 min | Congelado: tempo na doca | acima de 15 min |
|---|---|---|---|---|
| 1º a 3º | 7 min | 9% | 9 min | 14% |
| 4º a 6º | 12 min | 13% | 18 min | 69% |
| 7º a 10º | 18 min | 17% | 29 min | 100% |
| 11º a 15º | 26 min | 22% | 40 min | 100% |
| 16º em diante | 36 min | 88% | 60 min | 100% |

  No congelado, do jeito que o processo funciona, o limite de 15 min só é possível para os primeiros paletes de cada carga. Os 4 operadores têm exatamente o mesmo tempo: é o método, não a pessoa.
- **A perda sobe com o tempo na doca:** de cerca de 0,2% a 0,4% até 10 min para 21% (resfriado) e 35% (congelado) acima de 60 min. Dos R$ 8,4 milhões perdidos no frio, 94% vêm de lotes acima do limite. Fora da falha de janeiro, um lote acima do limite perde 4,7% no resfriado e 11,4% no congelado, contra 0,2% e 0,4% dentro dele.
- **A temperatura do caminhão quase não importa:** congelado que chegou entre −18 e −15 °C perdeu 8,4%; abaixo de −18 °C, 8,8%. O problema está na doca, não na viagem.
- **Não é efeito de "dia ruim":** no mesmo caminhão (mesmo dia, fornecedor, temperatura e equipe), o lote que ficou 10 min a mais que a média perdeu 20,5% no congelado, contra 5,5% do que saiu 10 min antes; no resfriado, 6,6% contra 2,3%.
- **A minha ideia de prioridade só faz sentido com a equipe dividida:** como os mesmos 4 operadores guardam o seco, o resfriado e o congelado, a prioridade ao congelado tira gente das outras zonas. Não medi quanto.

**Teste da descarga no ritmo da guarda** (estimativa; a perda vem da taxa de cada faixa de tempo nos dados):

| | Resfriado hoje | Resfriado no ritmo | Congelado hoje | Congelado no ritmo |
|---|---|---|---|---|
| Lotes acima do limite | 26% | 6% | 58% | 12% |
| Perda por quebra do frio (24 meses) | R$ 3,1 milhões | R$ 1,2 milhão | R$ 5,3 milhões | R$ 1,1 milhão |
| Tempo do caminhão na porta (mediana) | 32 min | 45 min | 23 min | 42 min |
| Espera do caminhão do lado de fora, 10% piores casos | 41 min | 81 min | 3 min | 33 min |
| Mesma espera com os caminhões espalhados de 6h a 17h | | 0 min | | 0 min |

- A perda total no frio cairia de cerca de R$ 8,4 milhões para cerca de R$ 2,2 milhões (−74%). É um **teto**: vale se a relação entre tempo na doca e perda dos dados valer na operação real.
- O custo é o caminhão ficar mais tempo na porta. Como cada zona fria tem uma porta só e os caminhões chegam juntos de manhã, cadenciar sozinho piora a fila do lado de fora; espalhar os caminhões sozinho não tira o palete do chão. As duas ideias se completam. Esperar do lado de fora é menos grave do que na doca, porque o produto continua no baú refrigerado; o custo é tempo de motorista e de frota.
- Um tempo fixo por palete não funciona bem: 5 e 7 min são medianas, e a guarda demora mais quando a câmara está cheia ou o endereço é longe. A regra prática é "puxada": o conferente só tira o próximo palete do caminhão quando o operador da guarda volta à porta (como um kanban).
- A falha de janeiro (26% da perda) tem outra causa (entrada 10) e não se resolve assim.

**O que isso significa:** o tempo de doca não é falta de disciplina da equipe, é o desenho do processo: descarregar mais rápido do que se consegue guardar. O POP-01 precisa mudar no passo da descarga, e a agenda de caminhões precisa ser espalhada para que a porta aguente o tempo maior de cada caminhão.

**Próximos passos (5W2H):**

| Item | Plano |
|---|---|
| O quê | Piloto de descarga no ritmo da guarda na porta do congelado: um palete por vez, só quando a guarda estiver livre; o restante espera no baú com o frio ligado |
| Por quê | 94% da perda no frio vem de lotes acima do limite; o cenário indica até −74% (teto) |
| Onde | Porta do congelado primeiro; depois a do resfriado |
| Quando | 4 semanas, comparadas com as 4 anteriores |
| Quem | Conferente da doca fria e líder de recebimento (execução); Qualidade (mede perda); agendamento (espalha os horários com os fornecedores) |
| Como | Revisar o passo da descarga do POP-01; medir por palete o tempo na doca, a perda e a espera do caminhão do lado de fora; avaliar turnos A, B e C para a guarda |
| Quanto | Sem investimento no piloto; o custo é a espera de motorista e, se faltar gente na guarda, mão de obra (não calculado) |

**O que os dados não mostram:** se a perda foi gerada pela simulação a partir do tempo na doca (não abri o simulador); se os fornecedores aceitam horários à tarde e esperar mais na porta; o custo de uma área de espera dentro da câmara ou de mais gente na guarda; e quanto o seco perde se a guarda der prioridade ao frio.
