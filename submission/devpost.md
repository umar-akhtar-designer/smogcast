# Devpost submission copy

Paste these into the Devpost form. Repository and demo links are already filled in below.

---

## Project name

SmogCast — 48h PM2.5 forecast with episode typing for Punjab

## Elevator pitch (one line)

A 48-hour smog forecast that doesn't just say how bad tomorrow is — it says *what kind*
of smog day it will be, so the response can be specific.

## About the project

### Inspiration

Punjab's winter smog is treated as one problem, so the response is one-size-fits-all:
close the schools, fine everybody, tell people to stay home.

The data says otherwise. In 2026 there were 117 city-days above 150 µg/m³ across four
cities. When we classified them, **72.6% carried a combustion fingerprint** — crop residue
and solid fuel — while **24.8% were pure stagnation days** with no compositional change at
all. Those need completely different responses: one is an enforcement problem, the other is
a "nobody can clean this air today, so protect people" problem. No local tool makes that
distinction.

### What it does

SmogCast does three things for Lahore, Faisalabad, Multan and Gujranwala:

1. **Forecasts** daily-mean PM2.5 at +24h and +48h from open reanalysis data.
2. **Publishes a calibrated band**, not a point estimate — and uses the upper band as an
   alert rule.
3. **Types the episode** — dust, combustion, stagnation or mixed — using ratios that are
   invariant to dilution, so a burning spike can be told apart from a trapped-air day.

### How we built it

Hourly CAMS air-quality and ERA5 weather data from Open-Meteo (no key, no cost) →
daily panel with leakage-safe features (vector-averaged wind, lags to 14 days, rolling
stats, ventilation, source ratios) → nine models including persistence and climatology
baselines, a residual-change GBM and a time-ordered stacker → split-conformal 10–90%
band → ratio-based episode typing → FastAPI + dashboard.

### Challenges we ran into

- **Our own validation weakened our headline — so we published it.** We pulled three
  Lahore monitors from OpenAQ. The pattern transfers (r = 0.72–0.85) but the reanalysis
  under-reads local hotspots by 9 to 78 µg/m³, and the monitors disagree with each other.
  Against a real instrument the gain over persistence is +2.9%, not +7.5%. We report both
  numbers and explain what the product can honestly claim.
- **Our first attribution model was wrong and we threw it away.** A four-source
  non-negative chemical mass balance collapsed traffic to zero weight because the tracers
  correlate at r≈0.78 — they are all diluted by the same meteorology. Reporting those
  percentages would have been false precision, so we switched to dilution-invariant ratios
  and an explicit "diagnostic, not apportionment" framing.
- **Peaks.** Tree models under-predict the worst days by 28.7 µg/m³. Instead of hiding it,
  we built the product around it: the alert uses the upper band, which catches 90.6% of
  episodes with 4.5% false alarms.
- **Wind direction.** Averaging 350° and 10° as scalars gives 180° — the opposite
  direction. Converting to u/v before averaging fixed a silent bug.

### Accomplishments we're proud of

- **+7.5% (24h) and +12.0% (48h)** RMSE over persistence on a fully held-out year.
- **+6.0% / +8.3%** in the winter smog season.
- **90.6%** of episodes caught by the alert band, **4.5%** false alarms.
- **Validated against three ground monitors** — and we publish the smaller number that
  check produces (+2.9%).
- Every forecast number reproducible by a judge in under five minutes, with no API key.

### What we learned

The honest baseline is persistence, not a linear model — and on daily means it is hard to
beat. A 7.5% gain sounds small until you see it is measured against a baseline that most
air-quality demos never report. We also learned that a system which states its failure
mode is more useful than one that hides it.

### What's next

Station assimilation (Punjab EPD + OpenAQ) to correct the reanalysis bias, FIRMS fire
counts for transport-aware attribution, a dedicated exceedance classifier, full Punjab
coverage, and Urdu/WhatsApp alerts for district officers.

## Built with

Python, pandas, scikit-learn, scipy, matplotlib, FastAPI, Open-Meteo (CAMS + ERA5)

## Links

- Code: `https://github.com/umar-akhtar-designer/smogcast`
- Report: `REPORT.md` in the repo
- Dashboard: `https://umar-akhtar-designer.github.io/smogcast/` (or open `index.html` locally)

## Video demo (1 min 55 s)

Uploaded as an **unlisted YouTube** video — paste the link here:

`[YOUTUBE_LINK]`

The rendered file is `submission/SmogCast_Demo.mp4` in the repo, and the narration script
is `submission/video_script.md` if you want to re-record it in your own voice.
