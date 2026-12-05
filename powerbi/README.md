# Power BI · Shortage panel: where product is missing and why (Dec 2026)

> Built by me in Power BI Desktop, with Claude guiding the steps, explaining the DAX and checking every
> number against the data. File: `powerbi/sdc_dashboard.pbix`. Theme: `powerbi/sdc_theme.json`.

**Question it answers:** the DC fills 92.6% of ordered units. Where do the missing 7.4% come from, and why?

**Answer:** 84% of the missing units come from 5 of 17 suppliers, and they fail in two separate ways.
SUP-004 and SUP-014 ship stock with short shelf life (57% and 55% of receipts rejected). SUP-007, SUP-009
and SUP-011 deliver late (2 to 6 days on average). No supplier has both problems. Without these 5, the
fill rate would be 98.3%.

### Page 1 · Where the shortage is
![Page 1](panel_page1_where_the_shortage_is.png)

### Page 2 · Why it's short
![Page 2](panel_page2_why_its_short.png)

### Model
Star schema with single-direction 1:* filters. `dim_date` is the date table and links to
`fact_order_line[order_date]`, `fact_receipt[arrival_date]` and `fact_purchase_order[arrival_date]`.
Purchase orders link by **arrival** date, because a delay only exists once the truck arrives.
Suppliers reach the facts through the item (`dim_supplier` → `dim_sku` → facts), which gives one path only.

### Main DAX
| Measure | Logic |
|---|---|
| `Fill Rate %` | units picked ÷ units ordered |
| `Short Units`, `Short %`, `% of Total Shortage` | ordered − picked; `ALL(dim_supplier)` in the denominator for the share |
| `Fill Rate excl. Top 5` | `CALCULATE` with `dim_supplier[Main cause] = "Other"` |
| `Rejection %` | rejected receipts ÷ all receipts, with `COALESCE(..., 0)` so suppliers without rejections show 0% |
| `Avg Delay (days)` | `AVERAGEX` of arrival − expected over received POs |
| `% POs Late > 2 Days` | received POs more than 2 days late ÷ received POs |
| `Lost Margin (ceiling)` | `SUMX` of missing units × (price − cost) via `RELATED` |
| `Main cause` (calculated column) | rejection > 20% → shelf life; else delay > 2 days → late delivery; else other |

**Check:** Fill Rate 92.6%, Short Units 4,075,623, Rejection 8.4%, Avg Delay 0.9 days, Lost Margin R$ 14.1 M.

### Limits (stated on the panel)
- The data is fictitious and at 10% scale.
- Lost margin is an **upper limit**: it assumes every missing unit is a lost sale.
- The cause is assigned per supplier, not per unit.
- The 20% and 2-day thresholds were chosen by Claude for this analysis (still to be analysed by me). They
  work here because the groups are far apart (0% vs over 50% rejection, 0.2 vs over 2 days of delay).
- The monthly spikes in shelf-life shortage (Mar–Apr 2025, Feb–Mar 2026) come from SUP-004. Its rejection
  rate is steady; the spikes follow months when accepted volume fell below demand. That is a reading, not
  a proven cause.

---
# Power BI · Dashboard v1 (Fase 4) e final (Fase 11)

> *EN summary: star-schema model, relationships, DAX measures (explained) and page layout for the
> v1 operations dashboard. Data comes from `python src/export_powerbi.py` → `powerbi/data/*.parquet`.*

## 1. Gerar os dados

```bash
python src/build_db.py                  # se ainda não existir data/sdc.db
python notebooks/build_notebooks.py     # gera reports/phase4/ (ABC/XYZ e ES/PP entram na dim_sku)
python src/export_powerbi.py            # -> powerbi/data/*.parquet (~18 MB, fora do Git)
```

No Power BI Desktop: **Obter Dados → Parquet**, uma tabela por arquivo (ou **Pasta** e combinar).
Conferir se as colunas de data vieram como *Data* e os IDs como *Número inteiro*.

## 2. Modelo (estrela)

```
                         dim_date (date_key)
                               │ 1
   ┌──────────┬──────────┬─────┼─────────┬────────────┬─────────────┬──────────────┐
   * order    * order_line * receipt * occupancy  * inventory   * writeoff   * shipped_daily
   (order_date)(order_date)(arrival_date)(date_key) (date_key)  (date_key)   (date_key)
                     │            │                     │            │            │
                     * ────────── * ──── dim_sku (sku_id) 1 ──────── * ────────── *
                                  │            │ *
                       dim_supplier 1          dim_zone 1 ──── * fact_occupancy_daily
   dim_customer 1 ── * fact_order / fact_order_line
```

