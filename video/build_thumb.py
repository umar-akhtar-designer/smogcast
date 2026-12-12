"""
SmogCast - build the Devpost thumbnail (3:2).

Two modes:
  chart  (default) dark panel + the real forecast figure. Correct text, no AI artefacts.
  photo  uses a background image you generated elsewhere.

Run:  python video/build_thumb.py                 # chart mode
      python video/build_thumb.py path/to/bg.png  # photo mode

Out:  submission/thumbnail.png  and  submission/thumbnail.jpg
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "video" / "build"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

W, H = 1600, 1067  # 3:2


def chart_html() -> str:
    fig = (ROOT / "figures" / "fig1_forecast.png").as_uri()
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; }}
body {{
  font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
  background: #0a0f15; color: #fff; position: relative;
  background-image:
    radial-gradient(900px 620px at 12% 8%, rgba(28,86,160,.34), transparent 62%),
    radial-gradient(720px 520px at 92% 96%, rgba(150,50,62,.24), transparent 66%);
}}
.grid {{ position: absolute; inset: 0;
  background-image:
    linear-gradient(rgba(255,255,255,.045) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255,255,255,.045) 1px, transparent 1px);
  background-size: 64px 64px; }}
.wrap {{ position: absolute; inset: 0; padding: 76px 78px 128px;
         display: flex; flex-direction: column; justify-content: space-between; }}
.kicker {{ font-size: 16px; letter-spacing: .2em; text-transform: uppercase;
           color: rgba(255,255,255,.58); font-weight: 600; }}
.title {{ font-size: 150px; line-height: .92; letter-spacing: -.055em; font-weight: 700;
          margin-top: 26px; }}
.rule {{ width: 108px; height: 7px; background: #2f8bff; border-radius: 4px; margin: 26px 0 24px; }}
.sub {{ font-size: 31px; line-height: 1.38; color: rgba(255,255,255,.78); max-width: 560px; }}
.sub b {{ color: #fff; font-weight: 600; }}
.stats {{ display: flex; gap: 50px; padding-top: 22px;
          border-top: 1px solid rgba(255,255,255,.14); max-width: 620px; }}
.stat b {{ display: block; font-size: 46px; letter-spacing: -.03em;
           font-variant-numeric: tabular-nums; }}
.stat span {{ display: block; font-size: 17px; color: rgba(255,255,255,.55); margin-top: 6px; }}
.split {{ margin-top: 40px; max-width: 620px; }}
.split .lbl {{ font-size: 15px; letter-spacing: .13em; text-transform: uppercase;
               color: rgba(255,255,255,.5); font-weight: 600; margin-bottom: 12px; }}
.bar {{ display: flex; height: 20px; border-radius: 5px; overflow: hidden; }}
.bar i {{ display: block; height: 100%; }}
.c1 {{ background: #c1495a; }} .c2 {{ background: #b7862a; }} .c3 {{ background: #5d6b7a; }}
.keys {{ display: flex; gap: 30px; margin-top: 13px; font-size: 17px;
         color: rgba(255,255,255,.55); }}
.keys b {{ color: #fff; font-weight: 600; }}
.foot {{ position: absolute; left: 78px; bottom: 64px; font-size: 19px;
         color: rgba(255,255,255,.5); letter-spacing: .01em; }}
.foot b {{ color: rgba(255,255,255,.82); font-weight: 600; }}
.card {{ position: absolute; top: 50%; right: 56px; width: 760px; padding: 20px;
         transform: translateY(-50%);
         background: #fff; border-radius: 18px;
         box-shadow: 0 28px 70px rgba(0,0,0,.55); }}
.card img {{ width: 100%; display: block; border-radius: 8px; }}
.card .cap {{ font-size: 15.5px; color: #4c5866; padding: 12px 8px 4px; line-height: 1.35; }}
.tag {{ position: absolute; top: 72px; right: 700px; font-size: 15px; font-weight: 600;
        letter-spacing: .12em; text-transform: uppercase; color: rgba(255,255,255,.92);
        border: 1px solid rgba(255,255,255,.3); border-radius: 99px; padding: 9px 18px; }}
</style></head><body>
<div class="grid"></div>
<div class="tag">ML &amp; AI</div>
<div class="wrap">
  <div class="top">
    <div class="kicker">Global AI &amp; Robotics Hackathon 2026</div>
    <div class="title">SmogCast</div>
    <div class="rule"></div>
    <div class="sub">48-hour PM2.5 forecasts that say <b>what kind of smog day</b> is coming
    — combustion or stagnation.</div>
  </div>
  <div class="bottom">
    <div class="stats">
      <div class="stat"><b>+7.5%</b><span>vs persistence, 24 h</span></div>
      <div class="stat"><b>90.6%</b><span>episodes caught</span></div>
      <div class="stat"><b>4 cities</b><span>held-out 2026</span></div>
    </div>
    <div class="split">
      <div class="lbl">2026 episode days, by type</div>
      <div class="bar"><i class="c1" style="width:72.6%"></i><i class="c2" style="width:24.8%"></i><i class="c3" style="width:2.6%"></i></div>
      <div class="keys"><span><b>72.6%</b> combustion</span><span><b>24.8%</b> stagnation</span></div>
    </div>
  </div>
</div>
<div class="foot"><b>Umar Akhtar</b> · solo · github.com/umar-akhtar-designer/smogcast</div>
<div class="card">
  <img src="{fig}">
  <div class="cap">Lahore, January–December 2026 — a year the model never saw in training.</div>
</div>
</body></html>
"""


