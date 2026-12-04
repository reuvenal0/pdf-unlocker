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
sudo apt-get install --yes libdbus-1-3 libegl1 libgl1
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

CI runs on Ubuntu 22.04 x64 with Python 3.12.16 and on Windows x64 and
Apple Silicon macOS with Python 3.12.10 for compatibility testing.
Use the same [wheel hash lock](../packaging/requirements-lock.txt) as CI.
Update the dependency constraints and wheel hashes together and review native
libraries separately.
To reproduce the Python environment in a fresh virtual environment, run:

```sh
python -m pip --isolated install --require-hashes --only-binary=:all: --no-deps --index-url https://pypi.org/simple -r packaging/requirements-lock.txt
python -m pip --isolated install --no-index --no-build-isolation --no-deps -e ".[dev]"
python -m pip check
```

### Verify the desktop workspace visually

- Launch on the native desktop and check Light and Dark at the default
  1120 × 720 size and the minimum 560 × 480 size. Switch to System and verify
  that the palette follows an OS appearance change where Qt reports it.
- Use synthetic PDFs with a long filename and multiple password entries.
  Check the empty and populated queue, the per-file status text and tooltips,
  and the password scroll area. Resize to confirm the inputs stay in place
  while the footer remains visible.
- Navigate with Tab and Shift+Tab and activate actions with the keyboard.
  Check that focus is visible. Run and cancel a synthetic batch, and check
  that the footer and summary reflect the result.
- For README screenshots, use synthetic filenames, a masked sample password,
  and a generic output path.

## Build a packaged application

Install the development dependencies, then run this command on the target
operating system and architecture:

```powershell
python packaging/build.py
```

The script invokes `packaging/pdf_unlocker.spec`, generates platform icons and
dependency notices, builds with PyInstaller, and runs the built application
with `--packaging-smoke-test`. For archives it launches the app from a fresh
extraction. Pass `--native-smoke` in a graphical session, or use `xvfb-run -a`
on Linux to test X11. The smoke test loads the Qt window resources and unlocks
a temporary synthetic encrypted PDF. Existing output artifacts are never
overwritten.

The native build creates a Windows x64 `.exe`, a macOS ARM64 `.zip`, or an
Ubuntu x64 `.tar.gz`. Build each artifact on its target operating system and
architecture. Publication requires the packaged process to report a stable
qpdf version of at least 12.4.3 and CPython 3.12.16 or later. See [Release](RELEASE.md) for baselines,
system requirements, and signing/licensing limitations.
