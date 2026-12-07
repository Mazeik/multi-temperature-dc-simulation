"""Fase 4, problema 2 - passo 2: simulação dia a dia do ponto de pedido (nov/2025 a out/2026).

Uso (da raiz do projeto, depois de rodar src/safety_stock_forecast.py):
    python -W ignore src/safety_stock_simulation.py [repeticoes] [cenarios]
    ex.: python -W ignore src/safety_stock_simulation.py 5 hoje,completo,a995,completo@0.75,completo@0.5
Só lê data/sdc.db. Grava reports/phase4/04g_estoque_seguranca_resumo.csv.

Ideia: "rodar o ano de novo" com uma regra de compra diferente e ver o que acontece com a falta,
o estoque, o dinheiro parado e os paletes. Tudo o que não é a regra fica igual ao que aconteceu:
- a venda pedida de cada dia (demanda real, quantidade pedida);
- o estoque e as compras em aberto no dia 01/11/2025 (ponto de partida real);
- o prazo de cada compra nova e se a carga é recusada: sorteados entre as compras reais do mesmo
  fornecedor no mesmo mês do ano de teste (o "mundo real" do teste);
- a quantidade de cada compra: igual à praticada hoje pelo item (em dias de venda recente).
Venda que não tem estoque é perdida (não fica para depois), como nos dados.

Regras comparadas (cenários):
  hoje         = ponto de pedido praticado por item (quantil 85% da posição = estoque + compras em aberto, em dias de venda;
                 o quantil foi calibrado para o estoque médio simulado bater com o real; QPP=0.5 seria a mediana)
  combustivel  = previsão da venda durante o prazo médio real do fornecedor, sem reserva
  completo     = combustível + reserva (A 99, B 95, C 90, CZ 85 em 100 compras sem faltar)
  a995         = igual ao completo, mas A com 99,5
  bc_nominal   = completo, mas B e C usam o prazo combinado (cadastro) no combustível (sensibilidade)
Parâmetros das regras novas só usam o passado: prazo médio e variação do ano 1 (nov/24 a out/25);
erro da previsão medido nos últimos 180 dias antes de cada dia.

"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dcanalysis import OUT, ROOT, log, q, save  # noqa: E402

REP = int(sys.argv[1]) if len(sys.argv) > 1 else 5
Z = {"A": 2.326, "B": 1.645, "C": 1.282, "CZ": 1.036}       # 99%, 95%, 90%, 85%
Z_A995 = 2.576
CAMINHAO = 26   # maior carga registrada nos dados (paletes por caminhão)
JAN_ERRO = 180

pv = np.load(ROOT / "data" / "forecast_all_items.npz", allow_pickle=True)
F, Y, grupo, abc = pv["F"], pv["Y"], pv["grupo"].astype(str), pv["abc"].astype(str)
grupo_o = pv["grupo_o"].astype(str)   # group of each item at each forecast origin (past-only classification)
# abc / grupo = group at the start of the test year: used only to report results by class
dias = pd.to_datetime(pv["dias"]); t0, OI = int(pv["t0"]), int(pv["orig_ini"])
T, n, H = Y.shape[1], Y.shape[0], F.shape[2]

sku = q("select * from dim_sku order by sku_id")
sup = q("select * from dim_supplier")
zona = sku.zone.to_numpy(); fid = sku.supplier_id.to_numpy()
upp = (sku.units_per_case * sku.cases_per_pallet).to_numpy(float)
upc = sku.units_per_case.to_numpy(float)
custo = sku.unit_cost.to_numpy(float)
nominal = sku.supplier_id.map(sup.set_index("supplier_id").nominal_lead_time_days).to_numpy(float)
CAP = {z: q("select count(*) n from dim_location where zone=:z and location_type in ('pick','reserve')", z=z).n[0]
       for z in ("dry", "chilled", "frozen")}

# ---------------- dados reais: estoque, recebimento, separação (para o ponto de partida e conferência)
def pivo(sql, col):
    d = q(sql); d["d"] = pd.to_datetime(d.d)
    return d.pivot_table(index="sku_id", columns="d", values=col, aggfunc="sum", fill_value=0)\
            .reindex(index=range(n), columns=dias, fill_value=0).to_numpy(float)
I_real = pivo("select date_key d, sku_id, sum(qty_units) q from fact_inventory_daily group by 1,2", "q")
P_real = pivo("select order_date d, sku_id, sum(qty_picked_units) p from fact_order_line group by 1,2", "p")
NP_real = pivo("select date_key d, sku_id, sum(n_pallets) p from fact_inventory_daily group by 1,2", "p")

po = q("select * from fact_purchase_order")
for c in ("order_date", "arrival_date"):
    po[c] = pd.to_datetime(po[c])
po["prazo"] = (po.arrival_date - po.order_date).dt.days
ano1 = po[(po.order_date >= "2024-11-01") & (po.order_date < "2025-11-01") & po.prazo.notna()]
teste = po[(po.order_date >= dias[t0]) & po.prazo.notna()]

# prazo real do ano 1 por fornecedor (o que o planejamento já sabia): média e desvio (só cargas recebidas)
lt1 = ano1[ano1.status == "RECEIVED"].groupby("supplier_id").prazo.agg(["mean", "std"])
lt_med = pd.Series(fid).map(lt1["mean"]).to_numpy(); lt_dp = pd.Series(fid).map(lt1["std"]).to_numpy()

# "mundo real" do teste: compras reais por fornecedor e mês (prazo, recusada?)
teste = teste.assign(m=teste.order_date.dt.month, rej=(teste.status == "REJECTED"))
sorteio = {k: (g.prazo.to_numpy(int), g.rej.to_numpy()) for k, g in teste.groupby(["supplier_id", "m"])}
sorteio_f = {k: (g.prazo.to_numpy(int), g.rej.to_numpy()) for k, g in teste.groupby("supplier_id")}

# ---------------- regra de hoje, por item (mediana das compras do ano de teste)
cs = np.concatenate([np.zeros((n, 1)), np.cumsum(Y, axis=1)], axis=1)
def d28(t):                                  # venda média dos 28 dias até t (inclusive)
    return (cs[:, t + 1] - cs[:, max(0, t - 27)]) / min(28, t + 1)
po_s = po.sort_values(["sku_id", "order_date"])
reg = []
for s, g in po_s[po_s.order_date >= dias[t0]].groupby("sku_id"):
    od, ad, qq = g.order_date.values, g.arrival_date.fillna(pd.Timestamp("2030-01-01")).values, g.ordered_qty_units.values
    allg = po_s[po_s.sku_id == s]
    for k in range(len(g)):
        t = int((pd.Timestamp(od[k]) - dias[0]).days)
        em_aberto = allg[(allg.order_date < od[k]) & (allg.arrival_date.fillna(pd.Timestamp("2030-01-01")) > od[k])].ordered_qty_units.sum()
        dm = d28(t)[s]
        if dm > 0:
            reg.append((s, (I_real[s, t] + em_aberto) / dm, qq[k] / dm))
QPP = float(os.environ.get("QPP", "0.85"))   # quantil do ponto de pedido praticado (calibração)
reg = pd.DataFrame(reg, columns=["sku", "pp_dias", "q_dias"]).groupby("sku").agg(pp_dias=("pp_dias", lambda x: x.quantile(QPP)), q_dias=("q_dias", "median"))
pp_hoje = reg.pp_dias.reindex(range(n)).to_numpy(); q_dias = reg.q_dias.reindex(range(n)).to_numpy()
semcompra = np.isnan(q_dias)                 # itens sem compra no ano de teste: não compram na simulação
pp_hoje = np.nan_to_num(pp_hoje); q_dias = np.nan_to_num(q_dias)

# ---------------- erro da previsão no prazo de cada item (para a reserva), só com o passado
def horizonte(cen):
    h = np.ceil(lt_med).astype(int)
    if cen == "bc_nominal":
        h = np.where(np.char.startswith(abc, "A"), h, nominal.astype(int))
    return np.clip(h, 1, H)

def erros(h):
    """E[i, o] = previsão da soma de h_i dias a partir da origem o - venda real nesses dias."""
    no = F.shape[1]
    mask = np.arange(H)[None, :] < h[:, None]
    Fs = (F * mask[:, None, :]).sum(axis=2)
    o = np.arange(OI, OI + no)
    A = np.stack([cs[i, np.minimum(o + h[i], T)] - cs[i, o] for i in range(n)])
    E = Fs - A
    fim = o[None, :] + h[:, None] - 1           # último dia da janela de cada origem
    E[fim > T - 1] = np.nan
    return Fs, E, fim

def sigma_no_dia(E, fim, t):
    """Raiz do erro quadrático médio das origens cuja janela já fechou até t, nos últimos 180 dias."""
    o = np.arange(OI, OI + E.shape[1])
    ok = (fim <= t) & (o[None, :] > t - JAN_ERRO - fim.max() + fim.min())
    ok &= (o[None, :] >= t - JAN_ERRO) & np.isfinite(E)
    e2 = np.where(ok, E ** 2, 0).sum(axis=1); k = ok.sum(axis=1)
    return np.sqrt(np.where(k > 0, e2 / np.maximum(k, 1), 0))

# ---------------- simulação
def simula(cen, seed):
    """cen pode ter sufixo "@f": a quantidade de cada compra do RESFRIADO vira f x a praticada,
    arredondada para caixa fechada (ex.: completo@0.5)."""
    qmult = 1.0
    if "@" in cen:
        cen, qmult = cen.split("@")[0], float(cen.split("@")[1])
    rng = np.random.default_rng(seed)
    nd = T - t0
    estoque = I_real[:, t0 - 1].copy()
    chega = np.zeros((n, nd + 80)); sai_aberto = np.zeros((n, nd + 80))   # chegada aceita / fim do "em aberto"
    em_aberto = np.zeros(n)
    for r in po[(po.order_date < dias[t0]) & ((po.arrival_date >= dias[t0]) | po.arrival_date.isna())].itertuples():
        k = int((r.arrival_date - dias[t0]).days) if pd.notna(r.arrival_date) else nd + 79
        em_aberto[r.sku_id] += r.ordered_qty_units; sai_aberto[r.sku_id, k] += r.ordered_qty_units
        if r.status == "RECEIVED":
            chega[r.sku_id, k] += r.ordered_qty_units
    if cen != "hoje":
        h = horizonte(cen)
        Fs, E, fim = erros(h)
        # protection factor and "A" status of each item on each day come from its group at that origin
        # (a group that changes during the year changes the protection), not from the test-year class
        ini = np.char.startswith
        zmat = np.select([grupo_o == "CZ", ini(grupo_o, "A"), ini(grupo_o, "B")], [Z["CZ"], Z["A"], Z["B"]], default=Z["C"])
        if cen == "a995":
            zmat = np.where(ini(grupo_o, "A"), Z_A995, zmat)
        eh_mat = ini(grupo_o, "A")
        if cen == "combustivel":
            zmat = np.zeros_like(zmat)
    venda = np.zeros((n, nd)); corte = np.zeros((n, nd)); est = np.zeros((n, nd)); comp = 0
    pal_chega = np.zeros((sup.supplier_id.max() + 1, nd + 80))   # paletes que chegam por fornecedor e dia (caminhões)
    comp_zona = {"dry": 0, "chilled": 0, "frozen": 0}
    for k in range(nd):
        t = t0 + k
        estoque += chega[:, k]; em_aberto -= sai_aberto[:, k]
        v = np.minimum(estoque, Y[:, t]); estoque -= v
        venda[:, k] = v; corte[:, k] = Y[:, t] - v; est[:, k] = estoque
        # fim do dia: decide a compra (posição = estoque + compras em aberto)
        dm = d28(t)
        if cen == "hoje":
            pp = pp_hoje * dm
        else:
            o = t + 1 - OI
            if k % 7 == 0 or k == 0:
                sg = sigma_no_dia(E, fim, t)
            combust = Fs[:, min(o, Fs.shape[1] - 1)]
            d_dia = combust / h
            oc = min(o, zmat.shape[1] - 1)
            sg_tot = np.where(eh_mat[:, oc], np.sqrt(sg ** 2 + (d_dia * np.nan_to_num(lt_dp)) ** 2), sg)
            pp = combust + zmat[:, oc] * sg_tot
        compra = (estoque + em_aberto <= pp) & ~semcompra & (q_dias * dm > 0)
        for i in np.where(compra)[0]:
            qq = np.ceil(q_dias[i] * dm[i])
            if zona[i] == "chilled" and qmult != 1.0:
                upc_i = upc[i]
                qq = max(upc_i, np.ceil(qq * qmult / upc_i) * upc_i)
            lts, rej = sorteio.get((fid[i], dias[t].month), sorteio_f[fid[i]])
            j = rng.integers(len(lts)); kk = k + lts[j]   # pedido com data do dia t chega em t + prazo (como nos dados)
            kk = min(kk, nd + 79)
            em_aberto[i] += qq; sai_aberto[i, kk] += qq
            if not rej[j]:
                chega[i, kk] += qq
            comp += 1; comp_zona[zona[i]] += 1
            pal_chega[fid[i], kk] += qq / upp[i]
    cam = np.ceil(pal_chega[:, :nd] / CAMINHAO)            # caminhões por fornecedor e dia (até 26 paletes)
    return venda, corte, est, comp, comp_zona, cam

def resumo(cen, res):
    venda, corte, est = (np.mean([r[x] for r in res], axis=0) for x in range(3))
    dem = venda + corte
    pal = np.ceil(est / upp[:, None])
    lin = {"cenário": cen, "compras/ano": np.mean([r[3] for r in res])}
    lin["falta_total_%"] = 100 * corte.sum() / dem.sum()
    for c in "ABC":
        m = abc == c; lin[f"falta_{c}_%"] = 100 * corte[m].sum() / dem[m].sum()
    for zz in ("dry", "chilled", "frozen"):
        m = zona == zz; lin[f"falta_{zz}_%"] = 100 * corte[m].sum() / dem[m].sum()
    lin["estoque_medio_un"] = est.sum(axis=0).mean()
    lin["capital_medio_R$"] = (est * custo[:, None]).sum(axis=0).mean()
    for zz in ("dry", "chilled", "frozen"):
        p = pal[zona == zz].sum(axis=0)
        lin[f"paletes_{zz}_media"] = p.mean(); lin[f"paletes_{zz}_p95"] = np.percentile(p, 95)
        lin[f"dias_acima_100_{zz}"] = int((p > CAP[zz]).sum())
    for c in "ABC":
        m = abc == c; lin[f"capital_{c}_R$"] = (est[m] * custo[m, None]).sum(axis=0).mean()
        lin[f"paletes_{c}_media"] = pal[m].sum(axis=0).mean()
    zsup = sup.set_index("supplier_id").zone
    for zz in ("dry", "chilled", "frozen"):
        ids = zsup[zsup == zz].index.to_numpy()
        lin[f"caminhoes_{zz}"] = np.mean([r[5][ids].sum() for r in res])
        lin[f"compras_{zz}"] = np.mean([r[4][zz] for r in res])
        m = zona == zz; lin[f"capital_{zz}_R$"] = (est[m] * custo[m, None]).sum(axis=0).mean()
    lin["_pal_zona"] = {zz: pal[zona == zz].sum(axis=0) for zz in ("dry", "chilled", "frozen")}
    return lin, corte, dem, est

if __name__ == "__main__":
    cens = sys.argv[2].split(",") if len(sys.argv) > 2 else ["hoje", "combustivel", "completo", "a995", "bc_nominal"]
    linhas, por_item = [], {}
    for cen in cens:
        res = [simula(cen, 100 + s) for s in range(REP)]
        lin, corte, dem, est = resumo(cen, res)
        linhas.append(lin); por_item[cen] = (corte.sum(1), dem.sum(1), est.mean(1))
        print(cen, round(lin["falta_total_%"], 2), flush=True)
    # realidade do ano de teste (para conferir a regra "hoje")
    dem_r = Y[:, t0:]; corte_r = dem_r - P_real[:, t0:]; est_r = I_real[:, t0:]
    real = {"cenário": "REAL (dados)", "falta_total_%": 100 * corte_r.sum() / dem_r.sum()}
    for c in "ABC":
        m = abc == c; real[f"falta_{c}_%"] = 100 * corte_r[m].sum() / dem_r[m].sum()
    for zz in ("dry", "chilled", "frozen"):
        m = zona == zz; real[f"falta_{zz}_%"] = 100 * corte_r[m].sum() / dem_r[m].sum()
        p = NP_real[zona == zz, t0:].sum(axis=0); p2 = np.ceil(est_r[zona == zz] / upp[zona == zz, None]).sum(axis=0)
        real[f"paletes_{zz}_media"] = p.mean(); real[f"paletes_{zz}_p95"] = np.percentile(p, 95)
        real[f"dias_acima_100_{zz}"] = int((p > CAP[zz]).sum())
        real[f"paletes_{zz}_media_metodo_sim"] = p2.mean()
        real.setdefault("_pal_zona", {})[zz] = p; real.setdefault("_pal_zona_sim", {})[zz] = p2
    real["estoque_medio_un"] = est_r.sum(axis=0).mean(); real["capital_medio_R$"] = (est_r * custo[:, None]).sum(axis=0).mean()
    linhas.append(real)
    # Ocupação "corrigida": série real de paletes + diferença simulada x fator (paletes reais por lote / paletes calculados por item)
    base = next((l for l in linhas if l["cenário"] == "hoje"), None)
    for l in linhas:
        for zz in ("dry", "chilled", "frozen"):
            f = real["_pal_zona"][zz].mean() / real["_pal_zona_sim"][zz].mean()
            if l["cenário"] == "REAL (dados)":
                serie = real["_pal_zona"][zz]
            elif base is not None:
                serie = real["_pal_zona"][zz] + f * (l["_pal_zona"][zz] - base["_pal_zona"][zz])
            else:
                continue
            l[f"ocupacao_media_{zz}_%"] = 100 * serie.mean() / CAP[zz]
            l[f"ocupacao_p95_{zz}_%"] = 100 * np.percentile(serie, 95) / CAP[zz]
            l[f"dias_acima_capacidade_{zz}"] = int((serie > CAP[zz]).sum())
    out = pd.DataFrame(linhas)
    out = out.drop(columns=[c for c in out.columns if c.startswith("_")])
    save(out.round(3), "04g_estoque_seguranca_resumo")
    log("04g", f"simulação dia a dia do ponto de pedido, ano de teste {dias[t0]:%Y-%m-%d} a {dias[-1]:%Y-%m-%d}, {REP} repetições, cenários {', '.join(cens)}; "
               f"regra de hoje calibrada no quantil {QPP:.0%} da posição (estoque + compras em aberto) praticada por item; "
               f"reserva = z x erro da previsão no prazo (A 99%, B 95%, C 90%, CZ 85%), A soma a variação do prazo do fornecedor; "
               f"prazo e recusa sorteados do mesmo fornecedor e mês do ano de teste; quantidade de cada compra igual à praticada (resfriado @f = fração); "
               f"caminhão = 26 paletes (maior carga registrada); demanda simulada = banco")
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60)
    print(out.set_index("cenário").T.round(1).to_string())
    print("capacidade (posições pick+reserva):", CAP)
