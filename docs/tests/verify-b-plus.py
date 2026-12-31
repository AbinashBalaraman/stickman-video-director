"""Keep installed B11–B15 routes, sample pairs and the gallery in sync."""
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills/directing-stickman-videos"
HOME = (ROOT / "docs/site/index.html").read_text(encoding="utf-8")
BASE = "https://doorlessai.github.io/stickman-video-director/"
CDN = "https://cdn.jsdelivr.net/gh/doorlessai/stickman-video-director@"


def config(name):
    return json.JSONDecoder().raw_decode(HOME.split(f"const {name}=", 1)[1])[0]


films = {film["key"]: film for film in config("films")}
order = HOME.split('const order="', 1)[1].split('"', 1)[0].split()
assert len(order) == len(set(order)) and set(order) == set(films)
readmes = [ROOT / "README.md", *sorted((ROOT / "docs/i18n").glob("README.*.md"))]
assert len(readmes) == 10
for number in range(11, 16):
    style = f"B{number}"
    stem = style.lower()
    assert films[style]["src"] == f"{stem}/{stem}-1.mp4"
    assert style in config("sources") and len(config("styles")[style]) == 2
    for locale, labels in config("strings").items():
        if locale not in ("en", "zh"):
            assert labels["styles"][style], (style, locale)
    for ratio in ("16:9", "9:16"):
        info = json.loads(subprocess.check_output([
            "node", "scripts/autopilot.mjs", "style-check", "--style", style, "--ratio", ratio
        ], cwd=SKILL))
        assert (info["style"], info["ratio"]) == (style, ratio)
        assert Path(info["guide"]).resolve() == SKILL / f"references/{stem}-run.md"
        assert Path(info["example"]).is_dir() and Path(info["workflow"]).is_file()
    for path in readmes:
        text = path.read_text(encoding="utf-8")
        hero = text.split(f"<!-- {stem}:hero:start -->")[1].split(f"<!-- {stem}:hero:end -->")[0]
        section = text.split(f"<!-- {stem}:section:start -->")[1].split(f"<!-- {stem}:section:end -->")[0]
        images = re.findall(r'<img src="([^"]+)"', section)
        assert len(images) == 2 and re.findall(r'<img src="([^"]+)"', hero) == images[:1], path
        assert re.findall(r'<a href="([^"]+\.mp4)">', section) == [
            f"{BASE}{stem}/{stem}-{n}.mp4" for n in (1, 2)
        ], path
        for n, url in enumerate(images, 1):
            gif = f"assets/readme/previews/{stem}-{n}.gif"
            assert re.fullmatch(re.escape(CDN) + r"[a-f0-9]{40}/" + re.escape(gif), url), path
            assert (ROOT / gif).is_file(), gif
        assert config("sources")[style] in section, (style, path)
print("B11–B15: 10 native routes, paired samples in 10 languages and gallery links OK.")
