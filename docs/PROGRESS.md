# Release status

Version `0.1.0` is in release-candidate preparation for Windows x64, Apple
Silicon macOS, and Ubuntu x64. Packaging checks the qpdf library loaded by the
actual executable. The currently pinned pikepdf wheel leaves the security
gate blocked. The macOS 15 and Ubuntu 22.04 release jobs still need native
runner verification.

## Privacy and publication controls

- Native Windows checks passed with 169 tests and two POSIX-only skips.
  Ubuntu 24.04 WSL checks passed with 169 tests and two Windows-only skips.
  The extracted Linux smoke test reported qpdf 12.4.2 and exported no artifact.
- CI pins actions and Python wheel hashes, scans code and history for secrets,
  and reviews pull-request dependency changes. The package validation workflow
  has no artifact uploads.
- The release remains blocked on patched bundled qpdf, maintained CPython for
  all targets, platform verification, signing decisions, and distribution review.

## Release hardening verification

- Windows 11 x64, Python 3.12.10. The full suite passed with 161 tests
  and one POSIX-only test skipped. Ruff lint, Ruff format, strict mypy,
  and `pip check` passed.
- A temporary Windows executable passed the native Qt and synthetic PDF
  smoke test. The executable reported qpdf 12.4.2 and the release gate
  prevented it from reaching the publication directory.
- Ubuntu 24.04 under WSL, Python 3.12.3. The full suite passed with 160 tests
  and two Windows-only tests skipped. The extracted Linux package passed the
  offscreen Qt and PDF smoke test, reported qpdf 12.4.2, and was rejected by
  the release gate. The Ubuntu 22.04 X11 release runner is still pending.
- Both workflows passed actionlint. PyPI metadata showed compatible
  wheels for the applicable pinned dependencies on Windows x64, macOS
  ARM64, and Ubuntu 22.04 x64. Hosted release jobs remain to be run.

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


Integration tests exercise encrypted PDFs with empty, Unicode, and whitespace
passwords. They check source integrity, output collision protection,
cancellation and cleanup, and preservation of metadata, bookmarks,
attachments, and form fields.

## Remaining before public distribution

- Verify an upstream-patched qpdf and a maintained CPython build on all
  three targets. Run **Validate local package builds** on protected main.
- Keep artifact upload disabled until security and distribution approval.
- Rebuild and verify the redesigned workspace in the distribution packages
  on Windows, macOS, and Linux.
- Check the staged packages on clean Windows and macOS desktops.
- Finish the third-party notices review and record the owner's signing
  and distribution decisions.

See the [release checklist](RELEASE.md) for the order and acceptance checks.
