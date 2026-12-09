"""Fase 4, achado 5: estoque de itens descontinuados (entrada 20 do diário).

Uso (da raiz do projeto, com data/sdc.db gerado):  python src/discontinued_stock.py
Só lê o banco (modo somente leitura); não abre gabarito, simulator nem parameters.
Saídas em reports/phase4/descontinuados/ e uma linha no log reports/phase4/transform_log.md.

O QUE O SCRIPT RESPONDE
1. Quanto ficou parado: estoque dos descontinuados contado só DEPOIS da data de descontinuação de cada
   item (a primeira análise somava também o estoque de quando o item ainda vendia).
2. A venda já vinha caindo antes da descontinuação? (média semanal em três janelas antes da data)
3. Por que itens de validade longa venceram: vida útil na chegada e dias entre a descontinuação e a baixa.
4. Tamanho: parte do vencido do seco e do galpão; paletes parados nos dias de transbordo do seco.
5. Cenários (estimativas): cancelar os pedidos em aberto e/ou escoar N dias na venda dos últimos 91 dias;
   parar de comprar no dia do aviso (30, 60 ou 90 dias antes) com a venda real até a data.
Valores a custo do produto, escala 10%.
"""
import os
import sqlite3
from datetime import datetime

import numpy as np
import pandas as pd

DB = "data/sdc.db"
OUT = "reports/phase4/descontinuados"
os.makedirs(OUT, exist_ok=True)
c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def salvar(df, nome):
    """CSV no padrão do projeto (ponto e vírgula, vírgula decimal)."""
    df.to_csv(f"{OUT}/{nome}.csv", sep=";", decimal=",", index=False, encoding="utf-8-sig")


# --- Itens descontinuados e suas tabelas ---------------------------------------------------
d = pd.read_sql("""SELECT sku_id, sku_code, supplier_id, discontinued_date AS dd, unit_cost,
                          shelf_life_days, min_sale_days
                   FROM dim_sku WHERE status = 'DISCONTINUED'""", c)
ids = ",".join(map(str, d.sku_id))
inv = pd.read_sql(f"""SELECT date_key, sku_id, SUM(qty_units) AS q, SUM(n_pallets) AS p
                      FROM fact_inventory_daily WHERE sku_id IN ({ids}) GROUP BY 1, 2""", c).merge(d)
venda = pd.read_sql(f"""SELECT sku_id, order_date, SUM(qty_ordered_units) AS o
                        FROM fact_order_line WHERE sku_id IN ({ids}) GROUP BY 1, 2""", c).merge(d)
receb = pd.read_sql(f"""SELECT sku_id, lot_id, arrival_date, qty_units AS q, remaining_life_pct, status
                        FROM fact_receipt WHERE sku_id IN ({ids})""", c).merge(d)
po = pd.read_sql(f"""SELECT sku_id, order_date, arrival_date FROM fact_purchase_order
                     WHERE sku_id IN ({ids})""", c)
fim_base = pd.read_sql("SELECT MAX(date_key) AS m FROM fact_inventory_daily", c).m[0]

# --- 1. Estoque parado (só depois da data de descontinuação) --------------------------------
inv["v"] = inv.q * inv.unit_cost
depois = inv[inv.date_key >= inv.dd]
dia = depois.groupby("date_key").agg(valor=("v", "sum"), paletes=("p", "sum"))
foto_antiga = inv[inv.date_key == "2024-11-28"].v.sum()  # método da 1ª análise (dia 28, todos)
pos_venda = venda[venda.order_date >= venda.dd].o.sum()   # pedidos depois da data
print(f"1. Pedidos depois da descontinuação: {pos_venda} un")
print(f"   Foto de 28/nov/2024 (método antigo, inclui itens ainda ativos): R$ {foto_antiga:,.0f}")
print(f"   Parado depois da data: pico R$ {dia.valor.max():,.0f} em {dia.valor.idxmax()}, "
      f"pico de {dia.paletes.max():.0f} paletes")

# Baixas depois da data (vencimento e avaria) e o que sobrou no fim da base
mv = pd.read_sql(f"""SELECT date_key, movement_type AS t, sku_id, lot_id, qty_units AS q
                     FROM fact_movement WHERE sku_id IN ({ids}) AND movement_type LIKE 'WRITE_OFF%'""",
                 c).merge(d)
