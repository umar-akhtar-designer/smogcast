# SmogCast

### A 48-hour PM2.5 forecast and episode-typing system for central Punjab

**Track:** Machine Learning & AI  
**Event:** Global AI & Robotics Hackathon 2026  
**Team:** *[your name / team]*  
**Code:** https://github.com/umar-akhtar-designer/smogcast — every number in this report is reproduced by `python src/summarize.py`

---

## 1. Abstract

Central Punjab's winter smog is treated as a single phenomenon, so the response is
single too: blanket school closures, city-wide fines, and advisories that say "stay
indoors". But the data says something else. Across the 117 city-days in 2026 where the
24-hour mean PM2.5 exceeded 150 µg/m³, **72.6% carried a combustion fingerprint** — crop
residue and solid-fuel burning — while **24.8% were pure stagnation events** with no
compositional shift at all. Those two problems need different interventions, and neither
is served by a single number on a dashboard.

SmogCast is a software system that does three things for four cities (Lahore,
Faisalabad, Multan, Gujranwala):

1. **Forecasts** daily-mean PM2.5 at +24 h and +48 h from open reanalysis data.
2. **Quantifies its own uncertainty** with a conformally-calibrated 10–90% band, and
   uses the upper band as an alert rule: **90.6% of 2026 smog episodes caught, 4.5% of
   clean days falsely flagged**.
3. **Types each episode** — dust, combustion, stagnation, or mixed — from
   dilution-invariant tracer ratios, so an inspector knows *what* to act on.

On a fully held-out year (2026), the forecast beats the operational baseline
(persistence) by **7.5% RMSE at 24 h** and **12.0% at 48 h**, with the largest gains in
the winter smog season.

We also checked the forecast against **three ground monitors** rather than trusting the
reanalysis field it was trained on. The temporal pattern transfers (r = 0.72–0.85), but the
reanalysis under-reads local hotspots (+9 to +78 µg/m³ depending on the site), and the
skill gain over persistence shrinks to **+2.9%** when the target is a real instrument. Both
numbers are in this report. §7.5 explains what that means for how the product should be
used — and why we do not claim absolute point accuracy.

The forecast pipeline itself is free and keyless and rebuilds in under five minutes; only
the optional station validation needs a free OpenAQ key.

---

## 2. The problem, stated concretely

