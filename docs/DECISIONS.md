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

## M6

- Build PyInstaller artifacts on their native operating system and
  architecture; no cross-compilation is assumed.
- Use a Windows one-file GUI executable and macOS/Linux application
  distributions with their native bundled libraries. Keep Qt and pikepdf
  resources inside the artifact and emit dependency notices alongside it.
- Generate `.ico` and `.icns` files from the existing SVG during the build so
  the source icon remains the single artwork source.
- License PDF Unlocker project code under MIT. Third-party dependency terms
  remain separate; packaging builds are validation artifacts, not authorization
  to redistribute the application until those terms are reviewed.
