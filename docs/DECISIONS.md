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
