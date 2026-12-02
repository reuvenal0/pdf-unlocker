# Project Progress

## M0 — Project Infrastructure

**Status:** Complete.

M0 establishes the Python package, development tooling, infrastructure tests,
project documentation, and Ubuntu CI. The `unlock_pdfs.py` reference script is
retained unchanged. PDF decryption, GUI behavior, and executable packaging are
not implemented.

### Local validation

All commands below ran in the project `.venv` with Python 3.12.10. Editable
installation completed without bypassing the declared `>=3.12,<3.13` requirement.

| Check | Result |
|---|---|
| `python --version` | Python 3.12.10 |
| `python -m pip install -e ".[dev]"` | Passed |
| `python -m pip check` | No broken requirements |
| PySide6 / pikepdf imports | Passed (6.12.1 / 10.18.3) |
| `python -m pdf_unlocker` | Passed |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Passed |
| `python -m mypy src` | Passed |
| `python -m pytest` | 6 passed |
| `python -m pytest --cov=pdf_unlocker --cov-report=term-missing` | 6 passed; 80% coverage |

### CI

The workflow YAML was parsed locally and is configured to run installation,
Ruff lint/format, mypy, and pytest with coverage on Ubuntu/Python 3.12. Remote
GitHub Actions execution has not been run or verified.