def photo_html(bg: Path) -> str:
    return f"""<!doctype html><html><head><meta charset='utf-8'><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
        color: #fff; position: relative; }}
.bg {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.scrim {{ position: absolute; inset: 0;
  background: linear-gradient(96deg, rgba(7,10,15,.95) 0%, rgba(7,10,15,.9) 38%,
    rgba(7,10,15,.62) 60%, rgba(7,10,15,.12) 82%, rgba(7,10,15,0) 100%); }}
.wrap {{ position: absolute; inset: 0; padding: 76px 82px; display: flex;
         flex-direction: column; }}
.kicker {{ font-size: 17px; letter-spacing: .18em; text-transform: uppercase;
           color: rgba(255,255,255,.66); font-weight: 600; }}
.title {{ font-size: 168px; line-height: .94; letter-spacing: -.05em; font-weight: 700;
          margin: 30px 0 0; }}
.rule {{ width: 116px; height: 7px; background: #2f8bff; border-radius: 4px; margin: 28px 0 26px; }}
.sub {{ font-size: 34px; line-height: 1.36; color: rgba(255,255,255,.80); max-width: 760px; }}
.sub b {{ color: #fff; font-weight: 600; }}
.stats {{ margin-top: auto; display: flex; gap: 54px; align-items: flex-end; }}
.stat b {{ display: block; font-size: 50px; letter-spacing: -.03em; line-height: 1;
           font-variant-numeric: tabular-nums; }}
.stat span {{ display: block; font-size: 18px; color: rgba(255,255,255,.62); margin-top: 7px; }}
.tag {{ position: absolute; top: 70px; right: 76px; font-size: 17px; font-weight: 600;
        letter-spacing: .1em; text-transform: uppercase; color: rgba(255,255,255,.9);
        border: 1px solid rgba(255,255,255,.34); border-radius: 99px; padding: 10px 20px; }}
</style></head><body>
<img class="bg" src="{bg.as_uri()}">
<div class="scrim"></div>
<div class="tag">Machine Learning &amp; AI</div>
<div class="wrap">
  <div class="kicker">Global AI &amp; Robotics Hackathon 2026</div>
  <div class="title">SmogCast</div>
  <div class="rule"></div>
  <div class="sub">48-hour PM2.5 forecasts for four Punjab cities that say
  <b>what kind of smog day</b> is coming — combustion or stagnation.</div>
  <div class="stats">
    <div class="stat"><b>+7.5%</b><span>vs persistence, 24 h</span></div>
    <div class="stat"><b>90.6%</b><span>of episodes caught</span></div>
    <div class="stat"><b>4 cities</b><span>3 years, held-out 2026</span></div>
  </div>
</div>
</body></html>
"""


def main() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    if len(sys.argv) > 1:
        bg = Path(sys.argv[1])
        if not bg.exists():
            sys.exit(f"background not found: {bg}")
        body, label = photo_html(bg), "photo"
    else:
        body, label = chart_html(), "chart"

    html = BUILD / f"thumb_{label}.html"
    html.write_text(body)
    png = ROOT / "submission" / "thumbnail.png"
    subprocess.run([
        CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars",
        "--allow-file-access-from-files", "--force-device-scale-factor=1",
        f"--window-size={W},{H}", "--virtual-time-budget=6000",
        f"--screenshot={png}", html.as_uri(),
    ], check=True, capture_output=True, text=True)
    jpg = ROOT / "submission" / "thumbnail.jpg"
    subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "88",
                    str(png), "--out", str(jpg)], check=True, capture_output=True)
    print(f"[{label}] wrote {png.relative_to(ROOT)} ({png.stat().st_size/1024:.0f} KB)")
    print(f"[{label}] wrote {jpg.relative_to(ROOT)} ({jpg.stat().st_size/1024:.0f} KB)")


if __name__ == "__main__":
    main()
