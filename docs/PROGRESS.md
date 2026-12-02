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

## M1.4 — Output Verification and Error Handling

**Status:** Complete.

Outputs are reopened without a password before publication and must be nonempty,
unencrypted, and have the source page count. Verification, parse, and I/O
failures return controlled messages; failures clean temporary output, and only
verified files are published.

### Local validation at the M1.4 checkpoint

All commands below ran in the project `.venv` with Python 3.12.10.

| Check | Result |
|---|---|
| `python -m pytest tests/unit -q` | 48 passed |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Passed |
| `python -m mypy src` | Passed |

## M1.2 — PDF Authentication

**Status:** Complete.

The engine now detects unencrypted inputs, checks unique candidate passwords in
order without normalization, stops on the first successful authentication, and
classifies wrong passwords, malformed PDFs, unsupported encryption, and I/O
failures with controlled messages. Password values and provider exception text
are not included in results.

## M1.3 — Safe Output Generation

**Status:** Complete.

The engine writes to a restrictive temporary file in the output directory and
publishes with same-directory `os.link`, which fails rather than overwriting an
existing destination. Source aliases and destination symlinks are rejected.
Temporary files are cleaned on expected output failures. Output verification
and final error handling remain M1.4.

### Local validation at the M1.3 checkpoint

All commands below ran in the project `.venv` with Python 3.12.10.

| Check | Result |
|---|---|
| `python -m pytest` | 41 passed |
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

## M1.1 — Domain Models and Engine Contracts

**Status:** Complete.

M1.1 establishes the typed file status enum, immutable slotted processing result,
and `unlock_pdf` engine contract. An `UNLOCKED` result requires a destination,
and error text is excluded from the result's representation. Error messages must
be controlled and sanitized; the model cannot validate their contents, so the
future PDF engine must map exceptions to safe messages without propagating raw
exception text or passwords. PDF processing behavior is not implemented yet.

### Local validation

All commands below ran in the project `.venv` with Python 3.12.10.

| Check | Result |
|---|---|
| `python -m pytest tests/unit/test_models.py tests/unit/test_pdf_engine.py` | 12 passed |
| `python -m pytest --cov=pdf_unlocker --cov-report=term-missing` | 18 passed; 93% total coverage (models 100%, engine 75%; engine implementation remains deferred) |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Passed |
| `python -m mypy src` | Passed |
