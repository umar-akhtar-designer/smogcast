## Inspiration

Punjab's winter smog is treated as one problem, so the response is one-size-fits-all: close
the schools, fine everybody, tell people to stay indoors.

The data says otherwise. In 2026 there were **117 city-days above 150 µg/m³** across four
cities. When we classified them, **72.6% carried a combustion fingerprint** — crop residue
and solid fuel — while **24.8% were pure stagnation days** with no compositional change at
all. Those need completely different responses: one is an enforcement problem, the other is a
"nobody can clean this air today, so protect people" problem. No local tool makes that
distinction, and the forecasts that do exist publish a single number that hides it.

## What it does

SmogCast is a software system for Lahore, Faisalabad, Multan and Gujranwala that:

1. **Forecasts** daily-mean PM2.5 at +24 h and +48 h from open reanalysis data.
2. **Quantifies its own uncertainty** with a conformally calibrated 10–90% band, and uses the
   upper band as an alert rule.
3. **Types each episode** — combustion, stagnation, dust or mixed — so an inspector knows
   *what* to act on.

There is a FastAPI service (`/forecast`, `/diagnose`, `/episodes`, `/validation`), a dashboard,
and a report where every number is reproduced by one command.

## How we built it

**Data.** Two keyless Open-Meteo endpoints: CAMS air-quality reanalysis (PM2.5, PM10, dust,
CO, NO₂, SO₂) and ERA5 archive (wind, temperature, humidity, precipitation, boundary-layer
height). Four cities, hourly, January 2024 → December 2026 — **4,280 city-days**, no API key,
no registration.

**Features.** Hourly to local-day aggregation with a completeness rule, wind averaged as **u/v
vectors** (averaging 350° and 10° gives 180°, a bug that quietly ruins most amateur pipelines),
and **46 leakage-safe features** per city-day: lags, rolls, source ratios, ventilation
coefficient — all built with `shift(1)` so nothing from the target day leaks backwards.

**Models.** We do not report accuracy against nothing. The baseline is **persistence**
(tomorrow = today), which is what an operational forecaster actually uses. Against it we
benchmark nine models: climatology, ridge, gradient boosting on level/log/residual/ratio
targets, a blend, and a time-ordered stacker. Training is everything before 2026; the test set
is the whole of 2026, untouched.

**Uncertainty.** Quantile gradient boosting for the 10th and 90th percentiles, then
split-conformal widening calibrated on a validation slice. Raw bands covered 62% of days;
after conformal calibration, 76.3% against a nominal 80%.

**Episode typing.** A four-source chemical mass balance needs a measured source-profile matrix
and non-collinear tracers. We tried it and it was **non-identifiable** — the available tracers
correlate at r ≈ 0.78 and the traffic weight collapsed to zero. We threw it away and built
dilution-invariant ratio diagnostics instead, which is what the final system uses.

## Challenges we ran into

- **Our own validation weakened our headline — so we published it.** We pulled three Lahore
  monitors from OpenAQ. The pattern transfers (r = 0.72–0.85), but the reanalysis under-reads
  local hotspots by 9 to 78 µg/m³, and the monitors disagree with *each other*. Against a real
  instrument the gain over persistence is **+2.9%**, not +7.5%. Both numbers are in the report.
- **Our first attribution model was wrong.** The four-source mass balance was not identifiable
  with the tracers CAMS provides. Deleting a month of work was the correct call.
- **The model under-predicts the worst days** by −28.7 µg/m³. Trees rarely extrapolate into the
  tail. Rather than hide it, we redesigned the product around a band and an alert threshold.

## Accomplishments we're proud of

- **+7.5% (24 h) and +12.0% (48 h)** RMSE over persistence on a fully held-out year.
- **+6.0% / +8.3%** in the winter smog season, where it matters.
- **90.6%** of episodes caught by the alert band, with **4.5%** false alarms.
- **72.6% combustion vs 24.8% stagnation** across 117 episode city-days — a decision, not a
  dashboard.
- Every number reproducible by a judge in under five minutes, with no API key.

## What we learned

The honest baseline is persistence, not a linear model — and on daily means it is hard to beat.
A 7.5% gain sounds small until you see what it is measured against. We also learned that
validation you are afraid of is the validation worth running: the ground-monitor check cost us
four points of headline and bought us the only credibility that matters.

## What's next

Co-located calibration with Punjab EPD at 3–5 sites to close the level gap, FIRMS fire counts
for transport-aware attribution, a dedicated exceedance classifier for the tail, full Punjab
coverage, and Urdu/WhatsApp alerts for district officers.
