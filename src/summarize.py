"""
SmogCast - one place to read every number quoted in the report.

Run: python src/summarize.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
EPISODE = 150.0


def main() -> None:
    m = json.loads((ROOT / "metrics.json").read_text())
    a = json.loads((ROOT / "attribution_summary.json").read_text())
    d = pd.read_csv(PROC / "predictions.csv", parse_dates=["date"])

    print("=" * 68)
    print("DATASET")
    print("=" * 68)
    print(f"period            : {m['period']['start']} .. {m['period']['end']}")
    print(f"cities            : {', '.join(m['cities'])}")
    print(f"rows (city-days)  : {len(pd.read_csv(PROC / 'daily_raw.csv'))}")
    print(f"test year         : 2026 (never seen in training)")

    print("\n" + "=" * 68)
    print("FORECAST SKILL, 2026")
    print("=" * 68)
    for h, label in (("h1", "next day (+24h)"), ("h2", "day after (+48h)")):
        hz = m["horizons"][h]
        p = hz["persistence"]
        b = hz["blend"]
        s = hz["stack"]
        print(f"\n{label}")
        print(f"  persistence RMSE {p['rmse']:6.2f}  R2 {p['r2']:.3f}")
        print(f"  blend       RMSE {b['rmse']:6.2f}  R2 {b['r2']:.3f}  "
              f"({b['improvement_vs_persistence_pct']:+.1f}% vs persistence)")
        print(f"  stack       RMSE {s['rmse']:6.2f}  R2 {s['r2']:.3f}  "
              f"({s['improvement_vs_persistence_pct']:+.1f}%)")
        print(f"  winter      RMSE {b['winter']['rmse']:6.2f}  "
              f"({b['winter']['improvement_vs_persistence_pct']:+.1f}% vs "
              f"persistence {p['winter']['rmse']:.2f})")
        wf = hz["walk_forward_hist_gbm"]
        print(f"  walk-forward RMSE {wf['rmse']:.2f} over {wf['n_months']} months "
              f"(winter {wf['winter']['improvement_vs_persistence_pct']:+.1f}%)")
        print(f"  band width  +/- {hz['conformal_width_ugm3']:.1f} ug/m3  "
              f"coverage {100*hz['band_coverage']:.0f}%")

    print("\n" + "=" * 68)
    print("ALERT LAYER (upper band, 2026)")
    print("=" * 68)
    y, q90, q10 = d["actual"].values, d["q90"].values, d["q10"].values
    bad = y >= EPISODE
    good = ~bad
    print(f"episode city-days        : {bad.sum()} / {len(y)} ({100*bad.mean():.1f}%)")
    print(f"episodes caught by q90    : {100*np.mean(q90[bad] >= EPISODE):.1f}%")
    print(f"clean days flagged        : {100*np.mean(q90[good] >= EPISODE):.1f}%")
    print(f"mean bias on episode days : {np.mean(d['pred_blend'][bad] - y[bad]):+.1f} ug/m3")
    print(f"mean bias on clean days   : {np.mean(d['pred_blend'][good] - y[good]):+.1f} ug/m3")
    print(f"band coverage overall     : {100*np.mean((y >= q10) & (y <= q90)):.1f}%")

    print("\n" + "=" * 68)
    print("EPISODE TYPING, 2026 DAYS >= 150")
    print("=" * 68)
    for k, v in a["episode_types_2026_days_pm25_ge_150_share_pct"].items():
        print(f"  {k:20s} {v:5.1f}%")

    print("\n" + "=" * 68)
    print("PER-CITY WINTER RMSE (blend, 2026)")
    print("=" * 68)
    d["winter"] = d["date"].dt.month.isin([11, 12, 1, 2])
    per = (d[d["winter"]].groupby("city")
           .apply(lambda g: np.sqrt(np.mean((g["pred_blend"] - g["actual"]) ** 2)),
                  include_groups=False)
           .round(2))
    print(per.to_string())

    sv_path = ROOT / "station_validation.json"
    if not sv_path.exists():
        return

    print("\n" + "=" * 68)
    print("EXTERNAL VALIDATION (ground monitors)")
    print("=" * 68)
    sv = json.loads(sv_path.read_text())
    for sid, e in sv["stations"].items():
        a, w = e["all"], e["winter"]
        print(f"{e['label']}  [{e['first_day']} .. {e['last_day']}]")
        print(f"  n={a['n']}  r={a['pearson_r']}  bias={a['bias_station_minus_cams']:+.1f}  "
              f"slope={a['slope_station_on_cams']}  winter bias={w['bias_station_minus_cams']:+.1f}")

    sfile = PROC / "station_validation.csv"
    if sfile.exists():
        st = pd.read_csv(sfile, parse_dates=["date"])
        ucp = st[st["sensor_id"] == 14671505][["date", "station_pm25"]]
        m = d[d["city"] == "Lahore"].merge(ucp, on="date")
        if len(m) > 30:
            print(f"\nforecast vs ground truth (EPD UCP, n={len(m)} days)")
            for col in ("pred_persistence", "pred_blend"):
                err = m[col] - m["station_pm25"]
                print(f"  {col:16s} RMSE {np.sqrt((err ** 2).mean()):6.1f}  "
                      f"bias {err.mean():+6.1f}  r={m[col].corr(m['station_pm25']):.3f}")
            hi = m["station_pm25"] >= EPISODE
            if hi.sum() > 5:
                print(f"  on the {hi.sum()} ground-truth episode days:")
                for col in ("pred_persistence", "pred_blend"):
                    err = (m[col] - m["station_pm25"])[hi]
                    print(f"    {col:16s} RMSE {np.sqrt((err ** 2).mean()):6.1f}  "
                          f"bias {err.mean():+6.1f}")


if __name__ == "__main__":
    main()