mv = mv[mv.date_key >= mv.dd]
mv["v"] = mv.q * mv.unit_cost
sobra_fim = inv[inv.date_key == fim_base]
print(f"   Baixado depois da data: {mv.q.sum():,} un, R$ {mv.v.sum():,.0f} "
      f"(vencimento R$ {mv[mv.t == 'WRITE_OFF_EXPIRY'].v.sum():,.0f}); "
      f"no fim da base ainda há {sobra_fim.sku_id.nunique()} itens, {sobra_fim.q.sum():,} un")

# --- 2. A venda já caía antes da data? ------------------------------------------------------
venda["sem"] = (pd.to_datetime(venda.order_date) - pd.to_datetime(venda.dd)).dt.days // 7
inicio_base = pd.Timestamp("2024-11-01")
tend = []
for _, r in d.iterrows():
    v = venda[venda.sku_id == r.sku_id].groupby("sem").o.sum()
    completo = pd.Timestamp(r.dd) - pd.Timedelta(weeks=26) >= inicio_base  # 26 semanas dentro da base
    janelas = {j: v.reindex(range(a, b + 1), fill_value=0).mean()
               for j, (a, b) in {"sem_26_14": (-26, -14), "sem_13_5": (-13, -5), "sem_4_1": (-4, -1)}.items()}
    tend.append({"sku_code": r.sku_code, "historico_completo": completo, **janelas})
tend = pd.DataFrame(tend)
tend["razao_ultimas4_inicio"] = np.where(tend.sem_26_14 > 0, tend.sem_4_1 / tend.sem_26_14.replace(0, np.nan), np.nan)
comp = tend[tend.historico_completo]
print(f"2. Itens com 26 semanas de histórico: {len(comp)}; caindo (razão < 1): "
      f"{(comp.razao_ultimas4_inicio < 1).sum()}; mediana da razão {comp.razao_ultimas4_inicio.median():.2f}")
salvar(tend.round(2), "tendencia_venda_antes")

# --- 3. Por que venceu ----------------------------------------------------------------------
lotes = receb[receb.status == "ACCEPTED"].drop_duplicates("lot_id")[["lot_id", "arrival_date", "remaining_life_pct"]]
vc = mv[mv.t == "WRITE_OFF_EXPIRY"].merge(lotes, on="lot_id", how="left")
vc["dias_desc_ate_baixa"] = (pd.to_datetime(vc.date_key) - pd.to_datetime(vc.dd)).dt.days
print(f"3. Vida útil na chegada dos lotes vencidos: mediana {vc.remaining_life_pct.median():.0f}%; "
      f"baixa {vc.dias_desc_ate_baixa.median():.0f} dias (mediana) depois da descontinuação")
aceito_depois = receb[(receb.status == "ACCEPTED") & (receb.arrival_date > receb.dd)]
dias_apos = (pd.to_datetime(aceito_depois.arrival_date) - pd.to_datetime(aceito_depois.dd)).dt.days
print(f"   Recebido depois da data: {aceito_depois.q.sum():,} un, R$ {(aceito_depois.q * aceito_depois.unit_cost).sum():,.0f}, "
      f"{aceito_depois.sku_id.nunique()} itens, mediana {dias_apos.median():.0f} dias depois")

# --- 4. Tamanho -----------------------------------------------------------------------------
wo = pd.read_sql("""SELECT s.zone, s.status, m.qty_units * s.unit_cost AS v
                    FROM fact_movement m JOIN dim_sku s USING (sku_id)
                    WHERE m.movement_type = 'WRITE_OFF_EXPIRY'""", c)
seco = wo[wo.zone == "dry"].v.sum()
desc_v = wo[wo.status == "DISCONTINUED"].v.sum()
print(f"4. Vencido: galpão R$ {wo.v.sum():,.0f}; seco R$ {seco:,.0f}; descontinuados R$ {desc_v:,.0f} "
      f"({desc_v / seco:.0%} do seco, {desc_v / wo.v.sum():.0%} do galpão)")
oc = pd.read_sql("SELECT * FROM fact_occupancy_daily WHERE zone = 'dry'", c).set_index("date_key")
oc["parados"] = dia.paletes.reindex(oc.index).fillna(0)
transb = oc[oc.overflow_pallets > 0]
print(f"   Seco: {oc.rack_positions_total.iloc[0]} posições; parados ocupam em média "
      f"{(oc.parados / oc.rack_positions_total)[oc.parados > 0].mean():.1%} quando existem; "
      f"{len(transb)} dias de transbordo, com média de {transb.parados.mean():.0f} paletes parados contra "
      f"{transb.overflow_pallets.mean():.0f} de transbordo; em {(transb.parados >= transb.overflow_pallets).sum()} "
      f"dias tirar os parados evitaria o transbordo")

