"""Conferência: o estoque por lote fecha com os movimentos? Separação de lote abaixo do mínimo de venda? Defasagem da baixa por validade.

Uso (da raiz do projeto, com data/sdc.db gerado): python -I -W ignore src/fefo_expiry/00_conferencia_movimentos.py data/sdc.db
Saídas em reports/phase4/fefo/. Só lê o banco; não abre gabarito, simulator nem parameters. Entrada 18 do diário.
"""
import os, sys
sys.argv[1] = os.path.abspath(sys.argv[1])
os.makedirs("reports/phase4/fefo", exist_ok=True)
os.chdir("reports/phase4/fefo")
# Conferência: o estoque por lote da base fecha com os movimentos? (só leitura)
import sqlite3, sys, pandas as pd, numpy as np
c = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
mv = pd.read_sql("select date_key, movement_type t, sku_id, lot_id, qty_units q from fact_movement", c)
inv = pd.read_sql("select date_key, lot_id, sum(qty_units) q from fact_inventory_daily group by 1,2", c)
first, last = inv.date_key.min(), inv.date_key.max()
i0 = inv[inv.date_key==first].set_index('lot_id').q; i1 = inv[inv.date_key==last].set_index('lot_id').q
f = mv.pivot_table(index='lot_id', columns='t', values='q', aggfunc='sum', fill_value=0)
f = f.join(i0.rename('i0')).join(i1.rename('i1')).fillna(0)
f['calc'] = f.i0 + f.PUTAWAY - f.PICK - f.WRITE_OFF_EXPIRY - f.WRITE_OFF_COLD_CHAIN - f.WRITE_OFF_DAMAGE - f.WRITE_OFF_RECALL
f['dif'] = f.i1 - f.calc
print("lotes:", len(f), "| lotes com diferença:", (f.dif.abs()>0).sum(), "| soma dif:", f.dif.sum(), "| soma |dif|:", f.dif.abs().sum())
print("fluxos totais:", f[['i0','PUTAWAY','PICK','WRITE_OFF_EXPIRY','WRITE_OFF_COLD_CHAIN','WRITE_OFF_DAMAGE','WRITE_OFF_RECALL','i1']].sum().astype(int).to_dict())
print(f[f.dif.abs()>0].sort_values('dif').head(5)[['i0','PUTAWAY','PICK','dif']])
# picks de lotes abaixo do mínimo de venda?
sku = pd.read_sql("select sku_id, min_sale_days, unit_cost, zone from dim_sku", c)
lots = pd.read_sql("select lot_id, expiry_date from dim_lot", c)
pk = mv[mv.t=='PICK'].merge(lots,on='lot_id').merge(sku,on='sku_id')
pk['rest'] = (pd.to_datetime(pk.expiry_date)-pd.to_datetime(pk.date_key)).dt.days
print("picks com rest < min_sale (un, %):", pk.loc[pk.rest<pk.min_sale_days,'q'].sum(), round(pk.loc[pk.rest<pk.min_sale_days,'q'].sum()/pk.q.sum()*100,2))
# defasagem entre perder a condição de venda e a baixa por validade
we = mv[mv.t=='WRITE_OFF_EXPIRY'].merge(lots,on='lot_id').merge(sku,on='sku_id')
we['rest'] = (pd.to_datetime(we.expiry_date)-pd.to_datetime(we.date_key)).dt.days
we['lag'] = we.min_sale_days - we.rest
print("dias entre perder o mínimo de venda e a baixa (por zona):\n", we.groupby('zone').lag.describe().round(1).to_string())
print("baixa feita no mesmo dia, em varias baixas? baixas por lote:", we.groupby('lot_id').size().value_counts().to_dict())
