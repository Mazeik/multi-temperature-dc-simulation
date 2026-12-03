"""Demanda cortada enquanto um lote que depois venceu estava vendável em estoque (segue o script 01).

Uso (da raiz do projeto, com data/sdc.db gerado): python -I -W ignore src/fefo_expiry/04_demanda_cortada.py data/sdc.db
Saídas em reports/phase4/fefo/. Só lê o banco; não abre gabarito, simulator nem parameters. Entrada 18 do diário.
"""
import os, sys
sys.argv[1] = os.path.abspath(sys.argv[1])
os.makedirs("reports/phase4/fefo", exist_ok=True)
os.chdir("reports/phase4/fefo")
# Passo 2b: demanda cortada com lote vendável (que depois venceu) em estoque. Só leitura.
import sqlite3, sys, pandas as pd, numpy as np
c = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
ol = pd.read_sql("select order_line_id, sku_id, release_date, qty_ordered_units q, qty_picked_units p from fact_order_line", c)
pd_ = pd.read_sql("select ref_id order_line_id, min(date_key) pk from fact_movement where movement_type='PICK' group by 1", c)
x = ol.merge(pd_, on='order_line_id', how='left')
print("linhas com separação: %d de %d | data da separação = release_date: %.1f%%" % (x.pk.notna().sum(), len(x), (x.pk==x.release_date).sum()/x.pk.notna().sum()*100))
print("linhas cortadas: %d (%.1f%%); cortadas por inteiro (nada separado): %d" % (((x.q-x.p)>0).sum(), ((x.q-x.p)>0).mean()*100, (x.p==0).sum()))
x['corte'] = x.q - x.p
cut = x[x.corte>0].groupby(['sku_id','release_date']).corte.sum().reset_index()
cut['d'] = pd.to_datetime(cut.release_date)
sku = pd.read_sql("select sku_id, zone, supplier_id, unit_cost, unit_price, min_sale_days from dim_sku", c).set_index('sku_id')
lots = pd.read_sql("select lot_id, sku_id, expiry_date from dim_lot", c); lots['exp'] = pd.to_datetime(lots.expiry_date)
rc = pd.read_sql("select distinct lot_id from aux_recall", c)
inv = pd.read_sql("select date_key, sku_id, lot_id, qty_units q from fact_inventory_daily where qty_units>0", c)
inv['d'] = pd.to_datetime(inv.date_key) + pd.Timedelta(days=1)
inv = inv.merge(lots[['lot_id','exp']], on='lot_id').merge(sku[['min_sale_days']], left_on='sku_id', right_index=True)
inv = inv[~inv.lot_id.isin(rc.lot_id)]
inv['sell'] = (inv.exp - inv.d).dt.days >= inv.min_sale_days
w = pd.read_csv('fefo_lotes_vencidos.csv'); expl = set(w.lot_id)
# por SKU-dia: estoque vendável total e estoque vendável em lote que viria a vencer
a = inv[inv.sell].groupby(['d','sku_id']).q.sum().rename('sellable')
b = inv[inv.sell & inv.lot_id.isin(expl)].groupby(['d','sku_id']).q.sum().rename('em_lote_que_vence')
cut = cut.join(a, on=['d','sku_id']).join(b, on=['d','sku_id']).fillna({'sellable':0,'em_lote_que_vence':0})
print("\nUnidades cortadas: %d" % cut.corte.sum())
print("  em SKU-dias SEM nenhum estoque vendável: %d (%.0f%%)" % (cut.loc[cut.sellable==0,'corte'].sum(), cut.loc[cut.sellable==0,'corte'].sum()/cut.corte.sum()*100))
print("  em SKU-dias COM estoque vendável: %d (%.0f%%)" % (cut.loc[cut.sellable>0,'corte'].sum(), cut.loc[cut.sellable>0,'corte'].sum()/cut.corte.sum()*100))
print("  em SKU-dias com estoque vendável em lote que depois venceu: %d" % cut.loc[cut.em_lote_que_vence>0,'corte'].sum())
cut['salvavel'] = np.minimum(cut.corte, cut.em_lote_que_vence)
# por SKU: limitado ao vencido do SKU
ws = w.groupby('sku_id').agg(vencido=('q','sum'))
sv = cut.groupby('sku_id').salvavel.sum().rename('corte_com_lote_na_mao')
r = ws.join(sv).fillna(0)
r['teto_un'] = np.minimum(r.vencido, r.corte_com_lote_na_mao)
r = r.join(sku[['zone','supplier_id','unit_cost','unit_price']])
r['teto_custo'] = r.teto_un*r.unit_cost; r['venc_custo'] = r.vencido*r.unit_cost; r['margem_perdida'] = r.teto_un*(r.unit_price-r.unit_cost)
r['grupo'] = np.where(r.supplier_id.isin([3,13]), 'F004/F014', 'demais')
print("\nTeto de unidades vencidas que poderiam ter atendido demanda cortada (mesmo SKU, lote vendável em estoque):")
print(r.groupby('grupo')[['vencido','teto_un','venc_custo','teto_custo','margem_perdida']].sum().round(0).to_string())
print("Total: %d de %d un (%.1f%%)" % (r.teto_un.sum(), r.vencido.sum(), r.teto_un.sum()/r.vencido.sum()*100))
r.to_csv('fefo_teto_corte.csv')