# --- 5a. Cenários: cancelar pedidos em aberto e/ou escoar N dias ----------------------------
# Ritmo de venda = média diária dos 91 dias antes da data (premissa otimista: nos dados a venda para na data).
ritmo = venda[(venda["sem"] < 0) & (pd.to_datetime(venda.dd) - pd.to_datetime(venda.order_date)).dt.days.between(1, 91)] \
    .groupby("sku_id").o.sum() / 91
est_data = depois.sort_values("date_key").groupby("sku_id").q.first()   # estoque no dia da descontinuação
chegou_depois = aceito_depois.groupby("sku_id").q.sum()
x = d.set_index("sku_id").assign(ritmo=ritmo, est_data=est_data, chegou_depois=chegou_depois).fillna(0)
x["parado"] = x.est_data + x.chegou_depois
cob = (x.est_data / x.ritmo.replace(0, np.nan)).median()
print(f"   Estoque no dia da decisão cobre {cob:.0f} dias de venda (mediana)")
base = (x.parado * x.unit_cost).sum()
cen = []
for n in [0, 14, 30, 60]:
    for cancela in [False, True]:
        total = x.est_data if cancela else x.parado
        perde = total - np.minimum(total, x.ritmo * n)
        cen.append({"escoamento_dias": n, "cancela_pedidos": cancela, "un_perdidas": perde.sum(),
                    "valor_perdido": (perde * x.unit_cost).sum(),
                    "pct_de_hoje": 100 * (perde * x.unit_cost).sum() / base})
cen = pd.DataFrame(cen).round(1)
print("5a. Cenários (R$ a custo, estimativa):"); print(cen.to_string(index=False))
salvar(cen, "cenarios_cancelar_escoar")

# --- 5b. Parar de comprar no dia do aviso ---------------------------------------------------
# Estoque no dia do aviso + compras já a caminho; venda real entre o aviso e a data.
av = []
for n in [30, 60, 90]:
    sobra = corte = dem = 0
    itens = 0
    for _, r in d.iterrows():
        t = str((pd.Timestamp(r.dd) - pd.Timedelta(days=n)).date())
        if t < "2024-11-01":
            continue  # aviso cairia antes do início da base
        itens += 1
        i = inv[(inv.sku_id == r.sku_id) & (inv.date_key <= t)]
        est = i.sort_values("date_key").q.iloc[-1] if len(i) else 0
        p = po[(po.sku_id == r.sku_id) & (po.order_date < t) & (po.arrival_date > t)]
        a_caminho = receb[(receb.sku_id == r.sku_id) & (receb.status == "ACCEPTED") & (receb.arrival_date > t)
                          & receb.arrival_date.isin(p.arrival_date)].q.sum()
        dm = venda[(venda.sku_id == r.sku_id) & (venda.order_date > t) & (venda.order_date < r.dd)].o.sum()
        sobra += max(0, est + a_caminho - dm) * r.unit_cost
        corte += max(0, dm - est - a_caminho)
        dem += dm
    av.append({"aviso_dias": n, "itens": itens, "sobra_valor": sobra, "un_nao_atendidas": corte,
               "demanda_un": dem, "pct_nao_atendido": 100 * corte / dem})
av = pd.DataFrame(av).round(1)
print("5b. Parar de comprar no aviso:"); print(av.to_string(index=False))
salvar(av, "cenario_parar_no_aviso")

# --- Log de transformações ------------------------------------------------------------------
with open("reports/phase4/transform_log.md", "a", encoding="utf-8") as f:
    f.write(f"- {datetime.now():%Y-%m-%d %H:%M} | 04i | descontinuados: estoque parado contado só depois da data de "
            "descontinuação de cada item; baixas depois da data; venda antes da data em 3 janelas semanais; "
            "cenários de cancelar pedidos em aberto e escoar N dias no ritmo dos 91 dias anteriores (premissa "
            "otimista) e de parar de comprar 30/60/90 dias antes com a venda real; valores a custo\n")