| De (1) | Para (*) | Coluna |
|---|---|---|
| `dim_date[date_key]` | `fact_order`, `fact_order_line` | `order_date` |
| `dim_date[date_key]` | `fact_receipt` | `arrival_date` |
| `dim_date[date_key]` | `fact_purchase_order` | `order_date` |
| `dim_date[date_key]` | `fact_occupancy_daily`, `fact_inventory_daily`, `fact_writeoff`, `fact_shipped_daily` | `date_key` |
| `dim_date[date_key]` | `fact_cycle_count` | `count_date` |
| `dim_sku[sku_id]` | `fact_order_line`, `fact_receipt`, `fact_purchase_order`, `fact_inventory_daily`, `fact_writeoff`, `fact_shipped_daily` | `sku_id` |
| `dim_supplier[supplier_id]` | `fact_receipt`, `fact_purchase_order` | `supplier_id` |
| `dim_customer[customer_id]` | `fact_order`, `fact_order_line` | `customer_id` |
| `dim_zone[zone]` | `dim_sku`, `fact_occupancy_daily` | `zone` |

**Decisões do modelo (e por quê):**
- **`dim_zone`** é uma tabela calculada: `dim_zone = DISTINCT(dim_sku[zone])`. A ocupação é por
  zona (não por SKU), então precisa de uma dimensão própria para ser filtrada junto com o resto.
  Ela **não** se liga a `fact_receipt` direto (já chega via `dim_sku`): dois caminhos deixariam o
  modelo ambíguo.
- **`dim_sku` não se liga a `dim_supplier`**: o fornecedor já filtra recebimento e compras
  diretamente; um segundo caminho criaria ambiguidade.
- **`fact_order` e `fact_order_line` não se ligam entre si** (fato com fato é má prática): as duas
  são filtradas pelas mesmas dimensões. OTIF vem de `fact_order` (regra do pedido); fill rate e
  ruptura de `fact_order_line` (regra da linha/unidade).
- Todas as relações: cardinalidade 1:*, direção de filtro **única** (dimensão → fato).
- Marcar `dim_date` como **tabela de datas** (Ferramentas de tabela → Marcar como tabela de datas).

Colunas úteis para criar em `dim_date`: `Mês = FORMAT(dim_date[date_key], "mmm/yy")` com
"Classificar por coluna" = `year_month`.

## 3. Medidas DAX (tabela `_Medidas`)

Crie uma tabela vazia `_Medidas` (Inserir dados → OK) para guardar as medidas em um só lugar.

### Nível de serviço
```dax
Fill Rate % =
DIVIDE ( SUM ( fact_order_line[qty_picked_units] ), SUM ( fact_order_line[qty_ordered_units] ) )
```
Unidades separadas ÷ pedidas. `DIVIDE` evita erro de divisão por zero (retorna vazio).

```dax
Ruptura % = 1 - [Fill Rate %]

OTIF % = AVERAGE ( fact_order[otif] )
In Full % = AVERAGE ( fact_order[in_full] )
On Time % = AVERAGE ( fact_order[on_time] )
```
As flags 0/1 foram calculadas no export (pedido ≥ 98% das unidades; entregue até a data prometida).
A média de uma coluna 0/1 é a proporção de pedidos que atendem à regra.

```dax
Lead Time Pedido (dias) = AVERAGE ( fact_order[lead_time_days] )
Linhas por Dia = DIVIDE ( COUNTROWS ( fact_order_line ), DISTINCTCOUNT ( fact_order_line[order_date] ) )
```

### Recebimento e fornecedores
```dax
Dock-to-Stock Mediana (min) = MEDIAN ( fact_receipt[dock_to_stock_min] )

Recusa % =
DIVIDE (
    CALCULATE ( COUNTROWS ( fact_receipt ), fact_receipt[status] = "REJECTED" ),
    COUNTROWS ( fact_receipt )
)
```
`CALCULATE` muda o filtro só no numerador (apenas recusados); o denominador conta todos os paletes.

```dax
Aceito abaixo de 70% =
DIVIDE (
    SUM ( fact_receipt[accepted_below_70] ),
    CALCULATE ( COUNTROWS ( fact_receipt ), fact_receipt[status] = "ACCEPTED" )
)

Exposição Doca acima do Limite % =
CALCULATE (
    AVERAGE ( fact_receipt[exposure_over_limit] ),
    fact_receipt[zone] <> "dry"
)

Atraso Médio Fornecedor (dias) =
AVERAGEX (
    FILTER ( fact_purchase_order, NOT ISBLANK ( fact_purchase_order[arrival_date] ) ),
    DATEDIFF ( fact_purchase_order[expected_date], fact_purchase_order[arrival_date], DAY )
)
```
`AVERAGEX` percorre linha a linha (iterador): calcula o atraso de cada PO recebido e tira a média.
POs em aberto (sem chegada) ficam de fora pelo `FILTER`.

