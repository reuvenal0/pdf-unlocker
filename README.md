# PDF Unlocker

PDF Unlocker is an offline, cross-platform desktop application for removing
PDF encryption using passwords supplied by the user. It is intended for
documents users are authorized to access.

The project has completed milestones M0–M3 and now includes a Qt desktop
interface for selecting PDF files and folders, managing a session-only
password list, choosing an output directory, and setting the application
theme. The interface and input validation are available in M3; connecting the
Unlock action to background batch processing is planned for M4.

## Development setup

Requires Python 3.12.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pdf_unlocker
```

On macOS or Linux, activate the environment with
`source .venv/bin/activate`. The application opens its desktop window. See
[Development](docs/DEVELOPMENT.md) for validation commands and
[Progress](docs/PROGRESS.md) for milestone status.
