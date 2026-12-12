"""
SmogCast - external validation against ground stations.

The forecast is trained on CAMS reanalysis. This module checks whether that
reanalysis actually agrees with what monitors on the ground measured in Lahore,
which is the question a reviewer should ask first.

Stations (OpenAQ v3)
--------------------
* US Diplomatic Post, Lahore  - reference-grade BAM, continuous since 2024
* EPD network (University of Central Punjab, Samanabad) - low-cost, 2026 only

Method
------
1. Pull hourly PM2.5, cache the raw JSON.
2. Convert UTC -> Asia/Karachi, aggregate to local daily means (>= 18 valid hours).
3. Join to the CAMS daily series used by the model.
4. Report Pearson r, bias (station - CAMS), RMSE, and the regression slope,
   overall / by period / by season.

Run:  OPENAQ_KEY=... python src/validate_stations.py
Writes: data/processed/station_validation.csv, station_validation.json
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROC = ROOT / "data" / "processed"
API = "https://api.openaq.org/v3"
KEY = os.environ.get("OPENAQ_KEY", "")

START = "2024-01-01T00:00:00Z"
END = "2026-12-05T00:00:00Z"
SPLIT = pd.Timestamp("2026-01-01")
WINTER = [11, 12, 1, 2]

STATIONS = {
    # sensor_id: (label, kind, city)
    25135: ("US Diplomatic Post, Lahore", "reference (BAM)", "Lahore"),
    14671505: ("EPD: University of Central Punjab", "low-cost (EPD)", "Lahore"),
    14686631: ("EPD: Samanabad", "low-cost (EPD)", "Lahore"),
}


def fetch_sensor(sensor_id: int) -> pd.DataFrame:
    cache = RAW / f"openaq_{sensor_id}.json"
    if cache.exists():
        rows = json.loads(cache.read_text())
        print(f"  sensor {sensor_id}: {len(rows)} rows (cached)")
        return pd.DataFrame(rows)

    if not KEY:
        raise SystemExit("OPENAQ_KEY is not set")

    # one window per year: keeps pagination shallow and respects API limits
    windows = [
        ("2024-01-01T00:00:00Z", "2024-12-31T23:59:59Z"),
        ("2025-01-01T00:00:00Z", "2025-12-31T23:59:59Z"),
        ("2026-01-01T00:00:00Z", END),
    ]
    rows: list = []
    for w_from, w_to in windows:
        page = 1
        while True:
            r = requests.get(
                f"{API}/sensors/{sensor_id}/measurements",
                headers={"X-API-Key": KEY},
                params={"datetime_from": w_from, "datetime_to": w_to,
                        "limit": 1000, "page": page},
                timeout=60,
            )
            if r.status_code != 200:
                print(f"  sensor {sensor_id} {w_from[:4]} page {page}: "
                      f"HTTP {r.status_code}", file=sys.stderr)
                break
            results = r.json().get("results", [])
            rows.extend(results)
            print(f"  sensor {sensor_id} {w_from[:4]} page {page}: +{len(results)} "
                  f"(total {len(rows)})")
            if len(results) < 1000 or page >= 12:
                break
            page += 1
            time.sleep(0.3)

    cache.write_text(json.dumps(rows))
    return pd.DataFrame(rows)


def to_daily(rows: pd.DataFrame) -> pd.Series:
    if rows.empty:
        return pd.Series(dtype=float)
    t = pd.to_datetime(rows["period"].apply(lambda p: p["datetimeFrom"]["utc"]),
                       utc=True).dt.tz_convert("Asia/Karachi")
    s = pd.Series(rows["value"].astype(float).values, index=t)
    s = s[s >= 0].sort_index()
    daily = s.groupby(s.index.floor("D")).agg(["mean", "count"])
    daily = daily[daily["count"] >= 18]          # need most of the day
    return daily["mean"]


def stats(x: np.ndarray, y: np.ndarray) -> dict:
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 10:
        return {"n": int(len(x))}
    slope, intercept = np.polyfit(x, y, 1)
    return {
        "n": int(len(x)),
        "pearson_r": round(float(np.corrcoef(x, y)[0, 1]), 3),
        "bias_station_minus_cams": round(float(np.mean(y - x)), 1),
        "rmse": round(float(np.sqrt(np.mean((y - x) ** 2))), 1),
        "slope_station_on_cams": round(float(slope), 3),
        "intercept": round(float(intercept), 1),
        "mean_cams": round(float(np.mean(x)), 1),
        "mean_station": round(float(np.mean(y)), 1),
    }


def main() -> None:
    cams = pd.read_csv(PROC / "dataset.csv", parse_dates=["date"])
    cams = cams[cams["city"] == "Lahore"][["date", "pm2_5"]].rename(
        columns={"pm2_5": "cams_pm25"})

    out, summary = [], {"method": "OpenAQ v3 hourly PM2.5 -> local daily means",
                        "stations": {}}

    for sid, (label, kind, city) in STATIONS.items():
        print(f"[station] {sid} {label}")
        daily = to_daily(fetch_sensor(sid))
        if daily.empty:
            print("  no usable daily data")
            continue
        d = daily.rename("station_pm25").reset_index()
        d.columns = ["date", "station_pm25"]
        d["date"] = pd.to_datetime(d["date"]).dt.tz_localize(None)
        m = d.merge(cams, on="date", how="inner")

        entry = {
            "label": label, "kind": kind, "city": city, "sensor_id": sid,
            "first_day": str(m["date"].min().date()),
            "last_day": str(m["date"].max().date()),
            "all": stats(m["cams_pm25"].values, m["station_pm25"].values),
            "train_period": stats(
                m.loc[m["date"] < SPLIT, "cams_pm25"].values,
                m.loc[m["date"] < SPLIT, "station_pm25"].values),
            "test_2026": stats(
                m.loc[m["date"] >= SPLIT, "cams_pm25"].values,
                m.loc[m["date"] >= SPLIT, "station_pm25"].values),
            "winter": stats(
                m.loc[m["date"].dt.month.isin(WINTER), "cams_pm25"].values,
                m.loc[m["date"].dt.month.isin(WINTER), "station_pm25"].values),
        }
        summary["stations"][str(sid)] = entry

        m["sensor_id"] = sid
        m["station"] = label
        out.append(m)

        a = entry["all"]
        print(f"  days={a['n']} r={a.get('pearson_r')} bias={a.get('bias_station_minus_cams')} "
              f"rmse={a.get('rmse')} slope={a.get('slope_station_on_cams')}")
        w = entry["winter"]
        print(f"  winter: r={w.get('pearson_r')} bias={w.get('bias_station_minus_cams')}")

    if out:
        pd.concat(out, ignore_index=True).to_csv(
            PROC / "station_validation.csv", index=False)
    (ROOT / "station_validation.json").write_text(json.dumps(summary, indent=2))
    print("\nwrote data/processed/station_validation.csv, station_validation.json")


if __name__ == "__main__":
    main()
