"""Linha de base dos indicadores do CD (só leitura de data/sdc.db).

Uso: python src/baseline_kpis.py [caminho/do/sdc.db]   (demora ~2 min)
Saídas: reports/baseline_kpis.csv e reports/baseline_causa_ruptura.csv.
Os números alimentam docs/metas_e_indicadores.md.

Anos de análise (o "ano" do projeto vai de novembro a outubro):
  - ano 1   = nov/2024 a out/2025
  - ano-base = nov/2025 a out/2026 (os últimos 12 meses)
Não abre data/ground_truth, simulator.py nem parameters.yaml.
Definições seguem sql/02_kpis.sql (OTIF = >= 98% das unidades E entregue até a data prometida).
"""
import sqlite3
import sys

import numpy as np
import pandas as pd

DB = sys.argv[1] if len(sys.argv) > 1 else "data/sdc.db"
con = sqlite3.connect(DB)


def ano(datas):
    """Classifica uma data (texto AAAA-MM-DD) no ano do projeto."""
    d = pd.to_datetime(datas)
    return np.where(d >= "2025-11-01", "ano-base", np.where(d >= "2024-11-01", "ano 1", "fora"))


res = {}  # (indicador, recorte) -> {ano: valor}


def guarda(ind, recorte, serie):
    for k, v in serie.items():
        if k != "fora":
            res.setdefault((ind, recorte), {})[k] = v


# ---------------- Linhas de pedido ----------------
ol = pd.read_sql(
    """select ol.order_id, ol.sku_id, ol.channel, ol.order_date, ol.promised_date, ol.release_date,
              ol.delivered_date, ol.qty_ordered_units q_ped, ol.qty_picked_units q_sep,
              s.zone, s.unit_price, s.supplier_id
       from fact_order_line ol join dim_sku s using(sku_id)""",
    con,
)
ol["ano"] = ano(ol.order_date)
ol["falta"] = (ol.q_ped - ol.q_sep).clip(lower=0)
print("linhas de pedido:", len(ol), "| unidades pedidas:", int(ol.q_ped.sum()))

# Classe ABC por receita pedida, calculada dentro de cada ano (cortes 80% e 95%)
abc = []
for a, g in ol[ol.ano != "fora"].groupby("ano"):
    r = (g.q_ped * g.unit_price).groupby(g.sku_id).sum().sort_values(ascending=False)
    acum = r.cumsum() / r.sum()
    cl = np.where(acum.shift(fill_value=0) < 0.80, "A", np.where(acum.shift(fill_value=0) < 0.95, "B", "C"))
    abc.append(pd.DataFrame({"sku_id": r.index, "ano": a, "classe": cl}))
abc = pd.concat(abc)
ol = ol.merge(abc, on=["sku_id", "ano"], how="left")
print("itens por classe:", abc.groupby(["ano", "classe"]).size().to_dict())

# 1. Ruptura em unidades (pedidas e não entregues)
for recorte, chave in [("geral", None), ("zona", "zone"), ("classe ABC", "classe"), ("canal", "channel")]:
    if chave is None:
        g = ol.groupby("ano")
        guarda("Ruptura (% unidades não entregues)", "geral", g.falta.sum() / g.q_ped.sum() * 100)
    else:
        for val, gg in ol.groupby(chave):
            g = gg.groupby("ano")
            guarda("Ruptura (% unidades não entregues)", f"{recorte}: {val}", g.falta.sum() / g.q_ped.sum() * 100)

# 2. Pedidos em atraso / linhas cortadas (backorders % das linhas)
g = ol.groupby("ano")
guarda("Linhas com corte (% das linhas)", "geral", g.apply(lambda x: (x.falta > 0).mean() * 100))

# 3. OTIF (pedido completo e no prazo), por pedido
ped = ol.groupby("order_id").agg(
    ano=("ano", "first"), canal=("channel", "first"), q_ped=("q_ped", "sum"), q_sep=("q_sep", "sum"),
    entregue=("delivered_date", "max"), prometido=("promised_date", "max"),
)
ped["completo"] = ped.q_sep >= 0.98 * ped.q_ped
ped["no_prazo"] = ped.entregue.notna() & (ped.entregue <= ped.prometido)
ped["otif"] = ped.completo & ped.no_prazo
guarda("OTIF (% pedidos completos e no prazo)", "geral", ped.groupby("ano").otif.mean() * 100)
for c, gg in ped.groupby("canal"):
    guarda("OTIF (% pedidos completos e no prazo)", f"canal: {c}", gg.groupby("ano").otif.mean() * 100)