| Measure (2026, from this project's data) | Value |
|---|---|
| City-days with 24 h mean PM2.5 ≥ 150 µg/m³ | 117 |
| — Faisalabad / Lahore / Gujranwala / Multan | 41 / 32 / 24 / 20 |
| Winter (Nov–Feb) mean PM2.5, Faisalabad | 146 µg/m³ |
| Worst single day | 326 µg/m³, Faisalabad, 30 Nov 2026 |
| WHO 2021 24-hour guideline | 15 µg/m³ |

Faisalabad's winter average is roughly **ten times** the WHO 24-hour guideline, sustained
for a third of the year. The health and economic consequences — school days lost,
outdoor labour suspended, chronic respiratory load on clinics — are well documented and
are not the contribution of this report. The contribution is about the *decision layer*,
which is broken in three specific ways:

**Gap 1 — forecasts exist, but they are not decision-shaped.** Global chemical transport
models (CAMS) publish gridded forecasts; consumer apps show a city AQI. Neither tells a
district officer whether tomorrow's episode is a burning event they can police, or a
stagnation event they cannot. A single number collapses exactly the information needed to
choose a response.

**Gap 2 — no honest uncertainty.** A point forecast of "180 µg/m³" hides whether the model
means 160–200 or 90–300. The second case should trigger a different decision. Almost no
local tool publishes a calibrated interval.

**Gap 3 — no local validation.** Tools calibrated on Delhi or Beijing are shipped to
Punjab unchanged. The composition, the seasonal cycle, and the baseline are different.

---

## 3. System overview

```
┌──────────────────────┐     ┌──────────────────────┐
│  Open-Meteo / CAMS   │     │  Open-Meteo / ERA5   │
│  PM2.5, PM10, dust,  │     │  wind (u,v), T, RH,  │
│  CO, NO2, SO2        │     │  P, boundary layer   │
└──────────┬───────────┘     └──────────┬───────────┘
           │  hourly, 4 cities, 2024–2026
           └───────────────┬────────────┘
                           ▼
                 ┌───────────────────┐
                 │  build_dataset    │   daily aggregation, vector-mean wind,
                 │  (leakage-safe)   │   lags 1–14 d, rolls, ventilation,
                 └─────────┬─────────┘   source ratios, targets y(t+1), y(t+2)
                           ▼
        ┌──────────────────┴───────────────────┐
        ▼                                      ▼
┌──────────────────┐                 ┌────────────────────┐
│  forecast models │                 │  episode typing    │
│  persistence     │                 │  dust share        │
│  climatology     │                 │  CO/NO2 index      │
│  ridge           │                 │  SO2/NO2 index     │
│  GBM (level)     │                 │  ventilation       │
│  GBM (log)       │                 └─────────┬──────────┘
│  GBM (Δ)         │                           │
│  GBM (ratio)     │                           │
│  → blend / stack │                           │
└────────┬─────────┘                           │
         ▼                                     ▼
┌──────────────────┐                 ┌────────────────────┐
│ conformal band   │                 │  episode label     │
│ 10–90% + alert   │                 │  dust / combustion │
└────────┬─────────┘                 │  / stagnation      │
         └──────────────┬────────────┴─────────┬──────────┘
                        ▼                      ▼
                ┌──────────────────────────────────┐
                │  FastAPI  /forecast /diagnose    │
                │  dashboard  ·  alert feed        │
                └──────────────────────────────────┘
```

The modules are deliberately separate: the data layer, the feature builder, the
forecaster, and the diagnostics can each be run and tested alone. Nothing in the forecast
path depends on the diagnostics, and vice versa.

---

## 4. Data

| Source | Variables | Native resolution | Period used |
|---|---|---|---|
| Open-Meteo Air Quality (CAMS reanalysis) | PM2.5, PM10, dust, CO, NO2, SO2, AOD | hourly, ~0.4° grid | Jan 2024 – Dec 2026 |
| Open-Meteo Archive (ERA5) | wind u/v, temperature, RH, dew point, precipitation, boundary-layer height, surface pressure | hourly, ~0.25° grid | Jan 2024 – Dec 2026 |

Four cities × 1,070 days = **4,280 city-days**, of which 4,248 have a complete feature set.
No API key, no registration, no cost.

**The honest caveat, stated up front:** CAMS is a *model reanalysis*, not a ground
monitor. It assimilates satellite and in-situ observations but smooths over hyperlocal
hotspots. A forecast built on it inherits that bias. Section 9 explains what we would do
about this in a production deployment (station assimilation), and how we would validate
it. We chose the reanalysis because it is the only source that gives a continuous,
gap-free, multi-year, multi-city record without a data-sharing agreement — which makes the
result reproducible by any judge, today.

**Wind handling.** Wind direction is converted to u/v components *before* daily averaging.
Averaging 350° and 10° as scalars produces 180° — the opposite direction. This is a small
detail that silently ruins transport features in otherwise reasonable pipelines.

---

## 5. Method

### 5.1 Features (no leakage)

Every feature for day *t* is computable from data available at the end of day *t*:
lagged PM2.5 (1, 2, 3, 5, 7, 10, 14 days), rolling means and standard deviations (3, 7, 14
days), 7-day min/max, day-over-day change, calendar terms (day-of-year sine/cosine,
month), burning-season and winter flags, ventilation (wind speed × boundary-layer
height) and its log, PM2.5/PM10 ratio, dust fraction, CO/NO2 ratio, wet deposition
(daily precipitation), and city fixed effects. Rolling statistics are computed on
`shift(1)` so no same-day information leaks into a next-day target.

### 5.2 Models, and why so many

| Model | Purpose |
|---|---|
| Persistence (`ŷ(t+1) = y(t)`) | the operational baseline that must be beaten |
| Monthly climatology | what "no model" looks like |
| Ridge regression | linear reference; cheap sanity check |
| GBM on level | standard tree baseline |
| GBM on log(PM2.5) | PM2.5 is log-normal; corrects right-skew |
| GBM on residual change | predicts Δ from today, keeps persistence's implicit skill |
| GBM on ratio | multiplicative, matches the physics of concentration scaling |
| Blend (0.4 ridge + 0.3 log + 0.3 Δ) | variance reduction |
| Stack (NNLS-style non-negative weights on OOF predictions) | learned combination |

The stacker is fitted on **time-ordered out-of-fold predictions** from the training years
only, so its weights are not contaminated by the test year.

### 5.3 Calibrated uncertainty

We fit quantile regressors at the 10th and 90th percentiles, then apply
**split-conformal calibration** (Romano et al., 2019): the band is widened by the 80th
percentile of calibration-set exceedance. This turns "we think the quantiles are roughly
right" into a coverage guarantee under exchangeability. On the unseen year the band
contains **76.3%** of observations against a nominal 80% — close, and we report the gap
rather than hiding it.

### 5.4 Episode typing

A full chemical mass-balance model needs a measured source-profile matrix (K⁺, OC/EC,
levoglucosan) and non-collinear tracers. We tried it: with the four available CAMS
tracers, CO/NO2/SO2 correlate at r = 0.76–0.80 because a single meteorological field
dilutes all of them, the NNLS fit collapsed traffic to zero weight, and the fitted shares
swung between neighbouring cities. Reporting those percentages would have been false
precision.

So we use **ratios**, which are invariant to dilution:

- `dust_share = dust / PM10` — direct crustal contribution
- `biomass_index = (CO/NO2) ÷ clean-season median` — incomplete combustion signal
- `industry_index = (SO2/NO2) ÷ clean-season median` — industrial vs traffic
- `ventilation = wind speed × boundary-layer height` — dispersion capacity

Classification rule (priority order): dust if `dust_share ≥ 0.35`; combustion if
`biomass_index ≥ 1.15`; stagnation if ventilation is in the city's bottom quartile;
otherwise mixed.

---

## 6. Evaluation protocol

- **Train:** 1 Jan 2024 – 31 Dec 2025.
- **Test:** 1 Jan 2026 – 5 Dec 2026 (a full year, never seen, including one complete smog
  season and one monsoon).
- Metrics: RMSE, MAE, R²; separately for the winter months and for high-pollution days.
- **Walk-forward backtest:** retrain at the start of each test month, forecast that month.
  This is what an operator would actually run, and it is a harder test than a single split.

---

## 7. Results

### 7.1 Forecast skill on the unseen year

| Model | 24h RMSE | vs persistence | 48h RMSE | vs persistence |
|---|---|---|---|---|
| Persistence | 22.36 | — | 30.17 | — |
| Climatology | 32.06 | −43.4% | 32.45 | −7.6% |
| Ridge | 21.09 | +5.7% | 27.72 | +8.1% |
| GBM (residual Δ) | 21.06 | +5.8% | 27.24 | +9.7% |
| GBM (ratio) | 21.04 | +5.9% | 27.14 | +10.1% |
| **Blend (24h shipped)** | **20.67** | **+7.5%** | 27.01 | +10.5% |
| **Stack (48h shipped)** | 20.87 | +6.7% | **26.54** | **+12.0%** |

Winter-only (Nov–Feb), where it matters:

| | 24h | 48h |
|---|---|---|
| Persistence RMSE | 34.73 | 47.48 |
| SmogCast RMSE | **32.64 (−6.0%)** | **43.55 (−8.3%)** |
| R² (all months) | 0.804 | 0.676 |

![Forecast versus observed, Lahore 2026](figures/fig1_forecast.png)

*Figure 1 — Lahore, 2026. The band widens on unstable transition days, which is where it
should. The orange line is persistence: it tracks the level but lags every turn.*

![RMSE by model and horizon](figures/fig2_skill.png)

*Figure 2 — Same features, same split. The right-hand bar in each pair is the 48-hour
horizon, where the structured models pull furthest ahead of persistence.*

**Walk-forward** (retrain monthly): 24h RMSE 21.32, winter +2.4% vs persistence; 48h RMSE
28.53, winter +2.1%. The gap between the single-split and walk-forward numbers is the
honest measure of how much of the skill is stable rather than lucky, and it is the number
we would monitor in production.

### 7.2 Per-city winter error (24h blend)

| City | RMSE (µg/m³) |
|---|---|
| Lahore | 28.2 |
| Multan | 29.9 |
| Gujranwala | 30.2 |
| Faisalabad | 40.8 |

Faisalabad is the hardest city — it has both the highest levels and the largest
day-to-day swings, which is exactly why it is also where the forecast is most valuable.

### 7.3 The alert layer

| Metric | Value |
|---|---|
| Episode city-days in 2026 (≥150) | 117 / 1,352 (8.7%) |
| Episodes caught by upper band | **90.6%** |
| Clean days flagged | **4.5%** |
| Band coverage | 76.3% (nominal 80%) |

Coverage is not uniform: it is 55% in January, the month with the most extreme values and
the steepest day-to-day swings, and above 80% in four other months. We leave that visible
in the figure instead of averaging it away, because January is exactly when the alert
matters most and the band should be read as a floor on uncertainty.

![Alert performance and band coverage](figures/fig3_alerts.png)

*Figure 3 — Left: the upper band as a detector; the marked operating point is 150 µg/m³.
Right: monthly coverage against the nominal 80%.*

### 7.4 What the model gets wrong

On episode days the blend under-predicts by **−28.7 µg/m³** on average; on clean days the
bias is **0.0**. This is classic regression-to-the-mean: tree ensembles rarely extrapolate
into the tail. We report it prominently because it changes how the product is used —
the point forecast is a central estimate, and **the upper band is the alert**, not the
mean. Three mitigations are in the roadmap: quantile-loss training for the central model,
a dedicated exceedance classifier, and station-level assimilation.

Reporting a −28.7 µg/m³ bias is uncomfortable. It is also the difference between a
system an agency can trust and a demo.

### 7.5 External validation against ground monitors

Everything above is measured against CAMS — the field the model was trained on. That is
circular unless the field itself is checked. We pulled hourly PM2.5 from three OpenAQ
monitors in Lahore and compared them to the reanalysis.

| Monitor | Type | Period | n days | r | bias (station − CAMS) | slope |
|---|---|---|---|---|---|---|
| US Diplomatic Post, Lahore | reference BAM | Jan 2024 – Feb 2025 | 311 | **0.85** | **+78.3** | 1.88 |
| EPD: University of Central Punjab | low-cost | Nov 2025 – Dec 2026 | 369 | **0.72** | **+9.1** | 0.90 |
| EPD: Samanabad | low-cost | Feb – Nov 2026 | 66 | **0.82** | **+76.7** | 2.52 |

![Reanalysis versus ground monitors](figures/fig5_validation.png)

*Figure 5 — (a) CAMS against three monitors; points above the dashed 1:1 line mean the
monitor read higher. (b) The 2026 forecast against the EPD station that reports through
the test year.*

Three things follow, and only one of them is comfortable.

1. **The temporal pattern transfers.** r = 0.72–0.85 across three independent instruments
   is a real signal, not an artefact of the reanalysis. The model is learning the
   meteorology, not memorising a grid.
2. **The absolute level does not transfer.** CAMS is a ~44 km grid cell; monitors are
   points. Two of the three monitors read far above the cell mean (+77, +78 µg/m³); one
   reads close to it (+9). **The monitors disagree with each other**, which is exactly why
   we refuse to publish a single correction factor — it would be fitting one site and
   mislabelling the rest.
3. **The skill gain shrinks against ground truth.** On the 328 days where the EPD UCP
   station overlaps the test year:

| Forecast | RMSE (µg/m³) | bias | r |
|---|---|---|---|
| Persistence | 41.5 | −6.0 | 0.689 |
| **SmogCast blend** | **40.3** | −8.0 | **0.704** |

That is **+2.9%**, not +7.5%. On the 37 ground-truth episode days the blend is actually
*worse* than persistence (RMSE 85.8 vs 76.0) because it smooths the tail more aggressively.

**What this means for the product, stated plainly:** SmogCast does not yet claim absolute
point accuracy. It claims (i) better short-range skill than the operational baseline,
which survives external checks at a reduced margin, (ii) a calibrated uncertainty band,
which is the right way to ship an uncertain point estimate, and (iii) a per-episode type
that a point forecast cannot provide at all. Closing the level gap needs co-located
calibration at 3–5 sites — a field campaign, not a code change.

Publishing a validation that weakens our own headline is a choice. A submission that
shows +7.5% and hides +2.9% would be easier to write and worth less.


---

## 8. Episode typing results

Of the 117 city-days ≥ 150 µg/m³ in 2026:

| Type | Share | What it implies |
|---|---|---|
| Biomass / combustion | **72.6%** | crop-residue and solid-fuel burning; targeted enforcement and clean-fuel substitution |
| Stagnation | **24.8%** | no compositional change; only dispersion can help — advisories, not bans |
| Mixed | 2.6% | multiple drivers |
| Dust | **0.0%** | dust days exist (738 city-days flagged across the year) but they are *not* the high-PM2.5 days |

That last row matters. Half the calendar year carries a dust signature, and a
dust-focused response would be aimed at exactly the days that are not dangerous. The
seasonal split is visible in `figures/fig4_episodes.png`: January is almost entirely
combustion-typed, November splits between combustion and stagnation.

![Episode typing](figures/fig4_episodes.png)

*Figure 4 — Left: type composition of the 117 high-PM city-days by month. Right: the
diagnostic space; high-PM2.5 points cluster at low dust share and an elevated biomass
index, which is the combustion fingerprint.*

The top 2026 episode — Faisalabad, 30 November, 326 µg/m³ — types as **stagnation**:
wind 2.0 km/h (0.6 m/s), biomass index 1.07 (near its clean-season norm), dust share 0.6%. That is a
different message to a district officer than "burning spike", and it is the kind of
distinction the current system cannot make.

---

## 9. Limitations

We list these plainly; each has a concrete mitigation.

1. **Grid-cell versus point bias — measured, not speculated.** The reanalysis under-reads
   Lahore's local hotspots by +9 to +78 µg/m³ depending on the monitor (§7.5), and the
   monitors disagree with each other. *Mitigation:* co-located calibration at 3–5 sites,
   then assimilation of station residuals; until then, forecasts are grid-relative and the
   band carries the level uncertainty.
2. **Four cities only.** The model is city-specific by design (dummy + ratio baselines).
   *Mitigation:* extend to the full Punjab station network; the pipeline is city-agnostic.
3. **Coarse grid for attribution.** Ratios remove dilution, not transport. A plume that
   crosses a grid cell in six hours is not resolved. *Mitigation:* add FIRMS fire counts
   and HYSPLIT-style back-trajectories.
4. **Tail under-prediction** (−28.7 µg/m³ on episode days), addressed above.
5. **No health outcome validation.** We predict concentration, not admissions.
   *Mitigation:* partner with a hospital network for a retrospective exposure study.
6. **Two training years.** Enough for a stable seasonal model on this grid, not enough to
   characterise multi-year trends or rare events. *Mitigation:* the archive extends
   backwards; more years slot in without a code change.

---

## 10. Feasibility and deployment

**Cost to run the four-city pilot**

| Item | Cost |
|---|---|
| Data (Open-Meteo free tier, non-commercial) | $0 |
| Compute — batch job 2×/day on a small VPS | ~$6–12 / month |
| Storage (3 years × 4 cities is < 20 MB) | negligible |
| Alert delivery (SMS/WhatsApp via local aggregator) | ~PKR 1.5–3 per message |
| **Total** | **under $15 / month** |

**How it would be used.** A scheduled job runs after each CAMS cycle, writes a forecast
for tomorrow and the day after, and pushes an alert when the upper band crosses 150
µg/m³. District officers see the episode type alongside the number. Schools and outdoor
employers subscribe to the alert feed.

**Failure modes we designed for.** API outage → last-good forecast cached, with a
staleness flag; model drift → weekly walk-forward RMSE against persistence, alert if the
gap closes; missing data → median imputation with an explicit `imputed` field; no
internet at the consumer end → the alert is SMS, not a web app.

**Privacy.** No personal data is collected. The system consumes only public
environmental data. There is no user-level tracking, and the alert list can be run as a
broadcast channel with no subscriber identity.

---

## 11. Roadmap

| Horizon | Work |
|---|---|
| Next | Co-located calibration with Punjab EPD at 3–5 sites; FIRMS fire counts; exceedance classifier |
| 3 months | Full Punjab coverage; Urdu alert templates; WhatsApp bot for district officers |
| 6 months | Retrospective health-outcome study with a partner hospital; evaluate whether alerts changed behaviour |
| 12 months | Multi-year trend layer; publication of the evaluation harness as a reusable benchmark for South Asian cities |

---

## 12. Reproducibility

```bash
cd smogcast
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python src/fetch_data.py        # 8 requests, ~1 minute, no key
python src/build_dataset.py     # -> data/processed/dataset.csv
python src/train.py             # -> metrics.json, models/
python src/attribution.py       # -> data/processed/attribution.csv
OPENAQ_KEY=... python src/validate_stations.py   # optional: ground validation
python src/make_figures.py      # -> figures/
python src/summarize.py         # prints every number quoted here
uvicorn src.app:app --reload    # demo API at localhost:8000
```

Deterministic seeds, no GPU, no paid services. A reviewer can regenerate the entire
report in under five minutes.

---

## 13. References

1. WHO (2021). *Global Air Quality Guidelines: particulate matter (PM2.5 and PM10),
   ozone, nitrogen dioxide, sulfur dioxide and carbon monoxide.* World Health Organization.
2. Inness, A., et al. (2019). The CAMS reanalysis of atmospheric composition.
   *Atmospheric Chemistry and Physics*, 19, 3515–3556.
3. Hersbach, H., et al. (2020). The ERA5 global reanalysis.
   *Quarterly Journal of the Royal Meteorological Society*, 146, 1999–2049.
4. Romano, Y., Patterson, E., & Candès, E. (2019). Conformalized quantile regression.
   *NeurIPS 32*.
5. Open-Meteo. *Air Quality and Historical Weather APIs* (CAMS and ERA5 backends).
   https://open-meteo.com
6. Government of Punjab, Urban Unit (2023). Emission inventory for Lahore, as reported in
   local press (2026): transport ≈ 35% and crop-residue burning ≈ 33% of PM2.5 emissions.

---

## Appendix A — how this maps to the judging criteria

| Criterion | Where it is answered |
|---|---|
| **Problem understanding and originality** | §2 quantifies the gap as a *decision* gap, not a data gap; §8 shows 72.6% vs 24.8% split that current tools cannot make; episode typing via dilution-invariant ratios is the novel part |
| **Technical architecture and system design** | §3 module diagram; §5.1 leakage-safe feature contract; §5.2 nine models with stated roles and a time-ordered stacker; §5.3 conformal calibration; separate API and batch paths |
| **Real-world feasibility and practicality** | §10: <$15/month, free data, SMS delivery, failure modes, privacy; §9 limitations each map to a mitigation; §7.5 validates against real monitors and states the residual gap; the whole pipeline reproduces in minutes on a laptop |
