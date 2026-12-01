"""Fase 4, problema 2 - passo 1: previsão diária de todos os itens (método escolhido no problema 1).

Uso (da raiz do projeto):  python -W ignore src/safety_stock_forecast.py   (~10 s)
Grava data/forecast_all_items.npz (uso interno do passo 2; data/ não é versionado).

Para cada dia t (origem) a previsão usa só o que se sabia até a véspera (t-1) e cobre os dias t..t+H-1.
- Grupos AX, AY, BY, BZ, CY: regressão com nível dos últimos 180 dias sem dias de promoção
  (efeitos: dia da semana, Natal, pós-Natal, 3 faixas de promoção), re-estimada a cada 7 dias.
  Promoção "como hoje": só entra se o planejamento já sabia dela no dia da previsão.
- Grupo CZ: média do mesmo dia da semana nas últimas 52 semanas.
Só lê data/sdc.db (somente leitura).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dcanalysis import ROOT, log, q  # noqa: E402

TESTE_INI = "2025-11-01"
H = 25            # horizonte máximo de previsão (maior prazo real arredondado + folga)
ORIG_INI = 200    # primeira origem calculada (~meados de mai/2025): dá ~165 dias de erro antes do teste
NATAL = lambda d: ((d.month == 12) & (d.day >= 2)) | ((d.month == 1) & (d.day <= 5))   # noqa: E731
POSNATAL = lambda d: ((d.month == 1) & (d.day >= 6)) | (d.month == 2) | ((d.month == 3) & (d.day == 1))  # noqa: E731
FAIXAS = [(1, 14), (15, 24), (25, 100)]
REFIT, WARMUP, W = 7, 56, 180

# ---------------- dados (demanda = quantidade pedida)
ol = q("""select ol.sku_id, ol.order_date d, ol.qty_ordered_units y, s.unit_price p
          from fact_order_line ol join dim_sku s using(sku_id)""")
ol["d"] = pd.to_datetime(ol.d)
dias = pd.date_range(ol.d.min(), ol.d.max())
T = len(dias)
t0 = int(np.searchsorted(dias, pd.Timestamp(TESTE_INI)))
itens = np.arange(600)
Yfull = ol.pivot_table(index="sku_id", columns="d", values="y", aggfunc="sum", fill_value=0)\
          .reindex(index=itens, columns=dias, fill_value=0)
assert int(Yfull.values.sum()) == int(ol.y.sum())  # conferência com o banco

# ABC (receita pedida no ano de teste, 80/95%) e XYZ (variação da venda diária no ano de teste): igual ao problema 1
teste = ol[ol.d >= TESTE_INI]
rec = (teste.y * teste.p).groupby(teste.sku_id).sum().reindex(itens, fill_value=0).sort_values(ascending=False)
ac = rec.cumsum() / rec.sum()
abc = pd.Series(np.where(ac.shift(fill_value=0) < 0.80, "A", np.where(ac.shift(fill_value=0) < 0.95, "B", "C")), index=rec.index).reindex(itens)
yt = Yfull.iloc[:, t0:]
cv = (yt.std(axis=1) / yt.mean(axis=1)).fillna(9)
xyz = pd.Series(np.where(cv < 0.5, "X", np.where(cv < 1, "Y", "Z")), index=itens)
grupo = (abc + xyz).to_numpy()
n = len(itens)

Y = np.zeros((n, T + H))
Y[:, :T] = Yfull.to_numpy(dtype=float)
dd = pd.date_range(dias[0], periods=T + H)
Xc = np.column_stack([(dd.dayofweek == k).astype(float) for k in range(7)] + [NATAL(dd).astype(float), POSNATAL(dd).astype(float)])

# promoções: desconto por item-dia e dia em que o planejamento soube (inf = nunca)
pr = q("select * from aux_promotion")
for c in ("start_date", "end_date", "communicated_to_planning_date"):
    pr[c] = pd.to_datetime(pr[c])
disc = np.zeros((n, T + H)); cidx = np.full((n, T + H), np.inf)
for r in pr.itertuples():
    i = r.sku_id
    a = max(0, int((r.start_date - dias[0]).days)); b = min(T + H - 1, int((r.end_date - dias[0]).days))
    if b < a:
        continue
    c = np.inf if pd.isna(r.communicated_to_planning_date) else int((r.communicated_to_planning_date - dias[0]).days)
    sel = disc[i, a:b + 1] < r.discount_pct
    disc[i, a:b + 1] = np.where(sel, r.discount_pct, disc[i, a:b + 1])
    cidx[i, a:b + 1] = np.where(sel, c, cidx[i, a:b + 1])
Bk = [((disc >= lo) & (disc <= hi)).astype(float) for lo, hi in FAIXAS]

# nível: últimos 180 dias sem dias de promoção
S = np.concatenate([np.zeros((n, 1)), np.cumsum(Y, axis=1)], axis=1)
base = (disc == 0).astype(float)
SY = np.concatenate([np.zeros((n, 1)), np.cumsum(Y * base, axis=1)], axis=1)
SN = np.concatenate([np.zeros((n, 1)), np.cumsum(base, axis=1)], axis=1)
NIV = np.full((n, T), np.nan)
for t in range(1, T):
    a = max(0, t - W)                      # antes de 180 dias de histórico, usa o que existe
    num, den = SY[:, t] - SY[:, a], SN[:, t] - SN[:, a]
    simples = (S[:, t] - S[:, a]) / (t - a)
    with np.errstate(divide="ignore", invalid="ignore"):
        NIV[:, t] = np.where(den > 0, num / den, simples)

grupos_reg = [g for g in sorted(set(grupo)) if g != "CZ"]
gidx = {g: np.where(grupo == g)[0] for g in sorted(set(grupo))}


def ajusta(g, t):
    gi = gidx[g]
    s = np.arange(WARMUP, t)
    lvl = NIV[gi][:, s]
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = Y[gi][:, s] / lvl
    X = np.concatenate([np.broadcast_to(Xc[s][None], (len(gi), len(s), Xc.shape[1])),
                        np.stack([b[gi][:, s] for b in Bk], axis=-1)], axis=-1)
    ok = np.isfinite(ratio) & (lvl > 0)
    beta, *_ = np.linalg.lstsq(X[ok], ratio[ok], rcond=None)
    return beta


F = np.zeros((n, T - ORIG_INI, H), dtype=np.float32)
betas = {}
for t in range(ORIG_INI, T):
    if (t - ORIG_INI) % REFIT == 0:
        for g in grupos_reg:
            betas[g] = ajusta(g, t)
    dh = np.arange(t, t + H)
    for g in grupos_reg:
        gi, b = gidx[g], betas[g]
        mult = Xc[dh] @ b[:Xc.shape[1]]
        prom = np.zeros((len(gi), H))
        for k in range(len(Bk)):
            prom += b[Xc.shape[1] + k] * Bk[k][gi][:, dh] * (cidx[gi][:, dh] <= t)   # "como hoje"
        F[gi, t - ORIG_INI] = NIV[gi, t][:, None] * np.clip(mult[None, :] + prom, 0, None)
    gi = gidx["CZ"]                       # média móvel 52 semanas, mesmo dia da semana
    for j in range(H):
        bse = 7 * int(np.ceil((j + 1) / 7))
        idx = t + j - (bse + 7 * np.arange(52)); idx = idx[idx >= 0]
        F[gi, t - ORIG_INI, j] = Y[gi][:, idx].mean(axis=1)
F = np.nan_to_num(F)
np.savez_compressed(ROOT / "data" / "forecast_all_items.npz", F=F, Y=Y[:, :T], grupo=grupo, abc=abc.to_numpy(),
                    dias=dias.strftime("%Y-%m-%d").to_numpy(), t0=t0, orig_ini=ORIG_INI)
print("grupos:", pd.Series(grupo).value_counts().sort_index().to_dict(), "| origens:", F.shape[1], "| teste começa no dia", t0)
log("04g", f"previsão diária de todos os itens (método do problema 1: regressão com nível de 180 dias sem dias de promoção; CZ = média móvel de 52 semanas), "
         f"promoção como hoje, origens de {dias[ORIG_INI]:%Y-%m-%d} a {dias[-1]:%Y-%m-%d}, regressão re-estimada a cada {REFIT} dias; demanda = quantidade pedida")
