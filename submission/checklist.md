# Submission checklist

Deadline: **13 Dec 2026, 12:00 pm (GMT+5)**. Submitted after that = not judged.

## Before you submit

- [ ] Register on Devpost, join the hackathon, pick **Machine Learning & AI** as the domain
      (rules allow one domain per team).
- [ ] Confirm the required submission format on the Devpost page (Solution Report, PDF or
      linked doc — check the exact field).
- [x] Author name set to Umar Akhtar in `REPORT.md`.
- [ ] Export `REPORT.md` to PDF (GitHub → open file → print, or `pandoc REPORT.md -o report.pdf`).
- [ ] Push the repo to GitHub and confirm it is **public**.
- [ ] Replace `[REPO_URL]` in `submission/devpost.md` with the real link.
- [ ] Decide whether the project is solo or a team; list all members.
- [ ] Check the originality rule: the work here was produced for this submission. Say so
      explicitly in the "About" text if asked.
- [ ] Upload `submission/SmogCast_Demo.mp4` (1 min 55 s, 1080p, narrated) to YouTube as
      **unlisted** unless the hackathon requires a public video, then paste the link into the
      Devpost video field.

## Judge-facing quality checks

- [ ] `python src/summarize.py` runs clean and every number in the report matches it.
- [ ] `figures/fig1..fig5` open and match their captions.
- [ ] `uvicorn src.app:app` responds at `/health`, `/forecast/Lahore`, `/validation`.
- [ ] README explains how to run in under 60 seconds of reading.
- [ ] The limitations section is present and specific (judges reward honesty).
- [ ] No API key is committed. `OPENAQ_KEY` is an env var only; `data/raw/` is gitignored.

## Rubric coverage (the three criteria)

| Criterion | Evidence in the submission |
|---|---|
| Problem understanding & originality | §2 decision-gap framing; §8 72.6% vs 24.8% split; ratio-based episode typing |
| Technical architecture & system design | §3 module diagram; §5 leakage-safe features, 9 models, time-ordered stacker, conformal band |
| Real-world feasibility & practicality | §10 <$15/month, free data, SMS delivery, failure modes, privacy; §9 limitations → mitigations |

## Last 30 minutes

1. Re-run `run_all.sh` once end to end. If it passes, the numbers are current.
2. PDF the report.
3. Upload the PDF, paste `devpost.md`, add the repo link.
4. Upload the demo video to YouTube (unlisted) and paste the link.
5. Screenshot the dashboard (`index.html` in a browser) and add it as the project thumbnail.
6. Submit, then re-open the submission page and confirm it is listed as submitted.
