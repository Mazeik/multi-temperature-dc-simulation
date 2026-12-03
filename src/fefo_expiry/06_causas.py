"""Causa de cada lote vencido (estimativa) e teste da ideia do giro rápido (segue os scripts 01, 02 e 04).

Uso (da raiz do projeto, com data/sdc.db gerado): python -I -W ignore src/fefo_expiry/06_causas.py data/sdc.db
Saídas em reports/phase4/fefo/. Só lê o banco; não abre gabarito, simulator nem parameters. Entrada 18 do diário.
"""
import os, sys
sys.argv[1] = os.path.abspath(sys.argv[1])
os.makedirs("reports/phase4/fefo", exist_ok=True)
os.chdir("reports/phase4/fefo")
# Passo 3: causa de cada lote vencido (estimativa) e teste da ideia do giro rápido. Só usa os CSV já gerados.
import pandas as pd, numpy as np
w = pd.read_csv('fefo_lotes_vencidos_b.csv', parse_dates=['expiry_date','first_in'])
w['dias_vendaveis_chegada'] = (w.expiry_date - w.first_in).dt.days - w.min_sale_days
w['venda_na_janela'] = w.demanda_dia * w.dias_vendaveis_chegada
def causa(r):
    if r.teto_un > 0 and r.teto_un >= 0.5*r.q: return '3 FEFO violado (teto >= metade do lote)'
    if r.recebido_un > r.venda_na_janela: return '1 Lote maior que a venda do SKU na janela'
    return '2 Cabia na janela, mas sobrepôs outros lotes'
w['causa'] = w.apply(causa, axis=1)
g = w.groupby(['causa','grupo']).agg(lotes=('q','size'), un=('q','sum'), custo=('custo','sum'), teto_fefo_un=('teto_un','sum')).round(0)
print(g.to_string()); print("\nTotal por causa:\n", w.groupby('causa').agg(lotes=('q','size'), un=('q','sum'), custo=('custo','sum')).round(0).to_string())
# ideia do John: giro rápido => FEFO. giro = demanda/dia do SKU (terços entre os SKUs que tiveram lote vencido)
w['giro'] = pd.qcut(w.demanda_dia.rank(method='first'), 3, labels=['lento','médio','rápido'])
print("\nIdeia do giro rápido: vencido por terço de giro do SKU")
print(w.groupby('giro', observed=True).agg(lotes=('q','size'), un=('q','sum'), custo=('custo','sum'), teto_fefo_un=('teto_un','sum'), cobertura_mediana=('cobertura_dias','median')).round(1).to_string())
w['frac_teto'] = w.teto_un/w.q
print("\nteto FEFO como % do vencido, por terço:", (w.groupby('giro', observed=True).teto_un.sum()/w.groupby('giro', observed=True).q.sum()*100).round(1).to_dict())
w.to_csv('fefo_lotes_causas.csv', index=False)
