"""Replay lote a lote: real (X=0), regras de tolerância X e FEFO à risca; vencido, unidades redirecionadas e SKU-dias redirecionados.

Uso (da raiz do projeto, com data/sdc.db gerado): python -I -W ignore src/fefo_expiry/03_replay_fefo.py data/sdc.db
Saídas em reports/phase4/fefo/. Só lê o banco; não abre gabarito, simulator nem parameters. Entrada 18 do diário.
"""
import os, sys
sys.argv[1] = os.path.abspath(sys.argv[1])
os.makedirs("reports/phase4/fefo", exist_ok=True)
os.chdir("reports/phase4/fefo")
# Fase 4, problema 3 - passo 2: replay lote a lote. Mesmo motor para o real (X=0) e para as regras de FEFO.
# Regra X (em dias de venda que ainda restam ao lote velho = validade restante - mínimo de venda):
#   lote vendável com folga < X e estoque > 0 DEVE sair primeiro (FEFO); o resto da demanda do dia segue as separações reais
#   (cap pelo estoque) e, se faltar, completa por FEFO. X=0 reproduz o real; X=inf é FEFO à risca.
# Só leitura do banco. Não abre gabarito, simulator nem parameters.
import sqlite3, sys, pandas as pd, numpy as np, collections
c = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
sku  = pd.read_sql("select sku_id, zone, supplier_id, unit_cost, min_sale_days from dim_sku", c).set_index('sku_id')
lots = pd.read_sql("select lot_id, sku_id, expiry_date from dim_lot", c)
lots['exp'] = pd.to_datetime(lots.expiry_date).map(pd.Timestamp.toordinal)
mv = pd.read_sql("select movement_id, date_key, movement_type t, sku_id, lot_id, qty_units q from fact_movement where movement_type in ('PUTAWAY','PICK','WRITE_OFF_COLD_CHAIN','WRITE_OFF_DAMAGE','WRITE_OFF_RECALL')", c)
mv['d'] = pd.to_datetime(mv.date_key).map(pd.Timestamp.toordinal)
inv0 = pd.read_sql("select sku_id, lot_id, qty_units q from fact_inventory_daily where date_key=(select min(date_key) from fact_inventory_daily) and qty_units>0", c)
d0 = pd.Timestamp('2024-11-01').toordinal(); d1 = pd.Timestamp('2026-10-31').toordinal()
exp_of = dict(zip(lots.lot_id, lots.exp))
mv = mv.sort_values('movement_id')
by_sku = {k: g for k, g in mv.groupby('sku_id')}
i0_by = {k: g for k, g in inv0.groupby('sku_id')}

def run_sku(s, X, ms):
    g = by_sku.get(s); st = collections.defaultdict(int)
    if s in i0_by:
        for l, q in zip(i0_by[s].lot_id, i0_by[s].q): st[l] += q
    put = collections.defaultdict(list); oth = collections.defaultdict(list); real = collections.defaultdict(list); tot = collections.defaultdict(int)
    if g is not None:
        for d, t, l, q in zip(g.d, g.t, g.lot_id, g.q):
            if t == 'PUTAWAY': put[d].append((l, q))
            elif t == 'PICK': real[d].append((l, q)); tot[d] += q
            else: oth[d].append((l, q))
    dias_red = [0]; expired = collections.defaultdict(int); moved = 0; short = 0; viol = 0; picked = 0; skipped_oth = 0
    for d in range(d0, d1 + 1):
        for l, q in put.get(d, ()): st[l] += q
        for l, q in oth.get(d, ()):
            take = min(q, st[l]); st[l] -= take; skipped_oth += q - take
        # perda da condição de venda: baixa dos lotes com validade restante < mínimo de venda (no real: baixa no mesmo dia da checagem)
        for l in [l for l, q in st.items() if q > 0 and exp_of[l] - d < ms]:
            expired[l] += st[l]; st[l] = 0
        Q = tot.get(d, 0)
        if Q == 0: continue
        sell = sorted([l for l, q in st.items() if q > 0], key=lambda l: (exp_of[l], l))
        take = collections.defaultdict(int); rem = Q
        # A) obrigatórios: lotes com folga < X
        for l in sell:
            if rem == 0 or exp_of[l] - d - ms >= X: break
            t = min(st[l], rem); take[l] += t; rem -= t
        # B) separações reais (limitadas ao estoque)
        for l, q in real[d]:
            if rem == 0: break
            t = min(q, st[l] - take[l], rem)
            if t > 0: take[l] += t; rem -= t
        # C) completa por FEFO
        for l in sell:
            if rem == 0: break
            t = min(st[l] - take[l], rem)
            if t > 0: take[l] += t; rem -= t
        short += rem
        # métricas: violação (pegou lote mais novo existindo mais velho) e unidades que mudaram de lote em relação ao real
        for l, t in take.items(): st[l] -= t
        picked += Q - rem
        rl = collections.defaultdict(int)
        for l, q in real[d]: rl[l] += q
        mv_d = sum(max(0, t - rl.get(l, 0)) for l, t in take.items())
        moved += mv_d
        dias_red[0] += (mv_d > 0)
        # violação: unidade saiu de lote que tem outro mais velho (vendável) ainda com estoque
        left_old = [l for l in sell if st[l] > 0]
        if left_old:
            oldest_left = exp_of[left_old[0]]
            viol += sum(t for l, t in take.items() if exp_of[l] > oldest_left)
    return expired, moved, short, viol, picked, skipped_oth, dias_red[0]

Xs = [0, 7, 14, 30, 60, 10**6]
rows = []
for X in Xs:
    for s in sku.index:
        ex, moved, short, viol, picked, so, dr = run_sku(s, X, int(sku.at[s, 'min_sale_days']))
        eu = sum(ex.values())
        rows.append((X, s, sku.at[s,'zone'], int(sku.at[s,'supplier_id']), eu, eu * sku.at[s,'unit_cost'], moved, short, viol, picked, so, dr))
    print("X =", X, "ok", flush=True)
r = pd.DataFrame(rows, columns=['X','sku_id','zone','supplier_id','vencido_un','vencido_custo','un_redirecionadas','falta_un','un_violadas','un_separadas','baixas_outras_nao_aplicadas','skudias_redirecionados'])
r['grupo'] = np.where(r.supplier_id.isin([3,13]), 'F004/F014', 'demais')
r.to_csv('fefo_replay_por_sku.csv', index=False)
print(r.groupby('X')[['vencido_un','vencido_custo','un_redirecionadas','falta_un','un_violadas','un_separadas','baixas_outras_nao_aplicadas','skudias_redirecionados']].sum().round(0).to_string())

# Custo de cumprir (PREMISSA, não dado): R$ 5, 10 e 20 por ocorrência (SKU-dia em que a separação foi a outro lote).
# Benefício máximo possível = teto da contagem direta (script 01), R$ 6.734 a custo.
t = r.groupby('X').skudias_redirecionados.sum().to_frame('ocorrencias')
for p in (5, 10, 20): t[f'custo_R${p}'] = t.ocorrencias * p
t['equilibrio_R$_por_ocorrencia'] = (6734 / t.ocorrencias.replace(0, float('nan'))).round(2)
t.to_csv('fefo_custo_de_cumprir.csv'); print(t.to_string())
