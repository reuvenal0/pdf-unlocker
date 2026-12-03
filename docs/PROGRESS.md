# Project Progress

## M0 — Project Infrastructure

**Status:** Complete.

M0 establishes the Python package, development tooling, infrastructure tests,
project documentation, and Ubuntu CI. The `unlock_pdfs.py` reference script is
retained unchanged. PDF decryption, GUI behavior, and executable packaging are
not implemented.

### Local validation

All commands below ran in the project `.venv` with Python 3.12.10. Editable
installation completed without bypassing the declared `>=3.12,<3.13` requirement.

| Check | Result |
|---|---|
| `python --version` | Python 3.12.10 |
| `python -m pip install -e ".[dev]"` | Passed |
| `python -m pip check` | No broken requirements |
| PySide6 / pikepdf imports | Passed (6.12.1 / 10.18.3) |
| `python -m pdf_unlocker` | Passed |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Passed |
| `python -m mypy src` | Passed |
| `python -m pytest` | 6 passed |
| `python -m pytest --cov=pdf_unlocker --cov-report=term-missing` | 6 passed; 80% coverage |

### CI

An Ubuntu CI run failed during pytest-qt initialization because
`libEGL.so.1` was unavailable when importing `PySide6.QtGui`. The workflow now
installs Ubuntu's `libegl1` and `libgl1` packages and sets
`QT_QPA_PLATFORM=offscreen` for headless testing. It retains all validation
steps on Ubuntu/Python 3.12. The M1 branch's push and pull-request CI runs
subsequently passed on Ubuntu.

## M1.1 — Domain Models and Engine Contracts

**Status:** Complete.

M1.1 establishes the typed file status enum, immutable slotted processing result,
and `unlock_pdf` engine contract. An `UNLOCKED` result requires a destination,
attempt counts cannot be negative, and error text is excluded from the result's
representation. Error messages must be controlled and sanitized; the model
cannot validate their contents, so the PDF engine maps exceptions to safe
messages before constructing results.

### Local validation at the M1.1 checkpoint

| Check | Result |
|---|---|
| `python -m pytest tests/unit/test_models.py tests/unit/test_pdf_engine.py` | 12 passed |
| `python -m pytest --cov=pdf_unlocker --cov-report=term-missing` | 18 passed; 93% total coverage |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Passed |
| `python -m mypy src` | Passed |

## M1.2 — PDF Authentication

**Status:** Complete.

The engine detects unencrypted inputs, tries distinct candidate passwords in
order without normalization, stops at first success, and distinguishes wrong
password, malformed PDF, unsupported encryption, and I/O failures. Results use
controlled messages and do not contain candidate passwords or raw provider
exception text.

## M1.3 — Safe Output Generation

**Status:** Complete.

Output is written to an unpredictable temporary file in the destination
directory, with restrictive permissions where supported. Publication uses
same-directory `os.link` as an atomic no-clobber operation. Source/destination
aliases and destination symlinks are rejected; unsupported hard-link
publication fails safely without a weaker overwrite fallback.

## M1.4 — Output Verification and Error Handling

**Status:** Complete.

Before publication, output is reopened without a password and verified as
nonempty, unencrypted, and having the source page count. Expected input,
verification, and I/O errors return structured statuses with controlled text.
Temporary files are cleaned on failure paths; unrelated programming errors are
not swallowed.

## M1.5 — Integration Tests and Security Review

**Status:** Complete.

Integration tests generate PDFs programmatically and cover legacy R=2/R=3,
AES-128, AES-256, empty/Unicode/whitespace passwords, ordered attempts,
wrong-password and corrupt-input failures, existing/racing destinations,
verification/write failures, output reopening, and source hashes. The security
review confirmed that original files remain unchanged, no existing destination
is overwritten, only verified outputs are published, and password/provider
error text is not returned or logged.

### Limitations

- Filesystems that do not support hard links, or deny their use, return a safe
  I/O failure; there is no non-atomic fallback.
- Temporary-file access restrictions are platform-dependent. Windows ACLs are
  inherited from the output directory; no custom Windows ACL is set.
- Rewriting a digitally signed PDF may invalidate its signature. The engine
  does not claim byte-for-byte or full semantic equivalence.
- Unsupported-encryption classification uses recognized QPDF error text
  markers because the installed pikepdf API provides no dedicated exception
  type for that case.
- Validation was run locally on Windows/Python 3.12.10 with pikepdf 10.18.3.
  macOS runs remain unverified. Ubuntu/Python 3.12 GitHub Actions CI passed on
  the final M1 implementation.

### Final local validation

All commands below ran in the project `.venv` with Python 3.12.10.

| Check | Result |
|---|---|
| `python -m pytest --cov=pdf_unlocker.core --cov-report=term-missing` | 75 passed; 98% core coverage |
| `python -m pytest --cov=pdf_unlocker --cov-report=term-missing` | 75 passed; 97% overall coverage |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Passed |
| `python -m mypy src` | Passed |

