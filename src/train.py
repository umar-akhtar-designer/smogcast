"""
SmogCast - forecast model training and honest evaluation.

Protocol
--------
* Train on everything before 2026-01-01, test on 2026 (unseen year).
* Two horizons: next day (h=1) and day after (h=2).
* Baselines and models share the same features and split:
    - persistence : tomorrow = today            (the real operational baseline)
    - climatology : train mean for that month
    - ridge       : linear, imputed + scaled
    - hist_gbm    : gradient-boosted trees
    - gbm_log     : same, trained on log1p(PM2.5) - handles smog's skew
    - blend       : 0.5 * ridge + 0.5 * gbm_log
* Metrics beyond RMSE, because RMSE alone hides what an operator cares about:
    - winter-only RMSE (the smog season)
    - RMSE on high-pollution days only (actual >= 150 ug/m3)
    - episode detection quality: PR-AUC / ROC-AUC for "tomorrow >= 150"
* Walk-forward backtest: retrain at each test month and forecast that month.

Run:  python src/train.py
"""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import (
    average_precision_score, mean_absolute_error, mean_squared_error,
    r2_score, roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
MODELS = ROOT / "models"

SPLIT = pd.Timestamp("2026-01-01")
WINTER_MONTHS = [11, 12, 1, 2]
EPISODE = 150.0                 # ug/m3 daily mean: "very unhealthy" smog day
DROP = {"date", "city", "y_h1", "y_h2"}

ORDER = [
    "persistence", "climatology", "ridge", "hist_gbm", "gbm_log",
    "gbm_delta", "gbm_ratio", "blend", "stack",
]
BASE = ["persistence", "ridge", "gbm_log", "gbm_delta", "gbm_ratio"]


def feature_cols(df: pd.DataFrame) -> list[str]:
    feats = [c for c in df.columns if c not in DROP]
    # drop anything the archive returned empty or constant
    return [c for c in feats if df[c].notna().any() and df[c].nunique() > 1]


def score(y: np.ndarray, p: np.ndarray) -> dict:
    base = {
        "rmse": float(np.sqrt(mean_squared_error(y, p))),
        "mae": float(mean_absolute_error(y, p)),
        "r2": float(r2_score(y, p)),
        "n": int(len(y)),
    }
    if (y >= EPISODE).any() and (y < EPISODE).any():
        binary = (y >= EPISODE).astype(int)
        base["pr_auc"] = float(average_precision_score(binary, p))
        base["roc_auc"] = float(roc_auc_score(binary, p))
        base["episode_rate"] = float(binary.mean())
    return base


def hgb() -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(
        max_iter=600, learning_rate=0.04, max_leaf_nodes=31,
        min_samples_leaf=20, l2_regularization=1.0,
        early_stopping=True, validation_fraction=0.1, random_state=42,
    )


def ridge() -> Pipeline:
    return Pipeline([
        ("impute", SimpleImputer(strategy="median")),
        ("scale", StandardScaler()),
        ("model", Ridge(alpha=1.0)),
    ])


def fit_all(Xtr: pd.DataFrame, ytr: np.ndarray, Xte: pd.DataFrame) -> dict[str, np.ndarray]:
    preds: dict[str, np.ndarray] = {}
    today_tr = Xtr["pm2_5"].values
    today_te = Xte["pm2_5"].values

    r = ridge()
    r.fit(Xtr, ytr)
    preds["ridge"] = r.predict(Xte)

    g = hgb()
    g.fit(Xtr, ytr)
    preds["hist_gbm"] = g.predict(Xte)

    gl = hgb()
    gl.fit(Xtr, np.log1p(ytr))
    preds["gbm_log"] = np.expm1(gl.predict(Xte))

    # residual learning: predict the CHANGE from today, not the level.
    # Keeps persistence's implicit skill and fights regression-to-the-mean.
    gd = hgb()
    gd.fit(Xtr, ytr - today_tr)
    preds["gbm_delta"] = today_te + gd.predict(Xte)

    # multiplicative: PM2.5 is roughly log-normal, ratios stay near 1
    gr = hgb()
    gr.fit(Xtr, ytr / np.clip(today_tr, 1.0, None))
    preds["gbm_ratio"] = today_te * np.clip(gr.predict(Xte), 0.2, 5.0)

    preds["blend"] = (
        0.4 * preds["ridge"] + 0.3 * preds["gbm_log"] + 0.3 * preds["gbm_delta"]
    )

    # uncertainty band: 10th / 90th percentile, conformalised so that the
    # nominal 80% coverage is actually achieved out of sample.
    n_cal = max(60, int(0.2 * len(Xtr)))
    Xq, yq = Xtr.iloc[:-n_cal], ytr[:-n_cal]
    Xc, yc = Xtr.iloc[-n_cal:], ytr[-n_cal:]

    def qfit(q: float) -> HistGradientBoostingRegressor:
        mq = HistGradientBoostingRegressor(
            loss="quantile", quantile=q, max_iter=400, learning_rate=0.05,
            max_leaf_nodes=31, min_samples_leaf=20, random_state=42,
        )
        mq.fit(Xq, yq)
        return mq

    lo_model, hi_model = qfit(0.1), qfit(0.9)
    lo_cal, hi_cal = lo_model.predict(Xc), hi_model.predict(Xc)
    # split-conformal width: the 80th percentile of band exceedance
    width = float(np.quantile(np.maximum(lo_cal - yc, yc - hi_cal), 0.8))

    lo_te = lo_model.predict(Xte) - width
    hi_te = hi_model.predict(Xte) + width
    preds["q10"] = np.minimum(lo_te, preds["blend"])
    preds["q90"] = np.maximum(hi_te, preds["blend"])
    preds["_conformal_width"] = np.full(len(Xte), width)

    return preds


def stack_predictions(train: pd.DataFrame, test: pd.DataFrame,
                      feats: list[str], target: str):
    """Time-ordered out-of-fold stacking so the level-2 weights are honest."""
    train = train.sort_values("date").reset_index(drop=True)
    folds = np.array_split(np.arange(len(train)), 5)

    oof = {n: np.full(len(train), np.nan) for n in BASE}
    for k in range(1, len(folds)):
        tr = train.iloc[np.concatenate(folds[:k])]
        te = train.iloc[folds[k]]
        p = fit_all(tr[feats], tr[target].values, te[feats])
        p["persistence"] = te["pm2_5"].values
        for n in BASE:
            oof[n][folds[k]] = p[n]

    ok = np.isfinite(oof[BASE[0]])
    meta = LinearRegression(positive=True).fit(
        np.column_stack([oof[n][ok] for n in BASE]),
        train[target].values[ok],
    )

    p_test = fit_all(train[feats], train[target].values, test[feats])
    p_test["persistence"] = test["pm2_5"].values
    stack = meta.predict(np.column_stack([p_test[n] for n in BASE]))
    return stack, meta, oof, ok


def evaluate_split(df: pd.DataFrame, target: str):
    feats = feature_cols(df)
    d = df.dropna(subset=[target, "pm2_5", "pm25_lag7"]).copy()

    train = d[d["date"] < SPLIT]
    test = d[d["date"] >= SPLIT].copy()
    if train.empty or test.empty:
        raise RuntimeError("split produced an empty side - check the dates")

    ytr, yte = train[target].values, test[target].values
    preds = {
        "persistence": test["pm2_5"].values,
        "climatology": test["month"].map(
            train.groupby("month")[target].mean()
        ).fillna(train[target].mean()).values,
    }
    base_preds = fit_all(train[feats], ytr, test[feats])
    width = float(base_preds.pop("_conformal_width")[0])
    preds.update(base_preds)

    stack, meta, _, _ = stack_predictions(train, test, feats, target)
    preds["stack"] = stack

    winter = test["date"].dt.month.isin(WINTER_MONTHS).values
    high = yte >= EPISODE

    result: dict = {}
    for name in ORDER:
        p = preds[name]
        m = score(yte, p)
        m["winter"] = score(yte[winter], p[winter])
        m["high_pollution"] = score(yte[high], p[high]) if high.sum() > 5 else None
        result[name] = m

    base = result["persistence"]["rmse"]
    base_w = result["persistence"]["winter"]["rmse"]
    base_h = result["persistence"]["high_pollution"]["rmse"]
    for name in ORDER:
        m = result[name]
        m["improvement_vs_persistence_pct"] = 100.0 * (base - m["rmse"]) / base
        m["winter"]["improvement_vs_persistence_pct"] = (
            100.0 * (base_w - m["winter"]["rmse"]) / base_w
        )
        if m["high_pollution"]:
            m["high_pollution"]["improvement_vs_persistence_pct"] = (
                100.0 * (base_h - m["high_pollution"]["rmse"]) / base_h
            )

    out = test[["date", "city", "month", "pm2_5", target]].copy()
    out.rename(columns={target: "actual"}, inplace=True)
    for name in ORDER:
        out[f"pred_{name}"] = preds[name]
    out["q10"] = preds["q10"]
    out["q90"] = preds["q90"]
    result["conformal_width_ugm3"] = round(width, 2)
    result["band_coverage"] = float(
        np.mean((yte >= preds["q10"]) & (yte <= preds["q90"]))
    )
    return result, out, feats, dict(zip(BASE, meta.coef_.round(3).tolist()))


def walk_forward(df: pd.DataFrame, target: str, feats: list[str]) -> dict:
    d = df.dropna(subset=[target, "pm2_5", "pm25_lag7"]).copy()
    test_all = d[d["date"] >= SPLIT]

    actual, pred, pers, is_winter = [], [], [], []
    for month, chunk in test_all.groupby(test_all["date"].dt.to_period("M")):
        train = d[d["date"] < month.start_time]
        if train.empty or chunk.empty:
            continue
        g = hgb()
        g.fit(train[feats], train[target].values)
        pred.append(g.predict(chunk[feats]))
        actual.append(chunk[target].values)
        pers.append(chunk["pm2_5"].values)
        is_winter.append(chunk["date"].dt.month.isin(WINTER_MONTHS).values)

    y, p0 = np.concatenate(actual), np.concatenate(pers)
    p = np.concatenate(pred)
    w = np.concatenate(is_winter)
    out = {"n_months": len(pred), **score(y, p)}
    out["winter"] = score(y[w], p[w])

    # persistence reference on the same rows, so the winter delta is honest
    base = np.sqrt(np.mean((y[w] - p0[w]) ** 2))
    out["winter"]["improvement_vs_persistence_pct"] = (
        100.0 * (base - out["winter"]["rmse"]) / base
    )
    return out


def main() -> None:
    MODELS.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(PROC / "dataset.csv", parse_dates=["date"])
    cities = sorted(df["city"].unique().tolist())
    # city fixed effects: Lahore and Multan have different baselines
    for c in cities:
        df[f"city_{c}"] = (df["city"] == c).astype(int)

    report: dict = {
        "split": {"train_end": "2025-12-31", "test_start": "2026-01-01"},
        "cities": cities,
        "period": {"start": str(df["date"].min().date()),
                   "end": str(df["date"].max().date())},
        "episode_threshold": EPISODE,
        "horizons": {},
    }

    for h, target in (("h1", "y_h1"), ("h2", "y_h2")):
        res, preds, feats, weights = evaluate_split(df, target)
        res["walk_forward_hist_gbm"] = walk_forward(df, target, feats)
        res["stack_weights"] = weights
        report["horizons"][h] = res

        if h == "h1":
            preds.to_csv(PROC / "predictions.csv", index=False)

        # production model: trained on all pre-2026 data
        d = df.dropna(subset=[target, "pm2_5", "pm25_lag7"])
        tr = d[d["date"] < SPLIT]
        prod = hgb()
        prod.fit(tr[feats], tr[target].values)
        joblib.dump({"model": prod, "features": feats},
                    MODELS / f"hist_gbm_{h}.joblib")

        print(f"\n=== horizon {h} (test = 2026, unseen) ===")
        for name in ORDER:
            m = res[name]
            hp = m["high_pollution"]["rmse"] if m["high_pollution"] else float("nan")
            print(f"  {name:12s} RMSE {m['rmse']:6.1f} | winter {m['winter']['rmse']:6.1f} "
                  f"({m['winter']['improvement_vs_persistence_pct']:+5.1f}%) | "
                  f"high-PM {hp:6.1f} | PR-AUC {m.get('pr_auc', float('nan')):.2f}")
        wf = res["walk_forward_hist_gbm"]
        print(f"  walk-forward ({wf['n_months']} months): RMSE {wf['rmse']:.1f} "
              f"| winter {wf['winter']['rmse']:.1f} "
              f"({wf['winter']['improvement_vs_persistence_pct']:+.1f}%) "
              f"| PR-AUC {wf.get('pr_auc', float('nan')):.2f}")

    (ROOT / "metrics.json").write_text(json.dumps(report, indent=2))
    print("\nwrote metrics.json, models/, data/processed/predictions.csv")


if __name__ == "__main__":
    main()
