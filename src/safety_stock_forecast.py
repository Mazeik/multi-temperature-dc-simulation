"""Phase 4, problem 2 - step 1: daily forecast of all items (method chosen in problem 1), WITHOUT look-ahead.

Usage (from the project root):  python -W ignore src/safety_stock_forecast.py   (~10 s)
Writes data/forecast_all_items.npz (internal use of step 2; data/ is not versioned).

For each day t (origin) the forecast uses only what was known up to the eve (t-1) and covers days t..t+H-1.
- Groups other than CZ: regression with a level from the last 180 days without promotion days
  (effects: weekday, Christmas, post-Christmas, 3 promotion bands), re-estimated every 7 days.
  Promotions "as today": a promotion counts only if planning already knew it on the forecast day,
  for the forecast AND for training and the level (a day with a promotion nobody communicated is not flagged).
- Group CZ: mean of the same weekday over the last 52 weeks.
- ABC/XYZ groups are recomputed every 28 days from the previous 365 days only (fewer days for the first
  origins, which start on day 200). Groups with fewer than 5 items borrow the fit of their whole ABC class.
- The file also stores each item's group at every origin (grupo_o) and its group at the start of the
  test year (grupo, abc), which step 2 uses to report results by class.
Reads only data/sdc.db (read-only).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dcanalysis import ROOT, log, q  # noqa: E402

TESTE_INI = "2025-11-01"  # (kept name from the original script)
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

Yv = Yfull.to_numpy(dtype=float)
price = ol.drop_duplicates("sku_id").set_index("sku_id").p.reindex(itens).fillna(0).to_numpy(dtype=float)
CLASS_WINDOW, RECLASS, MIN_GROUP = 365, 28, 5


def classify(t):
    """ABC (revenue ordered, cuts 80/95%) and XYZ (CV of daily demand) using ONLY days before t."""
    w = Yv[:, max(0, t - CLASS_WINDOW):t]
    rev = (w * price[:, None]).sum(axis=1)
    order = np.argsort(-rev, kind="stable")
    prev = np.concatenate([[0.0], np.cumsum(rev[order])[:-1]]) / rev.sum()
    ab = np.empty(len(itens), dtype="<U1")
    ab[order] = np.where(prev < 0.80, "A", np.where(prev < 0.95, "B", "C"))
    mean = w.mean(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        cv = np.where(mean > 0, w.std(axis=1, ddof=1) / mean, 9.0)
    return np.char.add(ab, np.where(cv < 0.5, "X", np.where(cv < 1, "Y", "Z")))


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
dayidx = np.arange(T + H)[None, :]
disc_known = np.where(cidx <= dayidx, disc, 0.0)   # a day counts as promotion only if planning was told by that day
Bk = [((disc >= lo) & (disc <= hi)).astype(float) for lo, hi in FAIXAS]               # real promotions (future days)
Bk_train = [((disc_known >= lo) & (disc_known <= hi)).astype(float) for lo, hi in FAIXAS]  # what the planner could flag

# nível: últimos 180 dias sem dias de promoção
S = np.concatenate([np.zeros((n, 1)), np.cumsum(Y, axis=1)], axis=1)
base = (disc_known == 0).astype(float)
SY = np.concatenate([np.zeros((n, 1)), np.cumsum(Y * base, axis=1)], axis=1)
SN = np.concatenate([np.zeros((n, 1)), np.cumsum(base, axis=1)], axis=1)
NIV = np.full((n, T), np.nan)
for t in range(1, T):
    a = max(0, t - W)                      # antes de 180 dias de histórico, usa o que existe
    num, den = SY[:, t] - SY[:, a], SN[:, t] - SN[:, a]
    simples = (S[:, t] - S[:, a]) / (t - a)
    with np.errstate(divide="ignore", invalid="ignore"):
        NIV[:, t] = np.where(den > 0, num / den, simples)

def fit(members, t):
    s_ = np.arange(WARMUP, t)
    lvl = NIV[members][:, s_]
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = Y[members][:, s_] / lvl
    X = np.concatenate([np.broadcast_to(Xc[s_][None], (len(members), len(s_), Xc.shape[1])),
                        np.stack([b[members][:, s_] for b in Bk_train], axis=-1)], axis=-1)
    ok = np.isfinite(ratio) & (lvl > 0)
    beta, *_ = np.linalg.lstsq(X[ok], ratio[ok], rcond=None)
    return beta


n_or = T - ORIG_INI
F = np.zeros((n, n_or, H), dtype=np.float32)
grupo_o = np.empty((n, n_or), dtype="<U2")
betas, lab = {}, None
for t in range(ORIG_INI, T):
    k = t - ORIG_INI
    if k % RECLASS == 0:
        lab = classify(t)
    grupo_o[:, k] = lab
    gidx = {g: np.where(lab == g)[0] for g in sorted(set(lab))}
    if k % REFIT == 0 or k % RECLASS == 0:
        for g, gi in gidx.items():
            if g != "CZ":
                betas[g] = fit(gi if len(gi) >= MIN_GROUP else np.where(np.char.startswith(lab, g[0]))[0], t)
    dh = np.arange(t, t + H)
    for g, gi in gidx.items():
        if g == "CZ":                    # moving average of 52 weeks, same weekday
            for j in range(H):
                bse = 7 * int(np.ceil((j + 1) / 7))
                idx = t + j - (bse + 7 * np.arange(52)); idx = idx[idx >= 0]
                F[gi, k, j] = Y[gi][:, idx].mean(axis=1)
            continue
        b = betas[g]
        mult = Xc[dh] @ b[:Xc.shape[1]]
        prom = np.zeros((len(gi), H))
        for q_ in range(len(Bk)):
            prom += b[Xc.shape[1] + q_] * Bk[q_][gi][:, dh] * (cidx[gi][:, dh] <= t)   # "as today"
        F[gi, k] = NIV[gi, t][:, None] * np.clip(mult[None, :] + prom, 0, None)
F = np.nan_to_num(F)
i0 = t0 - ORIG_INI                      # origin index of the first test day
grupo, abc = grupo_o[:, i0], np.char.array(grupo_o[:, i0]).astype("<U1")
np.savez_compressed(ROOT / "data" / "forecast_all_items.npz", F=F, Y=Y[:, :T], grupo=grupo, abc=abc,
                    grupo_o=grupo_o, dias=dias.strftime("%Y-%m-%d").to_numpy(), t0=t0, orig_ini=ORIG_INI)
print("groups at the start of the test:", pd.Series(grupo).value_counts().sort_index().to_dict(), "| origins:", F.shape[1], "| test starts on day", t0)
print("items that change group during the test year:", int((grupo_o[:, i0:] != grupo_o[:, [i0]]).any(axis=1).sum()))
log("04g", f"daily forecast of all items without look-ahead (problem 1 method: regression with a 180-day level without promotion days; CZ = 52-week moving average), "
         f"promotions as today (also in training and level), ABC/XYZ recomputed every {RECLASS} days from the previous {CLASS_WINDOW} days, "
         f"origins from {dias[ORIG_INI]:%Y-%m-%d} to {dias[-1]:%Y-%m-%d}, regression re-estimated every {REFIT} days; demand = quantity ordered")