Final review added regression coverage for nonnegative attempt counts,
destination/source resolution failures, temporary-file cleanup after descriptor
close failure, authentication I/O failures, output cleanup errors, and
verification of encrypted output even when its user password is empty.

## M2 — File Management and Batch Processing

**Status:** Complete.

Added deterministic PDF discovery for files and folders, opt-in recursive
scanning, case-insensitive extensions, resolved-identity duplicate detection,
and isolated safe results for invalid or inaccessible inputs. Directory
symlinks are not traversed; PDF file symlinks are accepted and deduplicated.
Batch processing is sequential, allocates collision-free output names without
overwriting existing files, reports per-document outcomes, and supports
thread-safe cooperative cancellation between documents. Progress callbacks run
for every terminal result; `BatchSummary` derives its counts from an immutable
result tuple. The M1 engine accepts an optional destination constrained to the
selected output directory, preserving its verified atomic no-clobber publisher.

### M2 local validation

All commands ran in the project `.venv` with Python 3.12.10 on Windows.

| Check | Result |
|---|---|
| `python -m pytest --cov=pdf_unlocker.core --cov-report=term-missing` | 107 passed; 96% core coverage |
| `python -m pytest --cov=pdf_unlocker --cov-report=term-missing` | 107 passed; 96% overall coverage |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Passed |
| `python -m mypy src` | Passed |

Real-pikepdf batch integration tests verify duplicate-name suffixing, preservation
of existing destinations and source hashes, output encryption/page counts, and
per-file output-directory failures. Cancellation remains cooperative and does
not interrupt an active pikepdf operation. A destination created concurrently
after name allocation returns a safe `OUTPUT_EXISTS` result. M2 changes have
only been validated locally; no M2 CI run has been triggered.

## M3 — Desktop GUI

**Status:** Complete.

Added a PySide6 main window with native file, folder, and output-directory
dialogs; local-file/folder drag and drop; a discovery-backed file table with
per-item and multi-select removal; optional recursive scanning; and form
validation. Password rows are masked by default and can be added, edited,
shown, hidden, and removed. Password fields clear on window close and are not
stored in settings. The theme selector applies light and dark palettes or
follows Qt's system appearance integration. `QSettings` stores only the theme,
recursive-scan preference, and window geometry. A packaged SVG application
icon is set on the window.

The interface launches and validates inputs, but does not yet execute PDF
processing: the Unlock action states that processing is not available until M4.
Background workers, progress updates, cancellation, and output opening remain
outside M3.

### M3 local validation

All checks ran on Windows with Python 3.12.10 and PySide6/Qt 6.12.1.

| Check | Result |
|---|---|
| `python -m pytest --cov=pdf_unlocker --cov-report=term-missing` | 117 passed; 93% overall coverage |
| `ruff check .` | Passed |
| `ruff format --check .` | Passed |
| `mypy src` | Passed |
| Offscreen application startup/shutdown smoke test | Passed |

GUI tests cover file/folder selection, recursive discovery, drag and drop,
output-directory selection, validation, password visibility/editing/removal,
theme changes, and non-secret settings persistence. PR #5 was merged into
`main`; both GitHub Actions validation runs passed. macOS and Linux GUI behavior
remain unverified.

## M4 — GUI Integration and Responsive Processing

**Status:** Complete; PR #6 is merged into `main`.

Connected the Unlock action to sequential batch processing through a `QObject`
worker on a dedicated `QThread`. Queued signals report discovered batch size,
the active file, terminal per-file results, and progress without mutating
widgets off the GUI thread. Processing controls prevent concurrent batches;
controls are restored after completion so another batch can be started. The
completion summary includes per-status counts and elapsed time, and the output
directory can be opened through the operating system. The summary also lists
up to ten failed filenames with controlled, per-file reasons; further failures
remain available in their file-row tooltips. It does not display passwords,
raw exception text, or full input paths.

Cancellation uses a thread-safe token checked between files, during password
authentication, and around temporary output generation, verification, and
publication. In-flight pikepdf calls are not interrupted; temporary output is
cleaned if cancellation prevents publication. Closing during work prompts for
cancellation and defers window shutdown until the worker thread finishes,
including when completion occurs during the nested confirmation dialog.
Passwords are cleared from the GUI when processing starts and the worker drops
its password tuple on exit. Unexpected worker failures are reported without
displaying exception text.

### M4 local validation

All checks ran on Windows with Python 3.12.10, PySide6/Qt 6.12.1, and pikepdf
10.18.3.

| Check | Result |
|---|---|
| `pytest --cov=pdf_unlocker --cov-report=term-missing -q` | 127 passed; 90% overall coverage |
| `ruff check src tests` | Passed |
| `ruff format --check src tests` | Passed |
| `mypy src` | Passed |

