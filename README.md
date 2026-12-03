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
