# Release status

Version `0.1.0` is in release-candidate preparation. Windows and Linux
packages have passed local verification, and the Intel macOS package passed
its hosted CI smoke test. The all-platform release staging workflow awaits
its first run.

## Password panel update

- Password rows show their position in the list and renumber after removal.
  Optional nicknames are cleared with their rows.
- Passwords and nicknames stay available between batches until cleared or
  the app closes. Verified that a second batch can unlock the same PDF with
  the retained password and that cancellation and worker failures keep the
  entries available.
- All 152 tests passed on Windows with hard-link and junction creation
  available. The UI tests verify tab order from **Add Password** and
  **Clear Passwords** through the numbered rows. Ruff lint, Ruff format, and
  mypy passed.
- Checked that the password controls fit at 1120 × 720, 1000 × 720, and
  560 × 480 in Light and Dark themes. macOS and Linux were not retested for
  this update.

## Output permission handling verified

The [known issues](../README.md#known-issues) section records an intermittent
OneDrive output failure reported on Windows 11 and the local-folder workaround.

- All 151 tests passed with the native Windows Qt backend and Windows
  hard-link creation available. Ruff lint, Ruff format, and mypy passed.
- Simulated output permission denials during directory scanning,
  temporary-file creation, and final publication. Verified the Windows
  guidance in the batch summary and status tooltip, and temporary-file cleanup
  when publication was denied.

## Desktop redesign verified

- Windows 11 x64, Python 3.12.10. All 148 tests passed with the native
  Windows Qt backend and with Windows hard-link creation available.
- Ruff lint, Ruff format, and mypy passed. The Qt tests cover reflow,
  keyboard order, system appearance changes, and batch footer transitions.
- Reviewed the running app at 1120 × 720 and 560 × 480 in both themes using
  synthetic files, long filenames, and multiple password rows. Checked
  keyboard focus and the progress and completion states.

## Earlier candidate verification

| Check | Result |
|---|---|
| Windows 11 x64, Python 3.12.10 | 144 tests passed. The build passed the native packaged smoke test with Python removed from `PATH`. |
| Ubuntu 22.04 x64, Python 3.12.16 | 143 tests passed and the Windows junction test was skipped. The extracted archive passed its X11 smoke test in a fresh container without system Python. |
| Coverage | 90% overall and 92% core, with branch coverage enabled |
| Development and workflow checks | Ruff lint and format, mypy, pip check, and actionlint passed. A wheel built with setuptools 77.0.1. |
| Hosted CI | The source suite passed on Windows, Ubuntu, and both macOS architectures. The extracted Intel macOS package passed its native smoke test. [GitHub Actions](https://github.com/reuvenal0/pdf-unlocker/actions/runs/47193462157) |

Integration tests exercise encrypted PDFs with empty, Unicode, and whitespace
passwords. They check source integrity, output collision protection,
cancellation and cleanup, and preservation of metadata, bookmarks,
attachments, and form fields.

The Intel CI and release jobs now build qpdf before installing pikepdf. Intel
branch CI also builds and smoke-tests the extracted application package.

## Remaining before public distribution

- Run **Stage release** on the final candidate, including the Intel and
  Apple Silicon macOS builds.
- Rebuild and verify the redesigned workspace in the distribution packages
  on Windows, macOS, and Linux.
- Check the staged packages on clean Windows and macOS desktops.
- Finish the third-party notices review and record the owner's signing
  and distribution decisions.

See the [release checklist](RELEASE.md) for the order and acceptance checks.
