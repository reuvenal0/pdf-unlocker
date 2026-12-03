# PDF Unlocker — Agent Instructions

## Project Overview

PDF Unlocker is an offline, cross-platform Python desktop
application for removing PDF encryption using user-provided
passwords.

## Technology Stack

- Python 3.12
- PySide6
- pikepdf
- pytest
- Ruff
- mypy
- PyInstaller

## Engineering Rules

- Write all code and documentation in English.
- Keep the core logic independent of the GUI.
- Maintain Windows, macOS, and Linux compatibility.
- Never modify original PDF files.
- Never overwrite existing output files.
- Never persist or log passwords.
- Use pathlib for filesystem operations.
- Add tests for behavioral changes.
- Prefer simple and maintainable implementations.
- Do not introduce unnecessary dependencies.

## Workflow

Before implementing a task:

1. Read docs/ARCHITECTURE.md and docs/SECURITY.md.
2. Read docs/PROGRESS.md and consult docs/RELEASE.md for packaging work.
3. Inspect relevant source files.
4. Identify requirements and edge cases.

After implementing a task:

1. Run relevant tests.
2. Run linting and formatting checks.
3. Review the changes.
4. Update docs/PROGRESS.md.
5. Report actual results and limitations.

## Safety

- Do not commit secrets or personal documents.
- Do not delete unrelated files.
- Do not push changes without authorization.
- Do not claim that unexecuted tests passed.
