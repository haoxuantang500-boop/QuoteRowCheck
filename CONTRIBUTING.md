# Contributing to QuoteRowCheck

Small, reproducible examples of missed rows, ambiguous prices and incorrect comparisons are especially valuable. Everything in a public issue must be fictional. Never attach an actual supplier quote, customer file, saved review or screenshot of live data. Draw the smallest table that shows the problem.

## Python setup

Run these commands in the repository root. The application ships with built browser assets. Use Python 3.12 for the OCR and browser tests.

```sh
uv sync --frozen --python 3.12 --extra test --extra ocr
uv run --no-sync python -m pytest -q --cov=quoterowcheck
uv run --no-sync ruff check quoterowcheck tests scripts benchmarks
uv run --no-sync ruff format --check quoterowcheck tests scripts benchmarks
uv run --no-sync quoterowcheck serve
```

For core-only development, omit `--extra ocr` and run `uv run --no-sync python -m pytest -q -m "not ocr"`. Use the separate [tutorial](tutorial/README.md) for a smaller first exercise.

## Frontend setup

Use Node.js 24 and the pnpm version in [package.json](frontend/package.json). From the repository root, keep the Python server running on port 8765 for development. Open a second terminal and run

```sh
pnpm --dir frontend install --frozen-lockfile --ignore-scripts
pnpm --dir frontend dev
```

The Vite proxy targets the loopback server. For a production build and end-to-end tests, run

```sh
pnpm --dir frontend build
pnpm --dir frontend demo
uv run --no-sync python scripts/build_demo.py
pnpm --dir frontend exec playwright install chromium
uv run --no-sync pnpm --dir frontend test:e2e
```

Playwright starts a separate server on port 8876. Leave it free. A local Chromium executable can be selected through `CHROMIUM_PATH`. If the machine has no OCR installation, the OCR browser test will skip. Generating the offline tour requires the OCR extra.

- Edit `frontend/src` and rebuild `quoterowcheck/static`. The latter is packaged with the wheel.
- The root `index.html` embeds the tour, three documents, preview images, reports, font files and notices. The build script runs the real extraction and check functions. Regenerate the tour when changing example data or the review display.
- Run `node frontend/screenshots.mjs` from the root with the full app on port 8765 to regenerate the documentation images. The script opens a new browser context and uses bundled fictional samples.
- If a bundled third-party asset changes, update [the notices](NOTICE.md).

## Test a parsing change

1. Add a regression test using a short fictional table. Include a similar case where the old behavior should stay.
2. Verify extracted values, page or row references, warnings and the signed difference. Check that missing values cannot silently become zero.
3. For number formats, test both text and native Excel numbers. For comparisons, reorder lines, repeat a key and include at least one unchanged control.
4. Run the [measurement suite](benchmarks/README.md) when changing recognition or layout. Report missed rows and false alarms alongside successes. Keep reference values independent of the application.
5. For user interface changes, test desktop and narrow layouts and ensure review notes and exports still survive a round trip.

[The architecture guide](docs/architecture.md) explains where each rule lives. The [walkthrough](docs/walkthrough.md) gives expected results for the default cases.

## Preview the public site

The [public website](https://haoxuantang500-boop.github.io/QuoteRowCheck/) is static. The home page loads the video on demand. The demo runs with bundled fictional examples. Real document processing stays in the local Python app.

Use the [example video](https://haoxuantang500-boop.github.io/QuoteRowCheck/assets/QuoteRowCheck-demo.mp4) or a local copy of the same recording. Build the site into an empty directory and preview the same path prefix used in production.

```sh
python scripts/build_pages.py --video /path/to/QuoteRowCheck-demo.mp4 --out build/preview/QuoteRowCheck
python -m http.server 8000 --bind 127.0.0.1 --directory build/preview
```

Open [the site preview](http://127.0.0.1:8000/QuoteRowCheck/) and check the three demo links, PDF and Excel downloads, story video and mobile navigation. Only the staged directory belongs on the `gh-pages` branch. Do not publish the working directory, a local environment or user documents.

## Before a release

Run `uv lock --check`, the Python and browser suites, and `uv build`. Install the wheel in an empty environment and run the CLI from outside the source directory. Extract a clean source archive and check that the launcher and offline tour also work without development tools. Ship only fictional examples. Do not commit environment folders, user exports or local logs.
