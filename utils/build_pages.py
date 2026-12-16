#!/usr/bin/env python3
"""Build the public GitHub Pages artifact in a fresh _site directory."""

import gzip
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"

# Only these exports are public. Never publish dummy-data/ wholesale.
COHORTS = {
    "GBR_UU": "2026-05-02T11_42_13.931Z",
    "USA_HK": "2026-07-04T11_42_13.931Z",
    "USA_MU": "2026-03-14T11_42_13.931Z",
}


def public_files():
    yield "BEL_ST-Study-Data-2026-02-19T10_42_15.497Z.json"
    for site, timestamp in COHORTS.items():
        yield f"{site}-Study-Data-synthetic.json"
        for kind in ("companion-task-status", "completeness-status", "engagement-period"):
            yield f"{site}-{kind}-{timestamp}.json"


def main():
    explorer = (ROOT / "explorer.html").read_text(encoding="utf-8")
    marker = "<!-- Pages dummy data -->"
    if explorer.count(marker) != 1:
        raise ValueError("Expected one dummy data button location in explorer.html")

    SITE.mkdir()  # Refuse to include stale files from an earlier build.
    data = SITE / "dummy-data"
    data.mkdir()
    files = list(public_files())
    size = 0
    for name in files:
        source = ROOT / "dummy-data" / name
        if source.is_symlink():
            raise ValueError(f"Refusing to publish a symlink: {source}")
        compressed = gzip.compress(source.read_bytes(), compresslevel=6, mtime=0)
        size += (data / (name + ".gz")).write_bytes(compressed)

    button = (
        f'<button type="button" class="doclink" id="load-dummy" data-files="{" ".join(files)}">'
        f'Load dummy data ({size / 1024**2:.1f} MiB)</button>'
    )
    (SITE / "explorer.html").write_text(explorer.replace(marker, button), encoding="utf-8")
    shutil.copyfile(SITE / "explorer.html", SITE / "index.html")
    shutil.copyfile(ROOT / "codebook.html", SITE / "codebook.html")


if __name__ == "__main__":
    main()
