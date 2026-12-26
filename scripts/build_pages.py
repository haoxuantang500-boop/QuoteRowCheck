"""Stage the public Pages site in a fresh folder using only known public assets."""

import argparse
import base64
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOVIE = "QuoteRowCheck-demo.mp4"


def stage(target: Path, video: Path) -> None:
    if target.exists() and any(target.iterdir()):
        raise ValueError("Choose an empty site directory.")
    if not video.is_file() or video.suffix.lower() != ".mp4":
        raise ValueError("Provide the 45-second example tour MP4.")
    source = ROOT / "index.html"
    demo = source.read_text(encoding="utf-8")
    hit = re.search(r'id="demo-data">(.*?)</script>', demo, re.S)
    if not hit:
        raise ValueError("Run scripts/build_demo.py before building the site.")
    materials = json.loads(hit[1])["materials"]
    quotes = materials["report"]
    errors = [(r["page"], r["gap"]) for r in quotes["rows"] if r["status"] == "mismatch"]
    if errors != [(1, "25.00"), (2, "-25.00")] or quotes["summary"]["quoted"] != "1486.10":
        raise ValueError("Update the landing page figures for this sample first.")

    assets = target / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    (target / ".nojekyll").touch()
    (target / "demo").mkdir()
    for filename in ("site.js", "site.css", "index.html"):
        shutil.copyfile(ROOT / "website" / filename, target / filename)
    shutil.copyfile(source, target / "demo" / "index.html")
    shutil.copyfile(ROOT / "frontend/public/logo.svg", assets / "logo.svg")
    shutil.copyfile(ROOT / "benchmarks/results.json", assets / "results.json")
    shutil.copyfile(ROOT / "docs/images/review.png", assets / "review.png")
    shutil.copyfile(video, assets / MOVIE)
    (font,) = (ROOT / "quoterowcheck/static/assets").glob("dm-sans-latin-wght-*.woff2")
    shutil.copyfile(font, assets / "dm-sans.woff2")
    # The landing page only needs the first two page images from the fictional quote.
    for index, image in enumerate(materials["previews"][:2], 1):
        jpg = base64.b64decode(image.removeprefix("data:image/jpeg;base64,"), validate=True)
        (assets / f"page-{index}.jpg").write_bytes(jpg)
    notice = "\n\n".join(
        (ROOT / name).read_text(encoding="utf-8")
        for name in ("LICENSE", "NOTICE.md", "frontend/public/THIRD-PARTY.txt")
    )
    (assets / "licenses.txt").write_text(notice, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=ROOT / "build/pages")
    args = parser.parse_args()
    try:
        stage(args.out, args.video)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"Staged the public demo in {args.out}")