### Perdas e estoque
```dax
Perdas (und) = SUM ( fact_writeoff[qty_units] )
Expedido (und) = SUM ( fact_shipped_daily[qty_units] )
Perdas % do Expedido = DIVIDE ( [Perdas (und)], [Expedido (und)] )

Perdas (R$ custo) =
SUMX ( fact_writeoff, fact_writeoff[qty_units] * RELATED ( dim_sku[unit_cost] ) )
```
`RELATED` busca o custo unitário na dimensão (lado 1 da relação) para cada linha da baixa.

```dax
Estoque Último Dia (R$) =
VAR ultimo = MAX ( fact_inventory_daily[date_key] )
RETURN
    CALCULATE (
        SUMX ( fact_inventory_daily, fact_inventory_daily[qty_units] * RELATED ( dim_sku[unit_cost] ) ),
        fact_inventory_daily[date_key] = ultimo
    )
```
Estoque é **saldo** (não se soma ao longo do tempo): pegamos só o último dia do período filtrado.
A variável `ultimo` guarda essa data antes de trocar o filtro.

```dax
Ocupação % =
DIVIDE (
    SUM ( fact_occupancy_daily[rack_pallets] ) + SUM ( fact_occupancy_daily[overflow_pallets] ),
    SUM ( fact_occupancy_daily[rack_positions_total] )
)

Pico de Ocupação % = MAXX ( VALUES ( dim_date[date_key] ), [Ocupação %] )

Dias com Transbordo =
COUNTROWS ( FILTER ( VALUES ( dim_date[date_key] ),
    CALCULATE ( SUM ( fact_occupancy_daily[overflow_pallets] ) ) > 0 ) )
```
`Pico` avalia a ocupação dia a dia e pega o maior valor (acima de 100% = paletes no chão).

```dax
Acuracidade Inventário % =
DIVIDE (
    CALCULATE ( COUNTROWS ( fact_cycle_count ), fact_cycle_count[reason_code] = "OK" ),
    COUNTROWS ( fact_cycle_count )
)
```

**Conferência:** sem filtros, os cartões devem mostrar Fill Rate ≈ 92,6%, OTIF ≈ 52,2%,
Dock-to-Stock ≈ 55 min, Recusa ≈ 8,4%, Acuracidade ≈ 96,0% (mesmos valores do validador e do SQL).

## 4. Páginas (v1)

| Página | Visuais (tipo e por quê) |
|---|---|
| **1. Visão geral** | Cartões: Fill Rate, OTIF, Dock-to-Stock, Perdas %, Acuracidade, Ocupação · Linha: OTIF / In Full / On Time por mês (tendência no tempo) · Segmentações: zona, canal, mês |
| **2. Nível de serviço** | Colunas agrupadas: OTIF por canal (comparar 2 categorias) · Barras: ruptura por zona e por classe ABC (ranking) · Tabela: top 20 SKUs por unidades cortadas |
| **3. Recebimento e fornecedores** | Dispersão: atraso médio × recusa % por fornecedor (2 riscos ao mesmo tempo) · Colunas + linha: paletes e dock-to-stock por hora de chegada (volume × tempo) · Barras: exposição acima do limite por zona |
| **4. Estoque e perdas** | Linha: ocupação % por zona com linha constante de 100% · Matriz: ABC × XYZ (contagem de SKUs) · Colunas empilhadas: perdas R$ por tipo e mês · Tabela: SKUs com PP atual × proposto (`dim_sku[situacao]`) |

Formatação condicional sugerida: OTIF < 90% vermelho; Ocupação > 85% âmbar e > 100% vermelho.
Paleta fixa por zona (igual aos notebooks): seco `#C8963E`, resfriado `#3A86C8`, congelado `#6B4FA0`.

---

# Power BI · Dashboard final (v2, Fase 11)

> *EN summary: v2 adds three pages (cost baseline, savings program, cost-to-serve) fed by the Phase 10
> CSV tables. A static HTML version of the same views is in `docs/dashboard/index.html`.*

A versão sem Power BI (para quem só quer olhar) está em [`docs/dashboard/index.html`](../docs/dashboard/index.html),
gerada por `python src/build_dashboard.py`. O .pbix abaixo é para praticar modelagem e DAX.

## 5. Tabelas novas (CSV da Fase 10)

**Obter Dados → Texto/CSV**, com **Origem do arquivo = 65001 (UTF-8)** e **delimitador = ponto e vírgula**.
No Power Query, em *Alterar tipo → Usando localidade*, escolha **Português (Brasil)**: os CSVs usam vírgula
como decimal.

