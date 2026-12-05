# garden-measure

A tool that measures a garden, designs its irrigation, and produces a quote.
Built in stages: a Python prototype first (Stage 1), then a phone app (Stage 2).

## Stages
- **Stage 1 — Python prototype** (`prototype/`). All calculation logic lives here and is proven correct before any app work starts.
- **Stage 2 — Phone app** (`app/`). Added only after the prototype's results match field measurements. Platform (iOS or Android) not yet decided.

The step-by-step build plan is in `docs/build-guide.md` (13 steps). Follow it in order.

## Layout
| Path | Purpose |
|---|---|
| `prototype/geometry/` | Length, area, slope, plane fitting, polygon tests (inside, corner angles, touching) |
| `prototype/irrigation/` | Sprinkler heads (layout on rectangles and lawns of any shape), zones, Hazen-Williams friction loss, pressure check |
| `prototype/quote/` | Price list loading, bill of materials, PDF quote |
| `prototype/export/` | DXF, SVG plan and CSV export |
| `prototype/tests/` | Tests against hand-verified cases |
| `data/sample-sites/` | Captured test gardens (JSON) |
| `data/price-lists/` | Example price catalogs (CSV) |
| `data/field-tests/` | Tape-measured gardens as CSV corner points, for `python -m prototype.field_test` |
| `prototype/field_test.py` | Prints side lengths, slopes, perimeter, area and best-fit ground plane from a field-test CSV (`--language es` for Spanish) |
| `prototype/cli.py` | `--help` text and argparse's own error messages in English and Spanish for both commands; parse with `parse_args(parser, argv, language)` |
| `prototype/messages.py` | Error messages in English and Spanish; raise `InputError(code, **values)` for bad input |
| `prototype/site.py` | Reads and checks a site JSON file (format in its docstring) |
| `prototype/run_site.py` | End to end: site file + price list -> design, pressure check, quote PDF (plan on its last page), SVG plan, DXF, CSVs in `output/` |
| `docs/accuracy-log.csv` | Field-test results: app measurement vs tape measure |
| `app/` | Phone app (Stage 2) |

## Rules
- Every calculation must have a test in `prototype/tests/` whose expected value was worked out by hand. Write down where the expected value came from in the test (a comment or docstring).
- State units everywhere: in function names, parameters or docstrings. Use metric (m, m², L/min, bar/kPa) internally.
- Keep geometry, irrigation, quote and export separate: irrigation and quote take geometry results as input; they don't recompute them.
- Record every field test in `docs/accuracy-log.csv`. Don't change a calculation to fit one field result without noting it there.
- Sample data in `data/` is test input: don't edit it to make a test pass.

## Environment
- Python virtual environment in `.venv` — activate with `.\.venv\Scripts\Activate.ps1` (Windows PowerShell).
- Lint/format with Ruff. Run tests with `python -m pytest prototype/tests`.
- The project folder is inside OneDrive; `.venv` is git-ignored and should not be synced if it causes problems.
