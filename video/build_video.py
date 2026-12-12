"""
SmogCast - build the 80-second demo video.

Pipeline
--------
1. Write one HTML slide per scene (1920x1080).
2. Screenshot each slide with headless Chrome.
3. Capture the dashboard as a tall image and pan down it.
4. Narrate each scene with macOS `say` (Samantha).
5. Render one clip per scene (subtle zoom + narration), then concat.

Run:  python video/build_video.py
Out:  submission/SmogCast_Demo.mp4
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "video" / "build"
SUB = ROOT / "submission"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
VOICE = "Samantha"
RATE = 176
FPS = 30
W, H = 1920, 1080

BASE_CSS = """
@page { size: 1920px 1080px; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 1920px; height: 1080px; overflow: hidden; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
  background: #fbfcfd; color: #12161c; padding: 96px 110px 130px;
  display: flex; flex-direction: column; justify-content: center;
}
.kicker { font-size: 17px; letter-spacing: .16em; text-transform: uppercase;
          color: #5b6774; font-weight: 600; }
h1 { font-size: 92px; line-height: 1.04; letter-spacing: -.03em; margin: 22px 0 20px; }
h1 span { color: #1266c9; }
.sub { font-size: 30px; line-height: 1.45; color: #5b6774; max-width: 1280px; }
.foot { position: absolute; left: 110px; right: 110px; bottom: 72px;
        padding-top: 22px; border-top: 1px solid #e3e7ec;
        font-size: 22px; color: #5b6774; display: flex; justify-content: space-between; }
.foot b { color: #12161c; font-weight: 600; }
.big { font-size: 150px; font-weight: 700; letter-spacing: -.04em; line-height: 1; color: #12161c; }
.big small { font-size: 40px; font-weight: 500; letter-spacing: 0; color: #5b6774; display: block;
             margin-top: 12px; }
.cards { display: grid; grid-template-columns: repeat(3, 1fr); gap: 22px; margin-top: 46px; }
.card { background: #fff; border: 1px solid #e3e7ec; border-radius: 16px; padding: 30px 28px; }
.card .n { font-size: 17px; letter-spacing: .14em; color: #1266c9; font-weight: 700; }
.card h3 { font-size: 30px; margin: 12px 0 10px; letter-spacing: -.01em; }
.card p { font-size: 21px; line-height: 1.45; color: #5b6774; }
.bar { display: flex; height: 92px; border-radius: 12px; overflow: hidden; margin-top: 40px;
       font-size: 25px; font-weight: 600; color: #fff; }
.bar div { display: flex; align-items: center; justify-content: center; }
.bar .c1 { background: #b23a48; }
.bar .c2 { background: #b07b12; }
.bar .c3 { background: #8b98a6; }
.stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 22px; margin-top: 40px; }
.stat { background: #fff; border: 1px solid #e3e7ec; border-radius: 16px; padding: 24px 26px; }
.stat b { display: block; font-size: 62px; letter-spacing: -.03em; line-height: 1.05; }
.stat b.blue { color: #1266c9; }
.stat span { font-size: 20px; color: #5b6774; display: block; margin-top: 6px; }
.two { display: grid; grid-template-columns: 1.15fr 1fr; gap: 40px; align-items: center;
       margin-top: 34px; }
.two img, .wide img { width: 100%; border: 1px solid #e3e7ec; border-radius: 12px; background: #fff; }
.tbl { width: 100%; border-collapse: collapse; font-size: 24px; background: #fff;
       border: 1px solid #e3e7ec; border-radius: 12px; overflow: hidden; }
.tbl th, .tbl td { padding: 16px 20px; text-align: left; border-bottom: 1px solid #e3e7ec; }
.tbl th { font-size: 15px; letter-spacing: .1em; text-transform: uppercase; color: #5b6774; }
.tbl tr:last-child td { border-bottom: 0; }
.tbl .win { color: #1266c9; font-weight: 700; }
.note { border-left: 4px solid #b23a48; padding: 8px 0 8px 18px; color: #5b6774;
        font-size: 23px; line-height: 1.45; margin-top: 30px; }
"""


def slide(body: str) -> str:
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<style>{BASE_CSS}</style></head><body>{body}</body></html>"
    )


SCENES = [
    dict(
        name="01_title",
        body="""
        <div class="kicker">Global AI &amp; Robotics Hackathon 2026 · Machine Learning &amp; AI</div>
        <h1 style="font-size:142px;letter-spacing:-.045em;margin:26px 0 14px">SmogCast</h1>
        <div style="width:120px;height:6px;background:#1266c9;border-radius:3px;margin:0 0 26px"></div>
        <p class="sub">A 48-hour PM2.5 forecast that doesn't just say how bad tomorrow is —
        it says <b>what kind of smog day</b> is coming.</p>
        <div class="foot"><span><b>Umar Akhtar</b> · solo</span>
        <span>github.com/umar-akhtar-designer/smogcast</span></div>
        """,
        voice="Punjab's winter smog is treated as one problem, so the response is one size fits "
              "all. Close the schools. Fine everybody. Stay indoors. SmogCast is a forty eight "
              "hour forecast that says what kind of smog day is coming.",
    ),
    dict(
        name="02_problem",
        body="""
        <div class="kicker">The problem</div>
        <div class="big">117<small>city-days above 150 µg/m³ across four cities in 2026</small></div>
        <div class="bar">
          <div class="c1" style="width:72.6%">72.6% combustion</div>
          <div class="c2" style="width:24.8%">24.8% stagnation</div>
          <div class="c3" style="width:2.6%"></div>
        </div>
        <div class="note">Same air quality reading. Different cause. Different response.</div>
        """,
        voice="In twenty twenty six there were a hundred and seventeen city days above one "
              "hundred and fifty micrograms. We typed every one of them. Seventy two percent "
              "carried a combustion fingerprint. Nearly twenty five percent were pure stagnation, "
              "with no compositional change at all. One is an enforcement problem. The other is a "
              "protect people problem.",
    ),
    dict(
        name="03_what",
        body="""
        <div class="kicker">What it does</div>
        <h1 style="font-size:64px;margin-top:14px">Three things, for four cities</h1>
        <div class="cards">
          <div class="card"><div class="n">01</div><h3>Forecast</h3>
            <p>Daily-mean PM2.5 at +24 h and +48 h from open reanalysis data.</p></div>
          <div class="card"><div class="n">02</div><h3>Quantify</h3>
            <p>A conformally calibrated 10–90% band, not a single number.</p></div>
          <div class="card"><div class="n">03</div><h3>Type</h3>
            <p>Labels each day combustion, stagnation, dust, or mixed.</p></div>
        </div>
        <div class="foot"><span>Lahore · Faisalabad · Multan · Gujranwala</span>
        <span>3 years · 4,280 city-days · no API key</span></div>
        """,
        voice="It does three things for Lahore, Faisalabad, Multan and Gujranwala. Forecasts "
              "daily mean PM two point five twenty four and forty eight hours ahead. Quantifies "
              "its own uncertainty with a calibrated band. And types each day, so an inspector "
              "knows what to act on.",
    ),
    dict(
        name="04_dashboard",
        kind="pan",
        voice="Everything is available as an API and a dashboard. This is the live project page, "
              "showing the forecast, the skill against persistence, the alert layer, and the "
              "ground monitor validation.",
    ),
    dict(
        name="05_results",
        body="""
        <div class="kicker">Results · fully held-out 2026</div>
        <div class="two">
          <img src="FIG1" alt="">
          <div>
            <table class="tbl">
              <tr><th></th><th>24 h</th><th>48 h</th></tr>
              <tr><td>Persistence</td><td>22.36</td><td>30.17</td></tr>
              <tr><td><b>SmogCast</b></td><td><b>20.67</b></td><td><b>26.54</b></td></tr>
              <tr><td class="win">Improvement</td><td class="win">+7.5%</td><td class="win">+12.0%</td></tr>
            </table>
            <div class="note" style="margin-top:26px">RMSE in µg/m³. The baseline is persistence —
            the thing an operational forecaster actually uses.</div>
          </div>
        </div>
        """,
        voice="On a fully held out year, the forecast beats persistence by seven and a half "
              "percent at twenty four hours, and twelve percent at forty eight. The baseline is "
              "persistence, which is what an operational forecaster actually uses today.",
    ),
    dict(
        name="06_alerts",
        body="""
        <div class="kicker">The alert layer</div>
        <div class="stats">
          <div class="stat"><b class="blue">90.6%</b><span>of smog episodes caught by the upper band</span></div>
          <div class="stat"><b>4.5%</b><span>of clean days falsely flagged</span></div>
          <div class="stat"><b>76%</b><span>of days inside the 10–90% band</span></div>
        </div>
        <div class="two" style="margin-top:34px">
          <img src="FIG3" alt="">
          <div class="note" style="margin:0">The band is what makes the product usable: a point
          forecast hides whether 180 means 160–200 or 90–300. Those need different decisions.</div>
        </div>
        """,
        voice="The band is the product. It catches ninety percent of episodes while falsely "
              "flagging under five percent of clean days. A point forecast hides whether one "
              "eighty means one sixty to two hundred, or ninety to three hundred. Those need "
              "different decisions.",
    ),
    dict(
        name="07_validation",
        body="""
        <div class="kicker">Checked against real instruments</div>
        <h1 style="font-size:60px;margin:12px 0 0">We validated it, and it cost us our headline</h1>
        <div class="two" style="margin-top:22px">
          <img src="FIG5" alt="">
          <div>
            <table class="tbl">
              <tr><th>Monitor</th><th>r</th><th>bias</th></tr>
              <tr><td>US Diplomatic Post</td><td>0.85</td><td>+78</td></tr>
              <tr><td>EPD: Central Punjab</td><td>0.72</td><td>+9</td></tr>
              <tr><td>EPD: Samanabad</td><td>0.82</td><td>+77</td></tr>
            </table>
            <div class="note" style="margin-top:22px">The pattern transfers. The absolute level does
            not. Against a real instrument the gain is <b>+2.9%</b>, not +7.5% — and we publish both.</div>
          </div>
        </div>
        """,
        voice="We also checked it against three real monitors instead of trusting the reanalysis. "
              "The pattern transfers, with correlations of zero point seven two to zero point "
              "eight five. The absolute level does not, and the gain over persistence shrinks to "
              "two point nine percent. We publish both numbers.",
    ),
    dict(
        name="08_close",
        body="""
        <div class="kicker">Submission · Machine Learning &amp; AI</div>
        <h1 style="margin-top:18px">Open data. Open code.<br><span>Four minutes to reproduce.</span></h1>
        <p class="sub">Every number in the report is printed by one command:
        <code style="font-size:26px;background:#eef2f7;padding:2px 8px;border-radius:6px">python src/summarize.py</code></p>
        <div class="foot"><span><b>github.com/umar-akhtar-designer/smogcast</b></span>
        <span>umar-akhtar-designer.github.io/smogcast</span></div>
        """,
        voice="All of it runs on free, keyless open data, and every number in the report is "
              "printed by one command. Thank you for watching.",
    ),
]


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.exit(f"FAILED: {' '.join(map(str, cmd))}\n{r.stderr[-1500:]}")
    return r


def shoot(html_path: Path, png_path: Path, width=W, height=H):
    run([
        CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
        "--allow-file-access-from-files", "--force-device-scale-factor=1",
        f"--window-size={width},{height}", "--virtual-time-budget=6000",
        f"--screenshot={png_path}", html_path.as_uri(),
    ])
    if not png_path.exists():
        sys.exit(f"screenshot missing: {png_path}")


def say(text: str, out: Path) -> float:
    if not out.exists():
        run(["say", "-v", VOICE, "-r", str(RATE), "-o", str(out), text])
    d = float(run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", str(out),
    ]).stdout.strip())
    return d


def main() -> None:
    for d in (OUT, OUT / "slides"):
        d.mkdir(parents=True, exist_ok=True)
    figs = ROOT / "figures"

    # --- 1. slides -------------------------------------------------------
    for sc in SCENES:
        if sc.get("kind") == "pan":
            continue
        body = (sc["body"].replace("FIG1", (figs / "fig1_forecast.png").as_uri())
                .replace("FIG3", (figs / "fig3_alerts.png").as_uri())
                .replace("FIG5", (figs / "fig5_validation.png").as_uri()))
        html = OUT / "slides" / f"{sc['name']}.html"
        html.write_text(slide(body))
        shoot(html, OUT / "slides" / f"{sc['name']}.png")
        print(f"[slide] {sc['name']}")

    # --- 2. dashboard tall capture --------------------------------------
    tall_html = OUT / "slides" / "dashboard.html"
    tall_png = OUT / "slides" / "dashboard_tall.png"
    tall_html.write_text(
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        "html,body{margin:0;padding:0;background:#fbfcfd;width:1920px}"
        "iframe{width:1440px;height:7000px;border:0;transform:scale(1.333333);"
        "transform-origin:top left}"
        f"</style></head><body><iframe src='{(ROOT / 'index.html').as_uri()}'></iframe>"
        "</body></html>"
    )
    shoot(tall_html, tall_png, width=1920, height=7000)
    print("[slide] dashboard_tall")

    # --- 3. narration + clips -------------------------------------------
    clips = []
    for i, sc in enumerate(SCENES):
        voice_file = OUT / f"{sc['name']}.aiff"
        dur = say(sc["voice"], voice_file)
        clip = OUT / f"clip{i:02d}.mp4"
        pad = 1.1
        total = dur + pad

        if sc.get("kind") == "pan":
            # pan down the dashboard over the narration
            vf = (
                f"fps={FPS},scale=1920:-1,"
                f"crop=1920:1080:0:'min(t*200,{7000 - 1080})',"
                f"fade=t=in:st=0:d=0.5"
            )
            run([
                "ffmpeg", "-y", "-loop", "1", "-i", str(tall_png), "-i", str(voice_file),
                "-vf", vf, "-t", f"{total:.2f}", "-r", str(FPS),
                "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-af", "adelay=300|300",
                "-shortest", str(clip),
            ])
        else:
            frames = int(total * FPS) + 2
            vf = (
                f"scale=2560:1440,"
                f"zoompan=z='min(1+0.00045*on,1.055)':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s=1920x1080:fps={FPS},"
                f"fade=t=in:st=0:d=0.4"
            )
            run([
                "ffmpeg", "-y", "-i", str(OUT / "slides" / f"{sc['name']}.png"),
                "-i", str(voice_file), "-vf", vf,
                "-t", f"{total:.2f}", "-r", str(FPS),
                "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-af", "adelay=300|300",
                "-shortest", str(clip),
            ])
        real = float(run([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1", str(clip),
        ]).stdout.strip())
        print(f"[clip] {sc['name']}  narration {dur:5.1f}s  clip {real:5.1f}s")
        clips.append(clip)

    # --- 4. concat ------------------------------------------------------
    lst = OUT / "concat.txt"
    lst.write_text("".join(f"file '{c}'\n" for c in clips))
    final = SUB / "SmogCast_Demo.mp4"
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
        "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(final),
    ])
    dur = float(run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", str(final),
    ]).stdout.strip())
    size = final.stat().st_size / 1e6
    print(f"\nwrote {final.relative_to(ROOT)}  {dur:.1f}s  {size:.1f} MB")


if __name__ == "__main__":
    main()