Tests cover worker-thread execution and GUI responsiveness, queued UI updates,
cancellation, password secrecy, real PDF unlocking and reruns, output opening,
worker failure sanitization, and shutdown races. A GUI-to-engine regression
test now verifies multiple PDFs with exact whitespace and Unicode passwords,
Unicode input/output paths, and preserved output page counts. Failure-report
tests cover wrong passwords and corrupt PDFs without exposing candidate
passwords. Core tests cover cancellation before authentication, between
password attempts, and after writing but before publication.

PR #6 contains M4; its initial CI runs and the follow-up diagnostics commit's
push and pull-request validation runs passed.
macOS and Linux M4 behavior remain unverified. Cancellation cannot interrupt a
pikepdf operation already in progress, and a publication already underway may
complete successfully before cancellation takes effect.

## M5 — Quality, Security, and Integration Testing

**Status:** Complete; PR #7 is merged into `main`.

Reviewed password handling, temporary-file cleanup, no-clobber output
publication, PDF error classification, path handling, batch/thread lifecycle,
settings persistence, accessibility labels, malformed PDFs, and dependency
metadata. Confirmed and fixed a password-clearing edge case: when a user had
revealed a password, `QLineEdit.clear()` left it recoverable through undo.
Removed rows are now masked and set to empty text (which resets undo history)
before deferred deletion. A regression test covers the revealed-password
clear-and-undo sequence.

Expanded malformed-PDF integration coverage to empty, plain-text, binary, and
truncated-object inputs; each returns a controlled invalid-PDF result without
changing the source or leaving output artifacts. Existing tests also verify
password secrecy in settings and errors, source hashes, output collision
protection, temporary cleanup, batch isolation, and Qt thread shutdown. A
source scan found no network or telemetry APIs.

Dependency metadata was checked against the Python 3.12 project constraint.
Installed PySide6 6.12.1 supports Python 3.10–3.15 and reports
`LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`; pikepdf 10.18.3 supports
Python 3.11+ and reports `MPL-2.0`. PyInstaller 6.22.3 is development-only
and reports GPLv2-or-later with a packaging exception. `pip check` found no
broken requirements. This repository has no top-level project `LICENSE` or
`NOTICE`; distribution licensing and required third-party notices must be
resolved before release.

### M5 local validation

All checks ran on Windows with Python 3.12.10, PySide6/Qt 6.12.1, and pikepdf
10.18.3.

| Check | Result |
|---|---|
| `pytest --cov=pdf_unlocker --cov-report=term-missing -q` | 130 passed; 90% overall coverage |
| `coverage report --include=src/pdf_unlocker/core/*` | 93% core coverage |
| `ruff check .` | Passed |
| `ruff format --check .` | Passed |
| `mypy src` | Passed |
| `python -m pip check` | No broken requirements |

PR #7 was merged and both CI `validate` checks passed. M5 local validation ran
on Windows; macOS remains unverified. Python and Qt strings cannot be reliably
zeroized from memory, pikepdf work cannot be interrupted mid-operation, and PDF
parsing is not sandboxed or bounded by file-size or time limits. Windows
temporary-file ACLs inherit from the selected output directory.

## M6 — Cross-Platform Packaging

**Status:** Windows x64 packaging implemented and locally smoke-tested;
macOS/Linux targets configured but unverified.

Added a PyInstaller spec and native-host build helper. Windows builds a
windowless one-file x64 executable; macOS builds architecture-specific `.app`
bundles and archives; Linux builds an x64 application directory and tarball.
The build helper generates `.ico`/`.icns` resources from the existing SVG,
includes packaged Qt/pikepdf and application resources, and emits a
build-environment-specific `THIRD_PARTY_NOTICES.txt`. It refuses to overwrite
existing final outputs. The MIT `LICENSE` accompanies each platform's
distribution. A hidden `--packaging-smoke-test` initializes the packaged GUI
resources and performs a real synthetic encrypted-PDF batch unlock, verifying
the output and unchanged source.

### M6 validation

Validated locally on Windows 11 x64 with Python 3.12.10, PyInstaller 6.22.3,
PySide6-Essentials 6.12.1, and pikepdf 10.18.3.

| Check | Result |
|---|---|
| `python packaging/build.py` | Built 64 MB `PDF-Unlocker-Windows-x64.exe`; packaged GUI/resource/PDF smoke test passed |
| `pytest --cov=pdf_unlocker --cov-report=term-missing -q` | 135 passed; 89% overall coverage |
| Core coverage | 93% |
| `ruff check .` | Passed |
| `ruff format --check .` | Passed |
| `mypy src` | Passed |
| `python -m pip check` | No broken requirements |

The Linux compatibility baseline is documented as Ubuntu 22.04 x86_64/glibc
2.35; it has not been built or validated. macOS arm64/x64 are not built or
validated. The Windows executable also passed the packaged smoke workflow
using the native Windows Qt platform with Python directories removed from
`PATH`. The build is unsigned. No public artifacts were released.

The project code is licensed under MIT. Generated Python dependency notices do
not yet constitute a complete Qt per-plugin/native-library compliance bundle;
the exact Qt SBOMs, LGPL/GPL texts and relinking obligations, and Microsoft
runtime terms require owner review before distribution.
