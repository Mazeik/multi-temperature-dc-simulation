"""Perfil dos lotes vencidos e teto da contagem direta (lote mais novo separado enquanto o velho estava vendável).

Uso (da raiz do projeto, com data/sdc.db gerado): python -I -W ignore src/fefo_expiry/01_perfil_e_teto.py data/sdc.db
Saídas em reports/phase4/fefo/. Só lê o banco; não abre gabarito, simulator nem parameters. Entrada 18 do diário.
"""
import os, sys
sys.argv[1] = os.path.abspath(sys.argv[1])
os.makedirs("reports/phase4/fefo", exist_ok=True)
os.chdir("reports/phase4/fefo")
# Fase 4, problema 3 - passo 1: perfil dos lotes vencidos e teto da contagem direta.
# Só leitura do banco (copia para DataFrames). Não abre gabarito, simulator nem parameters.
import sqlite3, sys, pandas as pd, numpy as np
c = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
sku  = pd.read_sql("select sku_id, zone, supplier_id, unit_cost, shelf_life_days, min_sale_days from dim_sku", c)
lots = pd.read_sql("select lot_id, sku_id, supplier_id, mfg_date, expiry_date from dim_lot", c)
for k in ['mfg_date','expiry_date']: lots[k] = pd.to_datetime(lots[k])
inv  = pd.read_sql("select date_key, sku_id, lot_id, qty_units q from fact_inventory_daily where qty_units>0", c)
inv['d'] = pd.to_datetime(inv.date_key) + pd.Timedelta(days=1)          # estoque do início do dia seguinte
pk   = pd.read_sql("select date_key, sku_id, lot_id, sum(qty_units) q from fact_movement where movement_type='PICK' group by 1,2,3", c)
pk['d'] = pd.to_datetime(pk.date_key)
wo   = pd.read_sql("select date_key, sku_id, lot_id, qty_units q from fact_movement where movement_type='WRITE_OFF_EXPIRY'", c)
wo['d'] = pd.to_datetime(wo.date_key)
rc   = pd.read_sql("select distinct lot_id from aux_recall", c)
rec  = pd.read_sql("select lot_id, min(substr(stored_ts,1,10)) first_in, sum(qty_units) recebido from fact_receipt group by 1", c)

print("vencido:", wo.q.sum(), "un em", wo.lot_id.nunique(), "lotes;", len(wo), "baixas")
w = wo.groupby('lot_id').agg(q=('q','sum'), d=('d','min'), n=('d','size')).join(lots.set_index('lot_id')).join(sku.set_index('sku_id'), on='sku_id', rsuffix='_s')
w = w.join(rec.set_index('lot_id'))
w['custo'] = w.q * w.unit_cost
w['vida_total'] = (w.expiry_date - w.mfg_date).dt.days
w['pct_vida_na_chegada'] = (w.expiry_date - pd.to_datetime(w.first_in)).dt.days / w.shelf_life_days
w['dias_apos_validade'] = (w.d - w.expiry_date).dt.days
print("\nBaixa em relação à validade (dias após a data de validade):\n", w.dias_apos_validade.describe().round(1).to_string())
print("\nPor zona:\n", w.groupby('zone').agg(lotes=('q','size'), un=('q','sum'), custo=('custo','sum')).round(0).to_string())
w['grupo'] = np.where(w.supplier_id.isin([3,13]), 'F004/F014', 'demais')   # 004 = supplier_id 3, 014 = 13
print("\nPor grupo:\n", w.groupby('grupo').agg(lotes=('q','size'), un=('q','sum'), custo=('custo','sum')).round(0).to_string())
print("\nTotal custo do vencido: R$ %.0f" % w.custo.sum())
print("\n%% da vida útil restante na chegada (mediana): F004/F014 %.2f | demais %.2f" % tuple(w.groupby('grupo').pct_vida_na_chegada.median().reindex(['F004/F014','demais'])))

# O que aconteceu com cada lote vencido: foi separado em algum momento? Quando ficou sem condição de venda?
pl = pk.groupby('lot_id').q.sum().rename('picked')
w = w.join(pl).fillna({'picked':0})
w['unsell_date'] = w.expiry_date - pd.to_timedelta(w.min_sale_days, unit='D')
print("\nLotes vencidos que nunca tiveram uma unidade separada: %d de %d (%.0f%% das un vencidas)" % ((w.picked==0).sum(), len(w), w.loc[w.picked==0,'q'].sum()/w.q.sum()*100))
w.reset_index().to_csv('fefo_lotes_vencidos.csv', index=False)

# Teto da contagem direta: para cada lote vencido L, soma das unidades de lotes MAIS NOVOS do mesmo SKU separadas em dias em que
# L estava em estoque (início do dia), vendável (resta >= mínimo de venda) e sem recall. Limitado ao vencido de L.
inv = inv.merge(lots[['lot_id','expiry_date']], on='lot_id').merge(sku[['sku_id','min_sale_days']], on='sku_id')
inv = inv[~inv.lot_id.isin(rc.lot_id)]
inv['rest'] = (inv.expiry_date - inv.d).dt.days
sell = inv[inv.rest >= inv.min_sale_days][['d','sku_id','lot_id','expiry_date']]
sell_exp = sell[sell.lot_id.isin(w.index)]                       # dias vendáveis dos lotes que viriam a vencer
pk2 = pk.merge(lots[['lot_id','expiry_date']].rename(columns={'expiry_date':'exp_pk'}), on='lot_id')
m = sell_exp.rename(columns={'lot_id':'lote_v','expiry_date':'exp_v'}).merge(pk2[['d','sku_id','lot_id','q','exp_pk']], on=['d','sku_id'])
m = m[m.exp_pk > m.exp_v]                                        # separou um lote mais novo que o vencido
sk = m.groupby('lote_v').q.sum().rename('pulado')
w = w.join(sk).fillna({'pulado':0})
w['teto_un'] = np.minimum(w.q, w.pulado)
w['teto_custo'] = w.teto_un * w.unit_cost
print("\nTETO da contagem direta (unidades do vencido que poderiam ter saído se o lote velho fosse pego antes):")
print(w.groupby('grupo').agg(vencido_un=('q','sum'), teto_un=('teto_un','sum'), teto_custo=('teto_custo','sum'), vencido_custo=('custo','sum')).round(0).to_string())
print("Total: %d un de %d (%.1f%%); R$ %.0f de R$ %.0f" % (w.teto_un.sum(), w.q.sum(), w.teto_un.sum()/w.q.sum()*100, w.teto_custo.sum(), w.custo.sum()))
print("Lotes vencidos com algum lote mais novo separado enquanto vendável: %d de %d" % ((w.pulado>0).sum(), len(w)))
w.reset_index().to_csv('fefo_lotes_vencidos.csv', index=False)
