"""Phase 4, problem 1: item-level demand forecast, tested "walking through time" (no look-ahead).

Usage (from the project root):  python src/forecast_backtest.py [variants]     e.g.  v1,v90s,v180s
Reads only data/sdc.db (read-only). Writes reports/phase4/04f_forecast_summary.csv and
logs the assumptions in reports/phase4/transform_log.md.

WHAT IS TESTED
- Every day of the test year (Nov 2025 to Oct 2026) is a forecast "origin": the forecast uses only
  what was known up to the day before, and is compared with what the item really sold afterwards.
- What matters for buying is the TOTAL sold during the supplier lead time
  (chilled and frozen: 4 days; dry: 10 days). The 1-day error is also shown.
- Demand = quantity ordered (not picked), so cut demand is not hidden.
- Error = sum of absolute errors / sum of sales (weighted: big items weigh more).
- Bias = sum of (forecast - sold) / sum of sales. Positive = over-forecast (expiry);
  negative = under-forecast (stock-outs).

NO LOOK-AHEAD (what changed from the first version, written 30 Nov)
1. ABC/XYZ classes are recomputed every 28 days using ONLY the previous 365 days of sales
   (the first version classified items with the test year itself).
2. Promotions: the regression and the item level only "see" a promotion day if planning had been
   told about it by that day (communicated_to_planning_date). Promotions never communicated stay
   invisible, as they would for a real planner. Exception: the "full notice" scenario (B) assumes
   every promotion is known one month ahead, so its training also uses all of them.
3. Nothing is chosen on the test year inside this script: all variants are reported side by side.
   The method recommended in the diary is a stated decision, not a selection made here.

METHODS (the first ones do not use promotions)
1. Naive: same weekday of last week (the baseline).
2. Moving average: same weekday over the last 4 and the last 52 weeks.
3. Exponential smoothing with weekday index (indices from the last 364 days).
4. Linear regression per group (ABC x XYZ), John's idea, in several versions of the item "level":
   v1 = mean of all history; v2 = last 28 days; v90s / v180s = last 90 / 180 days leaving out
   promotion days; v90c / v180c = the same including promotion days.
   Effects (weekday, Christmas, post-Christmas, promotion by discount band) are estimated on the
   history up to the eve and re-estimated every 7 days.
   Promotion scenarios: C = the forecast never knows; A = only knows promotions communicated to
   planning by the forecast day (as today); B = knows all of them (one-month notice).
5. Croston (SBA variant) for intermittent demand.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dcanalysis import OUT, log, q, save  # noqa: E402

NB = "04f"
TEST_START = "2025-11-01"
LEAD = {"chilled": 4, "frozen": 4, "dry": 10}  # lead time in days (rounded)
H = 10  # maximum horizon (longest lead time)
XMAS = lambda d: ((d.month == 12) & (d.day >= 2)) | ((d.month == 1) & (d.day <= 5))   # noqa: E731
POSTXMAS = lambda d: ((d.month == 1) & (d.day >= 6)) | (d.month == 2) | ((d.month == 3) & (d.day == 1))  # noqa: E731
BANDS = [(1, 14), (15, 24), (25, 100)]  # discount bands (%)
REFIT = 7        # re-estimate the regression every 7 days
RECLASS = 28     # re-classify ABC/XYZ every 28 days
CLASS_WINDOW = 365  # classification looks at the previous 365 days only
WARMUP = 56      # training rows start at history day 56
MIN_GROUP = 5    # groups with fewer items borrow the fit of their whole ABC class

# ---------------------------------------------------------------- data
ol = q("""select ol.sku_id, ol.order_date d, ol.qty_ordered_units y, s.zone, s.unit_price p
          from fact_order_line ol join dim_sku s using(sku_id)""")
ol["d"] = pd.to_datetime(ol.d)
days = pd.date_range(ol.d.min(), ol.d.max())
T = len(days)
t0 = int(np.searchsorted(days, pd.Timestamp(TEST_START)))
print(f"history: {days[0]:%Y-%m-%d} to {days[-1]:%Y-%m-%d} ({T} days); test starts on day {t0} ({T - t0} days)")
assert t0 >= CLASS_WINDOW, "not enough history before the test to classify"

Yfull = ol.pivot_table(index="sku_id", columns="d", values="y", aggfunc="sum", fill_value=0).reindex(columns=days, fill_value=0)
items = Yfull.index
meta = ol.drop_duplicates("sku_id").set_index("sku_id").reindex(items)
n = len(items)
price = meta.p.to_numpy(dtype=float)
zone = meta.zone
Lp = zone.map(LEAD).to_numpy()
Y = np.zeros((n, T + H))
Y[:, :T] = Yfull.to_numpy(dtype=float)
# check against the database: total demand
assert int(Y.sum()) == int(ol.y.sum()), (Y.sum(), ol.y.sum())
print(f"items: {n} | zones: {zone.value_counts().to_dict()} | total demand {int(ol.y.sum()):,} units (matches the database)")


def classify(t):
    """ABC (revenue ordered, cuts 80% / 95%) and XYZ (CV of daily demand) using ONLY days t-365 .. t-1."""
    w = Y[:, t - CLASS_WINDOW:t]
    rev = (w * price[:, None]).sum(axis=1)
    order = np.argsort(-rev, kind="stable")
    cum = np.cumsum(rev[order]) / rev.sum()
    prev = np.concatenate([[0.0], cum[:-1]])
    abc = np.empty(n, dtype="<U1")
    abc[order] = np.where(prev < 0.80, "A", np.where(prev < 0.95, "B", "C"))
    mean = w.mean(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        cv = np.where(mean > 0, w.std(axis=1, ddof=1) / mean, np.inf)
    xyz = np.where(cv < 0.5, "X", np.where(cv < 1, "Y", "Z"))
    return np.char.add(abc, xyz)


# Calendar features (do not depend on the item)
dd = pd.date_range(days[0], periods=T + H)
Xc = np.column_stack([(dd.dayofweek == k).astype(float) for k in range(7)] + [XMAS(dd).astype(float), POSTXMAS(dd).astype(float)])

# Promotions: discount per item-day and the day planning was told (inf = never communicated)
pr = q("select * from aux_promotion")
for c in ("start_date", "end_date", "communicated_to_planning_date"):
    pr[c] = pd.to_datetime(pr[c])
pos = {s: i for i, s in enumerate(items)}
disc = np.zeros((n, T + H))
cidx = np.full((n, T + H), np.inf)
for r in pr[pr.sku_id.isin(items)].itertuples():
    i = pos[r.sku_id]
    a = max(0, int((r.start_date - days[0]).days)); b = min(T + H - 1, int((r.end_date - days[0]).days))
    c = np.inf if pd.isna(r.communicated_to_planning_date) else int((r.communicated_to_planning_date - days[0]).days)
    sel = disc[i, a:b + 1] < r.discount_pct  # on overlap, the larger discount wins
    disc[i, a:b + 1] = np.where(sel, r.discount_pct, disc[i, a:b + 1])
    cidx[i, a:b + 1] = np.where(sel, c, cidx[i, a:b + 1])
n_prom = len(pr); n_comm = int(pr.communicated_to_planning_date.notna().sum())
print(f"promotions: {n_prom} (communicated to planning: {n_comm} = {n_comm / n_prom:.0%})")

# What the planner knows about PAST days, by regime:
#   K ("known"): a promotion day counts only if planning was told by that day
#   F ("full"):  every promotion counts (scenario B assumes a one-month notice for all)
dayidx = np.arange(T + H)[None, :]
DISC_TRAIN = {"K": np.where(cidx <= dayidx, disc, 0.0), "F": disc}


def bands(D):
    return [((D >= lo) & (D <= hi)).astype(float) for lo, hi in BANDS]


BK_TRAIN = {R: bands(D) for R, D in DISC_TRAIN.items()}
BK_ALL = bands(disc)  # real promotions on future days, masked later by what is known

# Item levels (for the regression)
S = np.concatenate([np.zeros((n, 1)), np.cumsum(Y, axis=1)], axis=1)  # S[:, s] = sum of days before s


def level_all():
    with np.errstate(divide="ignore", invalid="ignore"):
        L1 = S[:, :T] / np.arange(T)[None, :]
        L2 = np.full((n, T), np.nan)
        L2[:, 28:] = (S[:, 28:T] - S[:, :T - 28]) / 28.0
    return L1, L2


def level_window(W, no_promo, D):
    """Mean of the last W days; if no_promo, days with a (known) promotion are left out of the mean."""
    base = (D == 0).astype(float) if no_promo else np.ones_like(D)
    SY = np.concatenate([np.zeros((n, 1)), np.cumsum(Y * base, axis=1)], axis=1)
    SN = np.concatenate([np.zeros((n, 1)), np.cumsum(base, axis=1)], axis=1)
    L = np.full((n, T), np.nan)
    num = SY[:, W:T] - SY[:, :T - W]
    den = SN[:, W:T] - SN[:, :T - W]
    with np.errstate(divide="ignore", invalid="ignore"):
        L[:, W:] = np.where(den > 0, num / den, np.nan)
    simple = (S[:, W:T] - S[:, :T - W]) / W  # whole window on promotion: plain mean
    L[:, W:] = np.where(np.isfinite(L[:, W:]), L[:, W:], simple)
    return L


L1, L2 = level_all()
DESC = {"v1": "level = all history", "v2": "level = last 28 days"}
NIV = {}
for R in ("K", "F"):
    NIV[("v1", R)] = L1
    NIV[("v2", R)] = L2
for W in (90, 180):
    for np_ in (True, False):
        k = f"v{W}{'s' if np_ else 'c'}"
        DESC[k] = f"level = last {W} days, {'without' if np_ else 'with'} promotion days"
        for R in ("K", "F"):
            NIV[(k, R)] = level_window(W, np_, DISC_TRAIN[R])
VARIANTS = sys.argv[1].split(",") if len(sys.argv) > 1 else ["v1", "v90s", "v180s"]


def fit(v, R, members, t):
    """Estimate the effects (weekday, Christmas, post-Christmas, 3 promotion bands) with history up to t-1."""
    s = np.arange(WARMUP, t)
    lvl = NIV[(v, R)][members][:, s]
    ratio = Y[members][:, s] / lvl
    X = np.concatenate([np.broadcast_to(Xc[s][None], (len(members), len(s), Xc.shape[1])),
                        np.stack([b[members][:, s] for b in BK_TRAIN[R]], axis=-1)], axis=-1)
    ok = np.isfinite(ratio) & (lvl > 0)
    beta, *_ = np.linalg.lstsq(X[ok], ratio[ok], rcond=None)
    return beta


# ---------------------------------------------------------------- methods
def f_mm(t, N):
    """Mean of the same weekday over the last N weeks (N=1 is the naive method)."""
    F = np.zeros((n, H))
    for j in range(H):
        base = 7 * int(np.ceil((j + 1) / 7))
        idx = t + j - (base + 7 * np.arange(N))
        idx = idx[idx >= 0]
        F[:, j] = Y[:, idx].mean(axis=1)
    return F


def f_ses(t, alpha):
    """Exponential smoothing of the level (weekday effect removed) x weekday index."""
    ini = max(0, t - 364)
    dow = dd.dayofweek.to_numpy()
    mean = Y[:, ini:t].mean(axis=1)
    sidx = np.ones((n, 7))
    for k in range(7):
        cols = np.where(dow[ini:t] == k)[0] + ini
        with np.errstate(divide="ignore", invalid="ignore"):
            sidx[:, k] = np.where(mean > 0, Y[:, cols].mean(axis=1) / mean, 1.0)
    sidx = np.where(sidx > 0.05, sidx, 0.05)
    w = max(0, t - 120)
    ds = Y[:, w:t] / sidx[:, dow[w:t]]
    lv = ds[:, :14].mean(axis=1)
    for c in range(ds.shape[1]):
        lv = alpha * ds[:, c] + (1 - alpha) * lv
    return lv[:, None] * sidx[:, dow[t:t + H]]


def f_reg(t, v, scen, betas, gidx):
    R = "F" if scen == "B" else "K"
    F = np.zeros((n, H))
    fut = np.arange(t, t + H)
    for g, gi in gidx.items():
        b = betas[(R, v, g)]
        base = Xc[fut] @ b[:Xc.shape[1]]
        prom = np.zeros((len(gi), H))
        for k in range(len(BK_ALL)):
            if scen == "A":
                known = cidx[gi][:, fut] <= t
            elif scen == "B":
                known = np.ones((len(gi), H), bool)
            else:
                known = np.zeros((len(gi), H), bool)
            prom += b[Xc.shape[1] + k] * BK_ALL[k][gi][:, fut] * known
        F[gi] = NIV[(v, R)][gi, t][:, None] * np.clip(base[None, :] + prom, 0, None)
    return F


def f_croston(t, alpha=0.1, window=365):
    """Croston (SBA variant): forecasts the size of a sale (z) and the gap between sales (p) separately.
    Daily forecast = z/p, equal for every day of the lead time (no weekday effect)."""
    w = max(0, t - window)
    Yw = Y[:, w:t]
    nz = (Yw > 0).sum(axis=1)
    z = np.where(nz > 0, Yw.sum(axis=1) / np.maximum(nz, 1), 0.0)
    p = np.where(nz > 0, Yw.shape[1] / np.maximum(nz, 1), 1.0)
    qq = np.ones(n)
    for c in range(Yw.shape[1]):
        v = Yw[:, c]
        sold = v > 0
        z = np.where(sold, alpha * v + (1 - alpha) * z, z)
        p = np.where(sold, alpha * qq + (1 - alpha) * p, p)
        qq = np.where(sold, 1.0, qq + 1.0)
    rate = np.where(nz > 0, (1 - alpha / 2) * z / p, 0.0)
    return np.repeat(rate[:, None], H, axis=1)


SCEN = {"C": "promotions never communicated", "A": "promotions as today (14 days notice, only part communicated)", "B": "all promotions known (1-month notice)"}
methods = {"1. Naive (same weekday last week)": lambda t, bt, gx: f_mm(t, 1),
           "2. Moving average 4 weeks": lambda t, bt, gx: f_mm(t, 4),
           "2. Moving average 52 weeks": lambda t, bt, gx: f_mm(t, 52),
           "5. Croston SBA (intermittent sales)": lambda t, bt, gx: f_croston(t)}
for al in (0.05, 0.10, 0.20):
    methods[f"3. Exp. smoothing + weekday (alpha={al:.2f})"] = (lambda a: (lambda t, bt, gx: f_ses(t, a)))(al)
for v in VARIANTS:
    for sc in ("C", "A", "B"):
        methods[f"4. Regression {v} ({DESC[v]}); {SCEN[sc]}"] = (lambda vv, ss: (lambda t, bt, gx: f_reg(t, vv, ss, bt, gx)))(v, sc)

# ---------------------------------------------------------------- walk-through-time test
FIELDS = ("num", "den", "bias", "num1", "den1", "bias1")
acc_item = {m: {k: np.zeros(n) for k in FIELDS} for m in methods}   # per item, all origins
acc_grp = {m: {} for m in methods}                                   # per group at the origin
members_sum = {}                                                     # group -> sum of item counts
betas, lab, lab0, lab_hist, n_orig, n_origins_grp = {}, None, None, [], 0, {}
for t in range(t0, T):
    if (t - t0) % RECLASS == 0:
        lab = classify(t)
        if lab0 is None:
            lab0 = lab.copy()
        lab_hist.append(lab.copy())
    gidx = {g: np.where(lab == g)[0] for g in sorted(set(lab))}
    if (t - t0) % REFIT == 0 or (t - t0) % RECLASS == 0:
        for R in ("K", "F"):
            for v in VARIANTS:
                for g, gi in gidx.items():
                    mem = gi if len(gi) >= MIN_GROUP else np.where(np.char.startswith(lab, g[0]))[0]
                    betas[(R, v, g)] = fit(v, R, mem, t)
    jmask = np.arange(H)[None, :] < Lp[:, None]
    valid = (t + Lp - 1) <= (T - 1)          # the whole lead time fits inside the data
    A = (Y[:, t:t + H] * jmask).sum(axis=1)
    if valid.any():
        n_orig += 1
        for g, gi in gidx.items():
            members_sum[g] = members_sum.get(g, 0) + len(gi)
            n_origins_grp[g] = n_origins_grp.get(g, 0) + 1
    for m, fn in methods.items():
        F = fn(t, betas, gidx)
        Fs = (F * jmask).sum(axis=1)
        a = acc_item[m]
        e = np.where(valid, Fs - A, 0.0)
        a["num"] += np.abs(e); a["den"] += np.where(valid, A, 0); a["bias"] += e
        a["num1"] += np.abs(F[:, 0] - Y[:, t]); a["den1"] += Y[:, t]; a["bias1"] += F[:, 0] - Y[:, t]
        for g, gi in gidx.items():
            s = acc_grp[m].setdefault(g, np.zeros(6))
            s += [np.abs(e[gi]).sum(), np.where(valid, A, 0)[gi].sum(), e[gi].sum(),
                  np.abs(F[gi, 0] - Y[gi, t]).sum(), Y[gi, t].sum(), (F[gi, 0] - Y[gi, t]).sum()]
print(f"origins tested: {T - t0} days ({n_orig} with a complete lead time)")

# ---------------------------------------------------------------- class migration
first, last = lab_hist[0], lab_hist[-1]
changes = np.sum([(lab_hist[i] != lab_hist[i + 1]).sum() for i in range(len(lab_hist) - 1)])
print(f"classification refreshed {len(lab_hist)} times; {int((first != last).sum())} of {n} items end in a "
      f"different group than they started; {int(changes)} group changes in total")
print("group sizes at the first origin:", pd.Series(first).value_counts().sort_index().to_dict())
print("group sizes at the last refresh:", pd.Series(last).value_counts().sort_index().to_dict())

# ---------------------------------------------------------------- summary
rows = []
all_groups = sorted(members_sum)
levels = [("All items", all_groups)] + [(f"Class {c}", [g for g in all_groups if g[0] == c]) for c in "ABC"] + [(g, [g]) for g in all_groups]
for m in methods:
    for name, gl in levels:
        tot = sum((acc_grp[m][g] for g in gl if g in acc_grp[m]), np.zeros(6))
        avg_items = sum(members_sum[g] / n_origins_grp[g] for g in gl)
        if tot[1] == 0 or tot[4] == 0:
            continue
        sel = np.isin(lab0, [g for g in gl]) if name not in ("All items",) and not name.startswith("Class") else np.ones(n, bool)
        if name.startswith("Class"):
            sel = np.char.startswith(lab0, name[-1])
        den = acc_item[m]["den"][sel]
        per_item = np.where(den > 0, acc_item[m]["num"][sel] / np.where(den > 0, den, 1), np.nan)
        rows.append({"group": name, "avg_items": round(avg_items, 1), "method": m,
                     "lead_time_error_%": 100 * tot[0] / tot[1], "lead_time_bias_%": 100 * tot[2] / tot[1],
                     "one_day_error_%": 100 * tot[3] / tot[4], "one_day_bias_%": 100 * tot[5] / tot[4],
                     "item_median_error_%": 100 * np.nanmedian(per_item), "item_p90_error_%": 100 * np.nanpercentile(per_item, 90)})
res = pd.DataFrame(rows)
save(res.round(2), "04f_forecast_summary")

# Check: items delisted before the test year (no sales at all in the test year) still get a forecast here,
# because the past-only rules cannot know they will stop. How much do they add to the error?
dead = Y[:, t0:T].sum(axis=1) == 0
print(f"\nitems with zero sales in the whole test year (delisted before it): {int(dead.sum())}")
for m in methods:
    if m.startswith(("2. Moving average 52", "4. Regression v1 ", "4. Regression v180s")) and ("promotions as today" in m or m.startswith("2.")):
        a = acc_item[m]
        e_all = 100 * a["num"].sum() / a["den"].sum()
        e_live = 100 * a["num"][~dead].sum() / a["den"][~dead].sum()
        print(f"  {m[:75]:75s} all items {e_all:5.1f}%  without the delisted {e_live:5.1f}%")
log(NB, f"item forecast without look-ahead: {n} items, test {TEST_START} to {days[-1]:%Y-%m-%d}, daily origin, regression re-estimated every {REFIT} days; "
        f"demand = quantity ordered; ABC/XYZ recomputed every {RECLASS} days from the previous {CLASS_WINDOW} days only; "
        f"promotions seen only if communicated to planning by that day (scenario B: all); no method chosen on the test year (variants shown side by side); "
        f"lead time {LEAD}; check: total demand equals the database")
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 95)
for name, _ in levels:
    x = res[res.group == name].set_index("method")[["lead_time_error_%", "lead_time_bias_%", "one_day_error_%", "item_median_error_%"]]
    if len(x):
        print(f"\n=== {name} ===")
        print(x.round(1).to_string())
