# Decisions

## M0

- Use a `src` layout with setuptools package discovery and editable installs.
- Require Python 3.12 only (`>=3.12,<3.13`) and keep runtime dependencies
  separate from development tools.
- Use Ruff for linting and formatting, mypy for static checks, and pytest for
  infrastructure tests.
- Keep the placeholder startup independent of Qt and pikepdf until their
  functionality is introduced.
- Retain `unlock_pdfs.py` unchanged as a behavioral reference; exclude it from
  Ruff linting rather than changing legacy source during M0.
- Limit initial CI to Ubuntu and defer executable packaging and cross-platform
  release workflows.

## M3

- Keep all Qt-dependent presentation code in `pdf_unlocker.ui`; the file table
  calls the existing Qt-independent discovery service rather than duplicating
  filesystem traversal.
- Restrict `QSettings` to theme, recursive scanning, and window geometry.
  Passwords, input selections, and output paths remain session-only.
- Use Qt palettes for light and dark modes and defer to the platform palette
  and `QStyleHints.colorSchemeChanged` in system mode.
- Keep the Unlock button's M3 behavior limited to validation and an explicit
  notice; batch execution and worker lifecycle belong to M4.