guarda("Entrega no prazo (% pedidos)", "geral", ped.groupby("ano").no_prazo.mean() * 100)
guarda("Pedido completo (% pedidos)", "geral", ped.groupby("ano").completo.mean() * 100)

# 4. Tempo de ciclo do pedido (dias corridos do pedido à entrega)
ol_e = ol.dropna(subset=["delivered_date"]).copy()
ol_e["ciclo"] = (pd.to_datetime(ol_e.delivered_date) - pd.to_datetime(ol_e.order_date)).dt.days
for c, gg in ol_e.groupby("channel"):
    guarda("Ciclo do pedido (dias, média por linha)", f"canal: {c}", gg.groupby("ano").ciclo.mean())

# 5. Causa da ruptura: estoque no início do dia de liberação (foto do fim do dia anterior)
inv = pd.read_sql(
    """select i.date_key, i.sku_id, i.lot_id, i.qty_units, l.expiry_date, s.min_sale_days
       from fact_inventory_daily i join dim_lot l using(lot_id) join dim_sku s on s.sku_id = i.sku_id""",
    con,
)
recall_lots = set(pd.read_sql("select lot_id from aux_recall", con).lot_id)
inv["dia_seguinte"] = (pd.to_datetime(inv.date_key) + pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
venda_ate = pd.to_datetime(inv.expiry_date) - pd.to_timedelta(inv.min_sale_days, unit="D")
inv["vendavel"] = (venda_ate >= pd.to_datetime(inv.dia_seguinte)) & ~inv.lot_id.isin(recall_lots)
est = inv.groupby(["dia_seguinte", "sku_id"]).agg(
    total=("qty_units", "sum"), vendavel=("qty_units", lambda q: q[inv.loc[q.index, "vendavel"]].sum())
).reset_index()
cortes = ol[ol.falta > 0].copy()
cortes["dia"] = cortes.release_date.fillna(cortes.order_date)
cortes = cortes.merge(est, left_on=["dia", "sku_id"], right_on=["dia_seguinte", "sku_id"], how="left")
cortes[["total", "vendavel"]] = cortes[["total", "vendavel"]].fillna(0)
cortes["causa"] = np.select(
    [cortes.total <= 0, cortes.vendavel <= 0],
    ["sem estoque no CD", "só lote vencido, abaixo do mínimo de venda ou em recall"],
    "havia estoque vendável (separação, endereço ou estoque insuficiente)",
)
# Quanto do estoque vendável cobria a linha? (separa "tinha pouco" de "tinha bastante")
cortes.loc[(cortes.causa.str.startswith("havia")) & (cortes.vendavel < cortes.q_ped), "causa"] = \
    "havia estoque vendável, mas menos que o pedido do dia"
tab_causa = cortes.groupby(["ano", "causa"]).falta.sum().unstack(0)
tab_causa = tab_causa / tab_causa.sum() * 100
print("\nCausa da ruptura (% das unidades em falta):\n", tab_causa.round(1).to_string())

# 6. Recebimento: dock-to-stock, recusa, pontualidade do fornecedor
rc = pd.read_sql("select arrival_date, zone, status, dock_to_stock_min from fact_receipt", con)
rc["ano"] = ano(rc.arrival_date)
ac = rc[rc.status == "ACCEPTED"]
guarda("Doca até estoque (horas, mediana)", "geral", ac.groupby("ano").dock_to_stock_min.median() / 60)
for z, gg in ac.groupby("zone"):
    guarda("Doca até estoque (horas, mediana)", f"zona: {z}", gg.groupby("ano").dock_to_stock_min.median() / 60)
guarda("Paletes recusados no recebimento (%)", "geral", rc.groupby("ano").status.apply(lambda s: (s == "REJECTED").mean() * 100))
po = pd.read_sql("select order_date, expected_date, arrival_date, status from fact_purchase_order where status='RECEIVED'", con)
po["ano"] = ano(po.order_date)
guarda("Recebimento no prazo (% pedidos de compra)", "geral", po.groupby("ano").apply(lambda x: (x.arrival_date <= x.expected_date).mean() * 100))

# 7. Acuracidade de inventário (contagens sem divergência)
cc = pd.read_sql("select count_date, reason_code from fact_cycle_count", con)
cc["ano"] = ano(cc.count_date)
guarda("Acuracidade de inventário (% endereços OK)", "geral", cc.groupby("ano").reason_code.apply(lambda s: (s == "OK").mean() * 100))
guarda("Endereços contados (quantidade)", "geral", cc.groupby("ano").size())

# 8. Perdas em % das unidades expedidas
mv = pd.read_sql(
    """select m.date_key, m.movement_type, m.qty_units, s.zone, s.unit_cost from fact_movement m join dim_sku s using(sku_id)
       where movement_type in ('PICK','WRITE_OFF_COLD_CHAIN','WRITE_OFF_DAMAGE','WRITE_OFF_EXPIRY','WRITE_OFF_RECALL')""",
    con,
)
mv["ano"] = ano(mv.date_key)
exp_ = mv[mv.movement_type == "PICK"].groupby("ano").qty_units.sum()
for t, nome in [("WRITE_OFF_EXPIRY", "vencido"), ("WRITE_OFF_COLD_CHAIN", "falha de frio"),
                ("WRITE_OFF_DAMAGE", "avaria"), ("WRITE_OFF_RECALL", "recall")]:
    guarda("Perda (% das unidades expedidas)", nome, mv[mv.movement_type == t].groupby("ano").qty_units.sum() / exp_ * 100)
perda = mv[mv.movement_type != "PICK"]
guarda("Perda (% das unidades expedidas)", "total", perda.groupby("ano").qty_units.sum() / exp_ * 100)
for z, gg in mv.groupby("zone"):
    e = gg[gg.movement_type == "PICK"].groupby("ano").qty_units.sum()
    p = gg[gg.movement_type != "PICK"].groupby("ano").qty_units.sum()
    guarda("Perda (% das unidades expedidas)", f"zona: {z}", (p / e * 100).fillna(0))

# 9. Giro e cobertura a custo (expedido a custo / estoque médio a custo)
inv_c = pd.read_sql(
    "select i.date_key, sum(i.qty_units*s.unit_cost) v from fact_inventory_daily i join dim_sku s using(sku_id) group by 1", con
)
inv_c["ano"] = ano(inv_c.date_key)
cmv = (mv[mv.movement_type == "PICK"].qty_units * mv[mv.movement_type == "PICK"].unit_cost).groupby(mv.ano).sum()
est_med = inv_c.groupby("ano").v.mean()
guarda("Giro de estoque (vezes por ano, a custo)", "geral", cmv / est_med)
guarda("Cobertura de estoque (dias)", "geral", 365 / (cmv / est_med))

# 10. Ocupação dos porta-paletes
oc = pd.read_sql("select * from fact_occupancy_daily", con)
oc["ano"] = ano(oc.date_key)
oc["ocup"] = (oc.rack_pallets + oc.overflow_pallets) / oc.rack_positions_total * 100
guarda("Ocupação média (% das posições, com transbordo)", "geral", oc.groupby("ano").ocup.mean())
for z, gg in oc.groupby("zone"):
    guarda("Ocupação média (% das posições, com transbordo)", f"zona: {z}", gg.groupby("ano").ocup.mean())
    guarda("Dias com transbordo", f"zona: {z}", gg.groupby("ano").apply(lambda x: (x.overflow_pallets > 0).sum()))

# ---------------- Saída ----------------
out = pd.DataFrame(res).T
out.index.names = ["indicador", "recorte"]
out = out[["ano 1", "ano-base"]]
pd.set_option("display.width", 200)
print("\n", out.round(2).to_string())
out.round(3).to_csv("reports/baseline_kpis.csv")
tab_causa.round(2).to_csv("reports/baseline_causa_ruptura.csv")

# Conferência contra a base: soma das faltas por classe = falta total
for a in ["ano 1", "ano-base"]:
    g = ol[ol.ano == a]
    print(a, "| falta total:", int(g.falta.sum()), "| soma por classe:", int(g.groupby("classe").falta.sum().sum()),
          "| soma por causa:", int(cortes[cortes.ano == a].falta.sum()))
