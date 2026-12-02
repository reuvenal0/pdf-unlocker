# Development

Use Python 3.12 and an editable installation. Package installation exposes
`src/pdf_unlocker` without a manually configured `PYTHONPATH`.

## Setup

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

macOS or Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## Run and validate

```powershell
python -m pdf_unlocker
ruff check .
ruff format --check .
mypy src
pytest
pytest --cov=pdf_unlocker --cov-report=term-missing
```

Ruff excludes the retained `unlock_pdfs.py` reference script from linting and
formatting, and leaves the existing master implementation plan out of format
checks. These files remain unchanged in M0. CI runs the project checks on Ubuntu
with Python 3.12.
