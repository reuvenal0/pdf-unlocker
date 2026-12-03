# Release status

Version `0.1.0` is in release-candidate preparation. The desktop workflow
and native Windows and Linux packages have passed local verification. The
release workflow is configured for four targets and awaits its first hosted
packaging run.

## Verified

| Check | Result |
|---|---|
| Windows 11 x64, Python 3.12.10 | 144 tests passed. The build passed the native packaged smoke test with Python removed from `PATH`. |
| Ubuntu 22.04 x64, Python 3.12.16 | 143 tests passed and the Windows junction test was skipped. The extracted archive passed its X11 smoke test in a fresh container without system Python. |
| Coverage | 90% overall and 92% core, with branch coverage enabled |
| Development and workflow checks | Ruff lint and format, mypy, pip check, and actionlint passed. A wheel built with setuptools 77.0.1. |
| Initial hosted CI | Windows, Ubuntu and Apple Silicon passed. Intel macOS could not install pikepdf because its source build required qpdf headers. |

Integration tests exercise encrypted PDFs with empty, Unicode, and whitespace
passwords. They check source integrity, output collision protection,
cancellation and cleanup, and preservation of metadata, bookmarks,
attachments, and form fields.

The Intel CI and release jobs now build qpdf before installing pikepdf. Intel
branch CI also builds and smoke-tests the extracted application package.

## Remaining before public distribution

- Run **Stage release** on the final candidate, including the Intel and
  Apple Silicon macOS builds.
- Check the staged packages on clean Windows and macOS desktops.
- Finish the third-party notices review and record the owner's signing
  and distribution decisions.

See the [release checklist](RELEASE.md) for the order and acceptance checks.
