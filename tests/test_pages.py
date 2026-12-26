"""The public site is a small, explicit subset of the project tree."""

import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from scripts.build_pages import MOVIE, stage


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        for name, ref in attrs:
            if ref and name in ("src", "href"):
                self.refs.append(ref)


def test_public_pages_have_only_sample_assets(tmp_path: Path):
    video = tmp_path / "sample.mp4"
    video.write_bytes(b"test video")
    site = tmp_path / "public"
    stage(site, video)

    expected = {"index.html", "demo/index.html", "site.js", "site.css", ".nojekyll"}
    expected.update(
        "assets/" + s
        for s in [
            "logo.svg",
            "page-1.jpg",
            "page-2.jpg",
            "licenses.txt",
            "results.json",
            "review.png",
            "dm-sans.woff2",
            MOVIE,
        ]
    )
    assert {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()} == expected
    links = Links()
    links.feed((site / "index.html").read_text(encoding="utf-8"))
    assert "demo/" in links.refs
    assert (
        "https://github.com/haoxuantang500-boop/QuoteRowCheck/issues/new?template=demo-feedback.yml"
        in links.refs
    )
    for link in links.refs:
        parsed = urlsplit(link)
        if parsed.netloc:
            assert parsed.scheme == "https"
            assert parsed.netloc in {"github.com", "haoxuantang500-boop.github.io"}
        elif parsed.path:
            target = site / parsed.path
            assert (target / "index.html" if target.is_dir() else target).is_file(), link
    assert (site / "assets/page-1.jpg").read_bytes()[:2] == b"\xff\xd8"
    assert (site / "assets" / MOVIE).read_bytes() == video.read_bytes()
    assert (
        json.loads((site / "assets/results.json").read_text(encoding="utf-8"))["ocr"]["totals"]["tp"]
        == 24
    )
    with pytest.raises(ValueError, match="empty"):
        stage(site, video)
