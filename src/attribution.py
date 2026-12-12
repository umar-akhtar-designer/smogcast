"""
SmogCast - episode typing (diagnostics, not a full source apportionment).

Why not a percentage breakdown?
-------------------------------
A chemical mass balance (CMB) model needs a measured source-profile matrix
(K+, OC/EC, levoglucosan) and tracers that are not collinear. With the four
open CAMS tracers available here, CO / NO2 / SO2 correlate at r = 0.76-0.80
because they are all diluted by the same meteorology, so a 4-source NNLS fit
is not identifiable (we tried: traffic collapsed to a zero weight, and the
fitted shares flipped between neighbouring cities). Reporting those percentages
would be false precision.

What IS defensible
------------------
Ratios are invariant to dilution, so they carry composition information even on
a coarse grid. We use three diagnostics:

  dust_share    = dust / PM10                    -> crustal dust contribution
  biomass_index = (CO/NO2) / clean-season median -> incomplete combustion
                                                     (crop residue, solid fuel)
  industry_index= (SO2/NO2) / clean-season median-> industrial vs traffic

and one dispersion diagnostic:

  ventilation   = wind speed x boundary-layer height  (m2/s)

Together these answer the operational question "what kind of episode is this?"
- a dust event, a combustion/burning event, a stagnation-trapped event, or a
  mixed one - which is what an inspector or a school administrator needs.

Run:  python src/attribution.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
SPLIT = pd.Timestamp("2026-01-01")
CLEAN_MONTHS = [2, 3, 6, 7, 8, 9]      # low burning, good ventilation


def wind_dir(u: pd.Series, v: pd.Series) -> pd.Series:
    """Meteorological direction (degrees FROM which the wind blows)."""
    return (np.degrees(np.arctan2(-u, -v)) + 360.0) % 360.0


def classify(row: pd.Series, q25_vent: float) -> str:
    if row["dust_share"] >= 0.35:
        return "dust"
    if row["biomass_index"] >= 1.15:
        return "biomass_combustion"
    if row["ventilation"] <= q25_vent:
        return "stagnation"
    return "mixed"


def main() -> None:
    df = pd.read_csv(PROC / "dataset.csv", parse_dates=["date"])
    df["month"] = df["date"].dt.month

    clean = df[df["month"].isin(CLEAN_MONTHS)]
    base_co_no2 = clean.groupby("city").apply(
        lambda g: (g["carbon_monoxide"] / g["nitrogen_dioxide"]).median(),
        include_groups=False,
    )
    base_so2_no2 = clean.groupby("city").apply(
        lambda g: (g["sulphur_dioxide"] / g["nitrogen_dioxide"]).median(),
        include_groups=False,
    )

    df["co_no2"] = df["carbon_monoxide"] / df["nitrogen_dioxide"].clip(lower=1e-3)
    df["so2_no2"] = df["sulphur_dioxide"] / df["nitrogen_dioxide"].clip(lower=1e-3)
    df["biomass_index"] = df["co_no2"] / df["city"].map(base_co_no2)
    df["industry_index"] = df["so2_no2"] / df["city"].map(base_so2_no2)
    df["dust_share"] = (df["dust"] / df["pm10"].clip(lower=1e-3)).clip(0, 1)
    df["wind_dir"] = wind_dir(df["wind_u"], df["wind_v"])
    df["ventilation"] = (df["wind_speed_10m"] * df["boundary_layer_height"]).clip(lower=0)

    q25 = df.groupby("city")["ventilation"].quantile(0.25)
    df["episode_type"] = [
        classify(r, q25[r.city]) for _, r in df.iterrows()
    ]

    keep = ["date", "city", "pm2_5", "dust_share", "biomass_index",
            "industry_index", "ventilation", "wind_dir", "wind_speed_10m",
            "boundary_layer_height", "episode_type"]
    df[keep].to_csv(PROC / "attribution.csv", index=False)

    test = df[df["date"] >= SPLIT]
    counts = test["episode_type"].value_counts().to_dict()
    share = (test["episode_type"].value_counts(normalize=True) * 100).round(1)

    # type shares restricted to days that actually matter
    bad = test[test["pm2_5"] >= 150]
    bad_counts = bad["episode_type"].value_counts().to_dict()
    bad_share = (bad["episode_type"].value_counts(normalize=True) * 100).round(1)

    top = (
        test.sort_values("pm2_5", ascending=False)
        .head(10)[["date", "city", "pm2_5", "dust_share", "biomass_index",
                   "industry_index", "wind_speed_10m", "episode_type"]]
        .assign(
            date=lambda x: x["date"].dt.strftime("%Y-%m-%d"),
            dust_share=lambda x: (x["dust_share"] * 100).round(1),
            biomass_index=lambda x: x["biomass_index"].round(2),
            industry_index=lambda x: x["industry_index"].round(2),
            wind_speed_10m=lambda x: x["wind_speed_10m"].round(1),
        )
    )

    monthly = (
        test.assign(month=test["date"].dt.month)
        .groupby("month")["biomass_index"].median().round(2).to_dict()
    )

    summary = {
        "note": "diagnostic indicators, not a CMB source apportionment",
        "ratio_baselines_clean_months": {
            "months": CLEAN_MONTHS,
            "co_no2": {k: round(float(v), 2) for k, v in base_co_no2.items()},
            "so2_no2": {k: round(float(v), 2) for k, v in base_so2_no2.items()},
        },
        "episode_types_2026_all_days": counts,
        "episode_types_2026_share_pct": share.to_dict(),
        "episode_types_2026_days_pm25_ge_150": bad_counts,
        "episode_types_2026_days_pm25_ge_150_share_pct": bad_share.to_dict(),
        "top_10_episodes_2026": top.to_dict(orient="records"),
        "biomass_index_by_month_2026": {int(k): float(v) for k, v in monthly.items()},
    }
    (ROOT / "attribution_summary.json").write_text(json.dumps(summary, indent=2))

    print("episode types, all 2026 days:", counts)
    print("episode types, days >= 150 ug/m3:", bad_counts)
    print("\ntop 2026 episodes:")
    print(top.to_string(index=False))
    print("\nwrote attribution.csv, attribution_summary.json")


if __name__ == "__main__":
    main()
