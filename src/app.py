"""
SmogCast - demo API.

Serves the trained forecasts, the metrics and the episode summary so the
project can be inspected without a notebook.

Run:  .venv/bin/uvicorn src.app:app --reload --port 8000
Then: http://localhost:8000
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"

app = FastAPI(
    title="SmogCast",
    description="48-hour PM2.5 forecast and episode typing for central Punjab.",
    version="1.0.0",
)
app.mount("/figures", StaticFiles(directory=ROOT / "figures"), name="figures")

_cache: dict[str, object] = {}


def _predictions() -> pd.DataFrame:
    if "pred" not in _cache:
        _cache["pred"] = pd.read_csv(PROC / "predictions.csv", parse_dates=["date"])
    return _cache["pred"]  # type: ignore[return-value]


def _attribution() -> pd.DataFrame:
    if "attr" not in _cache:
        _cache["attr"] = pd.read_csv(PROC / "attribution.csv", parse_dates=["date"])
    return _cache["attr"]  # type: ignore[return-value]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "smogcast"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(ROOT / "index.html")


@app.get("/metrics")
def metrics() -> dict:
    return json.loads((ROOT / "metrics.json").read_text())


@app.get("/cities")
def cities() -> dict:
    return {"cities": sorted(_predictions()["city"].unique().tolist())}


@app.get("/forecast/{city}")
def forecast(city: str, days: int = 30) -> dict:
    d = _predictions()
    if city.lower() not in {c.lower() for c in d["city"].unique()}:
        raise HTTPException(404, f"unknown city: {city}")
    d = d[d["city"].str.lower() == city.lower()].sort_values("date").tail(days)

    rows = [
        {
            "date": r["date"].strftime("%Y-%m-%d"),
            "observed_pm25": round(float(r["actual"]), 1),
            "forecast_pm25": round(float(r["pred_blend"]), 1),
            "band_low": round(float(r["q10"]), 1),
            "band_high": round(float(r["q90"]), 1),
            "persistence_pm25": round(float(r["pred_persistence"]), 1),
        }
        for _, r in d.iterrows()
    ]
    return {"city": city, "days": len(rows), "forecast": rows}


@app.get("/episodes")
def episodes(limit: int = 10) -> dict:
    s = json.loads((ROOT / "attribution_summary.json").read_text())
    return {
        "types_share_pct": s["episode_types_2026_days_pm25_ge_150_share_pct"],
        "top_episodes": s["top_10_episodes_2026"][:limit],
    }


@app.get("/validation")
def validation() -> dict:
    p = ROOT / "station_validation.json"
    if not p.exists():
        raise HTTPException(404, "run src/validate_stations.py first")
    return json.loads(p.read_text())


@app.get("/diagnose/{city}/{date}")
def diagnose(city: str, date: str) -> dict:
    a = _attribution()
    row = a[(a["city"].str.lower() == city.lower())
            & (a["date"].dt.strftime("%Y-%m-%d") == date)]
    if row.empty:
        raise HTTPException(404, "no record for that city/date")
    r = row.iloc[0]
    return {
        "city": r["city"],
        "date": date,
        "observed_pm25": round(float(r["pm2_5"]), 1),
        "episode_type": r["episode_type"],
        "dust_share": round(float(r["dust_share"]), 3),
        "biomass_index": round(float(r["biomass_index"]), 2),
        "industry_index": round(float(r["industry_index"]), 2),
        "wind_speed_ms": round(float(r["wind_speed_10m"]) / 3.6, 1),
        "boundary_layer_m": round(float(r["boundary_layer_height"]), 0),
    }
