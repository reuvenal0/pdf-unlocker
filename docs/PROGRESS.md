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

An Ubuntu CI run failed during pytest-qt initialization because
`libEGL.so.1` was unavailable when importing `PySide6.QtGui`. The workflow now
installs Ubuntu's `libegl1` and `libgl1` packages and sets
`QT_QPA_PLATFORM=offscreen` for headless testing. It retains all validation
steps on Ubuntu/Python 3.12. The fix is pending a remote GitHub Actions rerun;
success has not yet been verified.
