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

Launch the desktop application with:

```powershell
python -m pdf_unlocker
```

On Ubuntu, install the Qt runtime libraries required by PySide6:

```bash
sudo apt-get update
sudo apt-get install --yes libegl1 libgl1
```

For headless GUI test runs, set `QT_QPA_PLATFORM=offscreen` (CI sets this
automatically).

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
checks. CI runs the project checks on Ubuntu with Python 3.12.

## Build a packaged application

Install the development dependencies, then run this command on the target
operating system and architecture:

```powershell
python packaging/build.py
```

The script invokes `packaging/pdf_unlocker.spec`, generates platform icons and
dependency notices, builds with PyInstaller, and runs the built application
with `--packaging-smoke-test`. The smoke test loads the Qt window resources and
unlocks a temporary synthetic encrypted PDF. Existing output artifacts are
never overwritten.

The native build creates a Windows x64 `.exe`, a macOS architecture-specific
`.zip`, or a Linux x64 `.tar.gz`. Do not build an architecture from a different
host. On Apple Silicon and Intel Macs, run the command on matching hardware to
produce the corresponding bundle. See [Release](RELEASE.md) for baselines,
system requirements, and signing/licensing limitations.
