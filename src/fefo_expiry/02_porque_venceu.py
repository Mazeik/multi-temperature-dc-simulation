"""Estoque do lote no último dia vendável e cobertura pela demanda do SKU (segue o script 01).

Uso (da raiz do projeto, com data/sdc.db gerado): python -I -W ignore src/fefo_expiry/02_porque_venceu.py data/sdc.db
Saídas em reports/phase4/fefo/. Só lê o banco; não abre gabarito, simulator nem parameters. Entrada 18 do diário.
"""
import os, sys
sys.argv[1] = os.path.abspath(sys.argv[1])
os.makedirs("reports/phase4/fefo", exist_ok=True)
os.chdir("reports/phase4/fefo")
# Passo 1b: por que os lotes vencidos venceram? Estoque no lote ao perder a condição de venda e demanda do SKU.
import sqlite3, sys, pandas as pd, numpy as np
c = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
w = pd.read_csv('fefo_lotes_vencidos.csv', parse_dates=['d','expiry_date','mfg_date'])
inv = pd.read_sql("select date_key, sku_id, lot_id, qty_units q from fact_inventory_daily where qty_units>0 and lot_id in (%s)" % ",".join(map(str, w.lot_id)), c)
inv['date_key'] = pd.to_datetime(inv.date_key)
pk = pd.read_sql("select date_key, sku_id, sum(qty_units) q from fact_movement where movement_type='PICK' group by 1,2", c)
pk['date_key'] = pd.to_datetime(pk.date_key)
# 1) quando a baixa ocorre em relação ao mínimo de venda
w['rest_na_baixa'] = (w.expiry_date - w.d).dt.days
print("Dias restantes de validade na baixa: por zona (mediana, min, max)\n", w.groupby('zone').rest_na_baixa.agg(['median','min','max']).to_string())
print("Baixa antes do mínimo de venda? (rest < min_sale):", (w.rest_na_baixa < w.min_sale_days).mean().round(2), "| por zona:", w.assign(x=w.rest_na_baixa<w.min_sale_days).groupby('zone').x.mean().round(2).to_dict())
# 2) estoque do lote no último dia vendável (rest >= min_sale) e cobertura pela demanda do SKU
last = inv.merge(w[['lot_id','expiry_date','min_sale_days']], on='lot_id')
last['rest'] = (last.expiry_date - last.date_key).dt.days
ls = last[last.rest >= last.min_sale_days].sort_values('date_key').groupby('lot_id').tail(1).set_index('lot_id')
w = w.set_index('lot_id')
w['q_ultimo_dia_vendavel'] = ls.q
w['data_ultimo_vendavel'] = ls.date_key
w['recebido_un'] = w.recebido
# demanda: separações do SKU (todos os lotes) nos 28 dias antes de perder a condição de venda
dm = []
for lid, r in w.iterrows():
    ref = r.data_ultimo_vendavel if pd.notna(r.data_ultimo_vendavel) else r.first_in
    ref = pd.to_datetime(ref)
    s = pk[(pk.sku_id==r.sku_id)&(pk.date_key>ref-pd.Timedelta(days=28))&(pk.date_key<=ref)].q.sum()/28
    dm.append(s)
w['demanda_dia'] = dm
w['cobertura_dias'] = w.q_ultimo_dia_vendavel / w.demanda_dia.replace(0, np.nan)
w['janela_dias'] = (w.expiry_date - w.data_ultimo_vendavel).dt.days
print("\nLotes sem nenhum dia vendável em estoque (chegaram já abaixo do mínimo de venda):", w.q_ultimo_dia_vendavel.isna().sum(), "| un:", w.loc[w.q_ultimo_dia_vendavel.isna(),'q'].sum())
v = w.dropna(subset=['q_ultimo_dia_vendavel'])
print("Cobertura do que sobrou (dias de venda do SKU) na última data vendável: mediana %.0f, p25 %.0f, p75 %.0f" % tuple(v.cobertura_dias.quantile([.5,.25,.75])))
print("Sobra ao fim da janela vendável como pct do recebido: mediana %.0f" % (100*(v.q_ultimo_dia_vendavel/v.recebido_un).median()))
print("\nPor grupo, unidades vencidas em lotes com cobertura > 1 dia (excesso em relação à venda):")
v = v.assign(excesso = v.cobertura_dias > 1)
print(v.groupby(['grupo','excesso']).q.sum().to_string())
w.reset_index().to_csv('fefo_lotes_vencidos_b.csv', index=False)
print("\nExemplos (5 maiores em custo):")
print(w.sort_values('custo', ascending=False)[['sku_id','zone','grupo','q','recebido_un','picked','q_ultimo_dia_vendavel','cobertura_dias','janela_dias','pct_vida_na_chegada']].head(5).round(2).to_string())
