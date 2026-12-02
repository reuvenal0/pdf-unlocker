# PDF Unlocker

PDF Unlocker is an offline, cross-platform desktop application for removing
PDF encryption using passwords supplied by the user. It is intended for
documents users are authorized to access.

The project is currently at milestone M0: it contains installable project
infrastructure and a placeholder entry point. PDF processing and the graphical
interface are not implemented yet.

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
`source .venv/bin/activate`. See [Development](docs/DEVELOPMENT.md) for all
validation commands.
