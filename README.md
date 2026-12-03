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
