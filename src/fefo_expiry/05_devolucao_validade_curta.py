"""Devolução por validade curta (EXPIRING_SOON) por faixa de validade restante na saída.

Uso (da raiz do projeto, com data/sdc.db gerado): python -I -W ignore src/fefo_expiry/05_devolucao_validade_curta.py data/sdc.db
Saídas em reports/phase4/fefo/. Só lê o banco; não abre gabarito, simulator nem parameters. Entrada 18 do diário.
"""
import os, sys
sys.argv[1] = os.path.abspath(sys.argv[1])
os.makedirs("reports/phase4/fefo", exist_ok=True)
os.chdir("reports/phase4/fefo")
# Passo 2c: devolução por validade curta (EXPIRING_SOON) por faixa de validade restante na saída. Só leitura.
import sqlite3, sys, pandas as pd, numpy as np
c = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
sku = pd.read_sql("select sku_id, zone, supplier_id, unit_cost, unit_price, shelf_life_days, min_sale_days from dim_sku", c).set_index('sku_id')
lots = pd.read_sql("select lot_id, expiry_date from dim_lot", c); lots['exp'] = pd.to_datetime(lots.expiry_date)
pk = pd.read_sql("select ref_id ol, date_key, sku_id, lot_id, qty_units q from fact_movement where movement_type='PICK'", c)
pk = pk.merge(lots[['lot_id','exp']], on='lot_id'); pk['d'] = pd.to_datetime(pk.date_key)
pk['rest'] = (pk.exp - pk.d).dt.days
pk = pk.join(sku[['zone','shelf_life_days','min_sale_days']], on='sku_id')
pk['faixa'] = np.minimum(9, np.maximum(0, (pk.rest/pk.shelf_life_days*10).astype(int)))
rt = pd.read_sql("select order_line_id ol, qty_units r, reason, return_date from fact_return", c)
es = rt[rt.reason=='EXPIRING_SOON']
lines = pk.groupby('ol').q.sum().rename('qline')
pk = pk.join(lines, on='ol').join(es.set_index('ol').r.rename('r_es'), on='ol')
pk['r_es'] = pk.r_es.fillna(0) * pk.q / pk.qline                   # devolução repartida entre os lotes da linha, proporcional às unidades
t = pk.groupby(['zone','faixa']).agg(un=('q','sum'), dev=('r_es','sum'))
t['taxa_%'] = (t.dev/t.un*100).round(3)
print("Devolução EXPIRING_SOON por zona e faixa de validade restante na saída (faixa = décimo da vida útil):\n", t.round(0).assign(**{'taxa_%': t['taxa_%']}).to_string())
print("\nDevolução EXPIRING_SOON total %d un; linhas com devolução %d; todas ligadas a uma separação: %.1f%%" % (es.r.sum(), len(es), es.ol.isin(pk.ol).mean()*100))
# dias de validade restante na entrega (data da separação + 1 a 2 dias) das linhas devolvidas vs não devolvidas
pk['dev_flag'] = pk.r_es > 0
print("\nValidade restante na separação (dias), mediana por zona - linhas devolvidas x demais:\n", pk.groupby(['zone','dev_flag']).rest.median().unstack().to_string())
t.reset_index().to_csv('fefo_taxa_devolucao_faixa.csv', index=False)
print("\nCusto: devolvidas EXPIRING_SOON a custo = R$ %.0f ; a preço = R$ %.0f" % ((es.merge(sku[['unit_cost','unit_price']], left_on=es.ol.map(dict(pd.read_sql('select order_line_id, sku_id from fact_order_line', c).values)).values, right_index=True).eval('r*unit_cost').sum()), (es.merge(sku[['unit_cost','unit_price']], left_on=es.ol.map(dict(pd.read_sql('select order_line_id, sku_id from fact_order_line', c).values)).values, right_index=True).eval('r*unit_price').sum())))
