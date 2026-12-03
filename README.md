# PDF Unlocker

PDF Unlocker is an offline, cross-platform desktop application for removing
PDF encryption using passwords supplied by the user. It is intended for
documents users are authorized to access.

The project has completed milestones M0–M5. The Qt desktop application
supports selecting PDF files and folders, managing session-only passwords,
and unlocking PDFs in a responsive background batch with progress,
cancellation, and per-file results. Passwords are never saved in settings.
Executable packaging and cross-platform release work are planned for M6.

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
