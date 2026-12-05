# garden-measure

Measure a garden, design its irrigation system, and produce a quote.

- **Stage 1:** Python prototype in `prototype/`
- **Stage 2:** Phone app in `app/`

See `docs/build-guide.md` for the build plan and `CLAUDE.md` for project rules.

## Setup (Windows)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m pytest prototype/tests
```

## Field tests
Measure the garden's corners with a tape (see `prototype/field_test.py` for the CSV
format), save them as a CSV in `data/field-tests/`, then run:
```powershell
python -m prototype.field_test data/field-tests/example-garden.csv
```
Compare each side length with the tape and log the results in `docs/accuracy-log.csv`.
Add `--language es` for the report, any errors (including command-line mistakes)
and `--help` in Spanish.

## Design and quote a garden
Describe the garden in a site file (see `data/sample-sites/example-garden.json`;
the format is documented in `prototype/site.py`), then run:
```powershell
python -m prototype.run_site data/sample-sites/example-garden.json --prices data/price-lists/example-prices.csv
```
Lawns are rectangles (`x_m`, `y_m`, `width_m`, `length_m`) or any shape, given by its
`corners` in order around the edge (see `data/sample-sites/l-shaped-garden.json`).
It prints a summary with a pressure check per zone and writes `quote.pdf` (with the
plan drawn on its last page), `plan.svg` (opens in a browser), `plan.dxf` (for CAD),
`heads.csv` and `bom.csv` to `output/<site name>/`. Add `--semicolons` for CSVs that open
directly in Excel set to Spanish. For a quote in Spanish (labels, `$ 1.234,50`,
`04/12/2026`), set `"language": "es"` in the site file's `quote` section; both CSVs
(column names, units and totals rows), the printed summary, error messages, `--help` and command-line mistakes such as a missing `--prices` (when
given the site file) follow it too (errors fall back to English when the site file can't be read as JSON). Add `"cuit"` (check digit is
verified) and `"logo"` (PNG or JPG, path relative to the site file) there to put them in
the quote header. Exit code 2 means a zone failed its check: fix the
design before sending the quote.