| Tabela no modelo | Arquivo | Grão (uma linha = ...) |
|---|---|---|
| `pc_iniciativas` | `reports/phase10/10b_matriz_prioridade.csv` | iniciativa |
| `pc_monte_carlo` | `reports/phase10/10b_monte_carlo_faixas.csv` | iniciativa × visão × medida (+ linhas TOTAL) |
| `pc_curva` | `reports/phase10/10b_curva_mensal.csv` | mês do programa |
| `pc_kpis` | `reports/phase10/10b_kpis_acompanhamento.csv` | KPI |
| `cts_cliente` | `reports/phase10/10c_rentabilidade_cliente.csv` | cliente |
| `cts_sku` | `reports/phase10/10c_rentabilidade_sku.csv` | SKU |
| `cts_faixa_ecom` | `reports/phase10/10c_ecommerce_faixa_pedido.csv` | faixa de valor do pedido |

**Relações:** `cts_sku[sku_id]` → `dim_sku[sku_id]` (1:1 na prática; marque `dim_sku` como lado 1) e
`cts_cliente[customer_id]` → `dim_customer[customer_id]`. As tabelas `pc_*` ficam **desconectadas**: já são
resultados agregados do programa, e ligá-las ao calendário real não faz sentido (o "mês" delas é o mês do
programa, não uma data).

## 6. Medidas DAX novas

```dax
Escala = 10
```
Os dados estão em 10% do volume; cada cliente e SKU representa um real, mas os **totais** precisam × 10.

```dax
Contribuição (R$ mi) = DIVIDE ( SUM ( cts_sku[contrib_mercado] ) * [Escala], 1e6 )
SKUs com Contribuição Negativa = COUNTROWS ( FILTER ( cts_sku, cts_sku[contrib_mercado] < 0 ) )
```
`FILTER` percorre a tabela e devolve só as linhas negativas; `COUNTROWS` conta essas linhas.

```dax
Custo de Servir % Receita =
DIVIDE ( SUM ( cts_cliente[custo] ), SUM ( cts_cliente[receita] ) )
```
Na visão por canal (segmentação `channel`), deve dar ~3,4% no B2B e ~17% no e-commerce.

```dax
Ganho Regime p50 (R$ mi) =
DIVIDE ( SUM ( pc_iniciativas[regime_p50_mercado] ), 1e6 )

Programa p50 (R$ mi) =
DIVIDE (
    CALCULATE ( SUM ( pc_monte_carlo[p50] ),
        pc_monte_carlo[id] = "TOTAL", pc_monte_carlo[visao] = "mercado", pc_monte_carlo[medida] = "regime" ),
    1e6 )
```
Atenção: o p50 do **total** (R$ 6,4 mi) vem da linha TOTAL do Monte Carlo, não da soma dos p50 das
iniciativas. A mediana de uma soma não é igual à soma das medianas; aqui elas ficam próximas, mas a medida
certa é a da linha TOTAL.

```dax
Payback (mês) =
MINX ( FILTER ( pc_curva, pc_curva[saldo_acumulado] > 0 ), pc_curva[mes] )
```
Primeiro mês em que o saldo acumulado (ganho − investimento) fica positivo. **Conferência:** 4.

## 7. Páginas novas

| Página | Visuais (tipo e por quê) |
|---|---|
| **5. Linha de base de custo** | Cartões: custo total nas duas visões · Barras agrupadas: custo por atividade, dados × mercado (comparar duas séries por categoria) · Tabela: custo por pedido, linha e unidade por canal |
| **6. Programa de redução** | Barras horizontais: ganho p50 por iniciativa com barras de erro p10–p90 (ranking com incerteza) · Dispersão: esforço × ganho, tamanho = CAPEX, cor = risco (matriz de priorização) · Colunas: ganho mensal; **gráfico separado** de linha para o saldo acumulado (nunca dois eixos y no mesmo visual) · Tabela: KPIs com linha de base e meta |
| **7. Custo de servir** | Colunas agrupadas: margem × custo médio por faixa de pedido do e-commerce (o ponto de equilíbrio aparece onde as barras se cruzam) · Colunas agrupadas: contribuição por zona e classe ABC · Tabela: SKUs com contribuição negativa (`cts_sku`, filtro < 0) |

**Revisão da v1:** na página 3, troque o "Colunas + linha" (dois eixos y) por dois visuais lado a lado:
paletes por hora de chegada (colunas) e dock-to-stock por hora (linha). Dois eixos com escalas diferentes
induzem leituras erradas de correlação.

**Conferência v2:** custo total R$ 96,7 mi (dados) e R$ 54,3 mi (mercado); programa p50 R$ 6,4 mi/ano;
CAPEX R$ 1,7 mi; payback no mês 5; 26 SKUs negativos.
