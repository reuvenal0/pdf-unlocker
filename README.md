# PDF Unlocker

PDF Unlocker is an offline, cross-platform desktop application for removing
PDF encryption using passwords supplied by the user. It is intended for
documents users are authorized to access.

Milestones M0–M5 are complete; M6 adds native PyInstaller packaging. The Qt
desktop application supports selecting PDF files and folders, managing
session-only passwords, and unlocking PDFs in a responsive background batch
with progress, cancellation, and per-file results. Passwords are never saved
in settings. The Windows x64 executable build is validated on Windows 11;
macOS and Linux packaging is configured but unverified. No public release is
available; third-party distribution review must be completed before artifacts
can be distributed. The project code is licensed under MIT; third-party
components retain their own licenses and obligations.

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

## Packaging

Build for the current operating system and architecture with
`python packaging/build.py`. The build is smoke-tested before its artifact is
written to `dist/`; it does not cross-compile. See
[Release](docs/RELEASE.md) for platform support and distribution limitations.

## License

PDF Unlocker project code is available under the [MIT License](LICENSE).
This license does not apply to third-party components; see
[Release](docs/RELEASE.md) before redistributing packaged applications.
