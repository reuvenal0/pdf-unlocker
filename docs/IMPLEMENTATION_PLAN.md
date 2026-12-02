
# PDF Unlocker — Master Implementation Plan

## 1. Role and Objective

Act as a senior Python software engineer responsible for designing, implementing, testing, and packaging a production-quality cross-platform desktop application named **PDF Unlocker**.

The application allows users to remove password-based encryption from PDF documents they are authorized to access, using a predefined list of user-supplied passwords.

The application must operate entirely offline.

Build a complete, maintainable, secure, and user-friendly application, not merely a proof of concept.

---

## 2. Product Requirements

### 2.1 Supported platforms

Maintain a single shared Python codebase supporting:

- Windows 11 — x64.
- macOS — Apple Silicon and Intel.
- Linux — initially Ubuntu x64, with broader distribution compatibility where practical.

Users must be able to run packaged releases without installing Python manually.

### 2.2 Primary user workflow

1. Launch the application.
2. Add individual PDF files, directories, or both.
3. Optionally enable recursive directory scanning.
4. Enter one or more known passwords.
5. Select an output directory.
6. Start the unlocking process.
7. Observe processing progress and individual file statuses.
8. Review the final processing summary.
9. Open the output directory.

For every encrypted PDF, try the user-provided passwords sequentially until authentication succeeds.

Once authenticated, create a new unencrypted PDF in the selected output directory.

Never modify the original document.

### 2.3 Mandatory features

- Multiple PDF file selection.
- Directory selection.
- Drag and drop for files and directories.
- Optional recursive directory scanning.
- Duplicate input detection.
- Multiple password management.
- Password visibility toggle.
- Password removal and editing.
- Session-only password storage.
- Custom output directory.
- Original filename preservation.
- Automatic batch processing.
- Real-time progress reporting.
- Per-file processing status.
- Cooperative cancellation.
- Detailed processing summary.
- Open output directory action.
- Light, Dark, and System themes.
- Standalone application packaging.
- Complete offline operation.

### 2.4 Non-goals

Do not implement:

- Password cracking.
- Brute-force password generation.
- Online password recovery.
- Cloud storage integration.
- User accounts.
- Remote APIs.
- Databases.
- Telemetry.
- Analytics.
- Automatic online updates.
- PDF editing.
- PDF merging or splitting.
- Persistent password storage.

Keep the project focused on its primary purpose.

---

## 3. Technology Stack

Use the following technologies:

| Component | Technology |
|---|---|
| Programming language | Python 3.12 |
| Desktop framework | PySide6 |
| UI framework | Qt Widgets |
| Styling | QSS |
| PDF processing | pikepdf / QPDF |
| Filesystem abstraction | pathlib |
| Background execution | QObject workers and QThread |
| Application settings | QSettings |
| Data models | dataclasses and Enum |
| Testing | pytest |
| GUI testing | pytest-qt |
| Coverage | pytest-cov |
| Linting | Ruff |
| Formatting | Ruff |
| Static type checking | mypy |
| Packaging | PyInstaller |
| Dependency configuration | pyproject.toml |
| CI/CD | GitHub Actions |
| Version control | Git |

Verify dependency compatibility before selecting and pinning versions.

Do not introduce additional dependencies unless they provide a clear technical benefit.

Prefer Python standard library functionality where appropriate.

---

## 4. Engineering Principles

Follow these principles throughout implementation:

- Separation of concerns.
- Single responsibility.
- Explicit interfaces.
- Composition over unnecessary inheritance.
- Dependency injection where useful for testing.
- Consistent type annotations.
- Small, focused functions.
- Meaningful names.
- Platform-independent filesystem handling.
- Defensive error handling.
- Test-driven development where practical.
- No premature optimization.
- No unnecessary architectural abstractions.

All source code, comments, documentation, commit messages, UI strings, and test names must be written in English.

Keep the core business logic independent of PySide6.

Do not build a monolithic application.

---

## 5. Initial Repository Inspection

Before modifying any files:

1. Inspect the repository structure.
2. Identify existing source files.
3. Inspect `unlock_pdfs.py`, if available.
4. Understand the existing PDF decryption workflow.
5. Inspect existing Git status.
6. Identify existing dependencies and configuration.
7. Preserve unrelated user changes.
8. Document assumptions and technical decisions.
9. Identify potential implementation risks.

The existing script may serve as a behavioral reference, but it does not need to remain the final implementation.

Do not delete or overwrite existing work without a justified reason.

---

## 6. Target Repository Structure

```text
pdf-unlocker/
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── release.yml
│
├── src/
│   └── pdf_unlocker/
│       ├── __init__.py
│       ├── __main__.py
│       ├── application.py
│       ├── models.py
│       ├── exceptions.py
│       │
│       ├── core/
│       │   ├── __init__.py
│       │   ├── pdf_engine.py
│       │   ├── batch_processor.py
│       │   ├── file_service.py
│       │   └── output_service.py
│       │
│       ├── ui/
│       │   ├── __init__.py
│       │   ├── main_window.py
│       │   ├── file_list.py
│       │   ├── password_list.py
│       │   ├── drop_zone.py
│       │   ├── progress_widget.py
│       │   ├── result_dialog.py
│       │   ├── worker.py
│       │   └── theme_manager.py
│       │
│       ├── config/
│       │   ├── __init__.py
│       │   └── settings.py
│       │
│       └── resources/
│           ├── icons/
│           └── styles/
│               ├── light.qss
│               └── dark.qss
│
├── tests/
│   ├── conftest.py
│   ├── unit/
│   │   ├── test_pdf_engine.py
│   │   ├── test_batch_processor.py
│   │   ├── test_file_service.py
│   │   ├── test_output_service.py
│   │   └── test_settings.py
│   ├── integration/
│   │   └── test_complete_workflow.py
│   └── ui/
│       ├── test_main_window.py
│       ├── test_password_list.py
│       └── test_worker.py
│
├── packaging/
│   └── pdf_unlocker.spec
│
├── docs/
│   ├── ARCHITECTURE.md
│   ├── SECURITY.md
│   ├── DEVELOPMENT.md
│   ├── RELEASE.md
│   ├── IMPLEMENTATION_PLAN.md
│   ├── DECISIONS.md
│   └── PROGRESS.md
│
├── AGENTS.md
├── pyproject.toml
├── README.md
├── CHANGELOG.md
├── LICENSE
└── .gitignore
```

Adjust the structure only when a concrete implementation requirement justifies the change.

Avoid empty modules and unnecessary placeholder abstractions.

---

## 7. System Architecture

Implement the following dependency direction:

```text
Presentation Layer
        |
        v
Qt Worker Layer
        |
        v
Application Layer
        |
        v
Core Services
        |
        v
Filesystem / pikepdf
```

### 7.1 Presentation Layer

Responsible for:

- User interaction.
- Rendering widgets.
- File selection.
- Password management.
- Theme selection.
- Displaying progress.
- Displaying results.
- Input validation.

The UI must not directly implement PDF decryption.

### 7.2 Worker Layer

Responsible for:

- Running batch operations outside the GUI thread.
- Communicating progress through Qt signals.
- Cooperative cancellation.
- Worker lifecycle management.
- Safe application shutdown during processing.

### 7.3 Application Layer

Responsible for:

- Coordinating batch processing.
- Managing processing order.
- Collecting results.
- Applying cancellation rules.
- Building the final summary.

### 7.4 Core Services

Responsible for:

- PDF inspection.
- Password authentication.
- PDF decryption.
- File discovery.
- Input deduplication.
- Output path validation.
- Safe output creation.
- Output verification.

Core services must remain usable without Qt.

---

## 8. Domain Models

Define explicit typed domain models.

### FileStatus

```python
from enum import Enum


class FileStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    UNLOCKED = "unlocked"
    WRONG_PASSWORD = "wrong_password"
    ALREADY_UNLOCKED = "already_unlocked"
    OUTPUT_EXISTS = "output_exists"
    NAME_COLLISION = "name_collision"
    INVALID_PDF = "invalid_pdf"
    IO_ERROR = "io_error"
    UNSUPPORTED_ENCRYPTION = "unsupported_encryption"
    VERIFICATION_FAILED = "verification_failed"
    CANCELLED = "cancelled"
    UNEXPECTED_ERROR = "unexpected_error"
```

### ProcessingResult

```python
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ProcessingResult:
    source: Path
    destination: Path | None
    status: FileStatus
    attempts: int = 0
    error: str | None = None
```

### BatchSummary

Include:

- Total files.
- Successfully unlocked files.
- Failed files.
- Skipped files.
- Cancelled files.
- Elapsed processing time.

Derive summary counts from actual processing results.

Do not store passwords in result objects.

### Processing configuration

Define a typed configuration object containing non-secret processing options, including:

- Output directory.
- Recursive scanning preference.

Pass passwords separately as transient runtime data.

Avoid representations that expose secrets through `repr`, logs, or exceptions.

---

## 9. PDF Engine Requirements

Use `pikepdf` for PDF processing.

The engine must:

1. Accept a source PDF path.
2. Accept an ordered collection of known passwords.
3. Determine whether the document is encrypted.
4. Skip unencrypted documents.
5. Try each supplied password sequentially.
6. Stop immediately when authentication succeeds.
7. Save the authenticated document without encryption.
8. Verify the generated document.
9. Return a structured result.

### Important behavior

- Distinguish password errors from invalid PDF errors.
- Do not retry passwords after unrelated filesystem or parsing failures.
- Support encrypted documents that can be opened with an empty password.
- Do not silently trim or modify passwords.
- Support Unicode passwords where supported by the PDF engine and encryption format.
- Preserve password order.
- Remove exact duplicate passwords without changing their order.
- Never include passwords in logs or error messages.
- Never modify the source document.
- Preserve document content, metadata, bookmarks, attachments, and forms where supported.
- Do not promise byte-for-byte document equivalence after rewriting.

Document that rewriting signed PDFs may invalidate their digital signatures.

The application must not claim to preserve the validity of digital signatures.

### Conceptual engine interface

```python
def unlock_pdf(
    source: Path,
    output_directory: Path,
    passwords: tuple[str, ...],
    *,
    cancellation_token: CancellationToken | None = None,
) -> ProcessingResult:
    ...
```

Adapt the exact interface if necessary while preserving separation of responsibilities.

---

## 10. Filesystem and Output Safety

Filesystem safety is a mandatory requirement.

### 10.1 File discovery

Support:

- Individual PDF files.
- Multiple files.
- Multiple directories.
- Uppercase and lowercase PDF extensions.
- Unicode filenames.
- Hebrew filenames.
- Spaces in paths.
- Optional recursive scanning.

Do not follow symbolic directory links recursively by default.

Do not allow directory scanning to produce infinite recursion.

### 10.2 Duplicate inputs

Detect duplicate source files using normalized, resolved paths and filesystem identity checks where appropriate.

Do not process the same physical file multiple times when this can be reliably detected.

Do not assume that all operating systems use case-sensitive filenames.

### 10.3 Output naming

Preserve the original filename exactly whenever supported by the target filesystem.

Example:

```text
Input:
    documents/bank_statement.pdf

Output:
    unlocked/bank_statement.pdf
```

Do not add an automatic suffix.

Do not silently rename existing files.

### 10.4 Collision handling

When multiple input files have the same destination filename:

- Detect the collision before processing where practical.
- Use a deterministic processing order.
- Never overwrite an existing output.
- Report the conflicting input using an explicit status.

When an output file already exists, skip the operation.

### 10.5 Safe output creation

Implement the following workflow:

```text
Validate destination
        |
        v
Create secure temporary file
        |
        v
Write decrypted PDF
        |
        v
Close temporary output
        |
        v
Verify generated PDF
        |
        v
Publish without overwriting
        |
        v
Clean up temporary artifacts
```

Requirements:

- Create temporary files in the destination directory.
- Use unpredictable temporary filenames.
- Prevent writing to the original source file.
- Reject destination aliases that resolve to the source.
- Avoid unsafe symbolic-link behavior.
- Clean up temporary files after failures.
- Clean up temporary files after cancellation.
- Do not report success before final publication completes.
- Handle permission errors and insufficient disk space.
- Restrict temporary-file access where supported.

Do not implement publication using an unchecked `exists()` followed by `os.replace()`, because this may overwrite a file created concurrently.

Design a safe no-clobber publication strategy and test it on the supported filesystems.

If strict atomic publication cannot be guaranteed on a particular filesystem, document the limitation and fail safely rather than silently overwriting existing files.

### 10.6 Output verification

At minimum, verify:

- The generated PDF can be reopened without a password.
- The generated PDF is not encrypted.
- The number of pages matches the source.
- The output file is nonempty.

If verification fails, remove the temporary output and return `VERIFICATION_FAILED`.

Do not claim that these checks prove complete semantic equivalence of every PDF feature.

---

## 11. Batch Processing

Implement sequential batch processing for version 1.0.

Do not introduce multiprocessing or parallel PDF processing until profiling demonstrates a meaningful need.

Sequential processing provides:

- Predictable memory usage.
- Deterministic results.
- Simpler cancellation.
- Easier error handling.
- More reliable cross-platform behavior.

### Batch algorithm

```text
Validate processing configuration

Discover and deduplicate input files

Preflight destination conflicts

For each input file:

    Check cancellation

    Emit processing-start event

    Validate input and destination

    Attempt PDF authentication

    If authentication succeeds:
        Create unencrypted temporary output
        Verify temporary output
        Publish output safely

    Record structured result

    Emit file-completed event

    Update overall progress

Mark remaining files as cancelled if needed

Return batch summary
```

A failure in one document must not terminate the entire batch unless the failure makes continued execution unsafe or impossible.

---

## 12. Desktop User Interface

Use PySide6 with Qt Widgets.

The interface should be modern, professional, minimal, accessible, and responsive.

### 12.1 Main window layout

```text
+--------------------------------------------------------+
| PDF Unlocker                         Theme     Settings |
| Unlock your documents securely.              Offline   |
+--------------------------------------------------------+
| DOCUMENTS                                              |
|                                                        |
|        Drag & drop PDF files or folders here            |
|                                                        |
|        [ Add Files ]     [ Add Folder ]                |
|                                                        |
| [ ] Include subdirectories                             |
|                                                        |
| File Name       Size       Status         Remove       |
| salary.pdf      240 KB     Pending          X          |
| bank.pdf        1.2 MB     Pending          X          |
|                                                        |
|                                      [ Clear All ]     |
+--------------------------------------------------------+
| PASSWORDS                                              |
|                                                        |
| [ *********************** ] [ Show ] [ Remove ]        |
| [ *********************** ] [ Show ] [ Remove ]        |
|                                                        |
| [ + Add Password ]      [ Clear Passwords ]            |
| Passwords are never saved to disk.                     |
+--------------------------------------------------------+
| OUTPUT DIRECTORY                                       |
| [ /path/to/unlocked                           ] [...]  |
|                                                        |
| [                 Unlock PDFs                        ] |
|                                                        |
| Progress: [====================-----------] 65%        |
| Processing 13 of 20 files                              |
|                                      [ Cancel ]        |
+--------------------------------------------------------+
| Ready                          PDF Unlocker v1.0.0     |
+--------------------------------------------------------+
```

### 12.2 File table

Display:

- Filename.
- File size.
- Source path or source-path tooltip.
- Processing status.
- Remove action.
- Error details when applicable.

Use a Qt model/view architecture if it provides a cleaner implementation than manually managed rows.

Allow selecting multiple files for removal.

Prevent editing the input list while processing.

### 12.3 Password widget

Provide:

- Add password.
- Edit password.
- Remove password.
- Show/hide password.
- Clear all passwords.
- Keyboard navigation.

Passwords must be masked by default.

Never save passwords through QSettings.

Do not populate password fields with realistic personal credentials in examples or screenshots.

### 12.4 Theme management

Support:

- Light.
- Dark.
- System.

Persist the selected theme.

System mode should follow the operating system appearance when supported by the Qt platform integration.

Implement styling consistently across:

- Buttons.
- Tables.
- Input fields.
- Dialogs.
- Scrollbars.
- Drop zones.
- Progress indicators.
- Status indicators.

Ensure sufficient contrast and readable text in every theme.

Avoid platform-specific fonts.

Use native file dialogs where practical.

### 12.5 Window behavior

- Support window resizing.
- Define a reasonable minimum window size.
- Support high-DPI displays.
- Support keyboard navigation.
- Preserve window geometry between sessions.
- Do not freeze the interface during processing.
- Prevent concurrent batch operations.
- Provide confirmation when closing during active processing.

---

## 13. Background Processing and Cancellation

Use a QObject worker moved to a QThread.

The GUI thread must remain responsible for all widget updates.

Define signals for:

```text
batch_started
file_started
file_completed
progress_updated
batch_completed
batch_cancelled
batch_failed
```

Cancellation must use a thread-safe cooperative cancellation mechanism, such as `threading.Event`.

Do not rely solely on queued worker slots for cancellation while a blocking worker operation is running.

Check cancellation:

- Before starting each file.
- Between password attempts.
- Before writing an output.
- After writing an output.
- Before publishing a verified output.

Some individual PDF library operations may be non-interruptible.

In those cases:

- Show a cancelling state.
- Allow the current operation to return.
- Stop at the next safe cancellation checkpoint.
- Clean up unfinished output.

Never use forced thread termination.

Ensure that threads and worker objects are cleaned up correctly after completion, cancellation, or application shutdown.

---

## 14. Security and Privacy

Security requirements are mandatory.

### 14.1 Password handling

- Keep passwords in process memory only.
- Do not write passwords to disk.
- Do not store passwords in settings.
- Do not store passwords in environment variables.
- Do not pass passwords through command-line arguments.
- Do not store passwords in logs.
- Do not include passwords in exceptions.
- Do not include passwords in processing results.
- Release unnecessary password references after processing.
- Clear password widgets when explicitly requested or when the application exits.

Do not claim guaranteed memory zeroization.

Python, Qt, operating system swap, and crash dumps may retain memory contents.

Document this limitation clearly.

### 14.2 Network isolation

The application must not initiate network requests.

Do not implement:

- Telemetry.
- Remote logging.
- Analytics.
- Remote configuration.
- Online dependency downloads at application runtime.

Development and CI dependency installation may require internet access.

The packaged application must work offline.

### 14.3 Untrusted PDF files

Treat input PDFs as potentially malformed or hostile.

Handle parser errors without crashing the entire application.

Use maintained dependency versions.

Document that the application is not a sandbox or a PDF malware-removal tool.

Do not execute embedded JavaScript, attachments, or external actions.

### 14.4 Logging

Use Python's standard logging module where necessary.

Keep persistent logging disabled by default.

Any diagnostic logging must exclude:

- Passwords.
- PDF content.
- Sensitive document metadata.
- Unnecessary personal filesystem paths.

Provide sanitized, user-friendly error messages.

---

## 15. Persistent Settings

Use QSettings exclusively for non-secret preferences.

Allowed settings:

- Theme.
- Window size.
- Window position.
- Recursive scanning preference.

An optional last-used directory preference may be implemented only if clearly disclosed and user-controllable.

Do not persist:

- Passwords.
- Password attempts.
- Selected PDF files.
- Processing history.
- Document contents.
- Sensitive metadata.

Provide a reset-settings action.

---

# 16. Implementation Milestones

Implement milestones in order.

Every milestone must produce a working, tested increment.

Do not postpone essential tests or security requirements until the end of the project.

---

## M0 — Repository and Development Infrastructure

### Tasks

- Inspect the existing repository.
- Establish the `src` package layout.
- Configure `pyproject.toml`.
- Declare runtime and development dependencies.
- Configure Ruff.
- Configure mypy.
- Configure pytest and coverage.
- Configure `.gitignore`.
- Create documentation skeletons.
- Create `AGENTS.md`.
- Establish the application entry point.
- Add initial CI configuration.
- Record architectural decisions.

### Deliverables

- Installable Python package.
- Working development environment.
- Passing initial tests.
- Documented development commands.
- Clean repository structure.

### Acceptance criteria

- Editable installation succeeds.
- Package imports successfully.
- Tests execute successfully.
- Ruff checks pass.
- Formatting checks pass.
- Static type checks pass for implemented modules.

---

## M1 — PDF Decryption Engine

### Tasks

- Implement domain models.
- Implement PDF encryption detection.
- Implement password authentication.
- Implement ordered password attempts.
- Implement unencrypted output generation.
- Implement output verification.
- Implement structured error classification.
- Handle empty-password encrypted PDFs.
- Implement safe temporary output creation.
- Preserve original source files.

### Tests

- Correct password.
- Incorrect password.
- Multiple passwords.
- Correct password appears last.
- Stop attempting passwords after success.
- Duplicate passwords.
- Empty password.
- Unicode passwords.
- Passwords containing whitespace.
- Unencrypted PDF.
- Corrupted PDF.
- AES-128 encryption.
- AES-256 encryption.
- Supported legacy encryption formats.
- Output verification failure.
- Existing output file.
- Source integrity.

Generate synthetic PDF fixtures programmatically.

Never use personal documents as test fixtures.

### Acceptance criteria

- Encrypted PDFs can be decrypted using known valid passwords.
- Wrong passwords return a structured failure.
- Unencrypted files are skipped.
- Generated files are verified as unencrypted.
- Original files remain unchanged.
- Failed operations do not leave incomplete published outputs.
- All engine tests pass.

---

## M2 — File Management and Batch Processing

### Tasks

- Implement file discovery.
- Implement folder discovery.
- Implement optional recursive scanning.
- Implement duplicate detection.
- Implement filesystem validation.
- Implement deterministic output collision handling.
- Implement safe publication.
- Implement sequential batch processing.
- Implement cancellation tokens.
- Implement progress callbacks.
- Implement batch summaries.

### Tests

- Multiple input files.
- Multiple directories.
- Mixed files and directories.
- Recursive scanning.
- Non-recursive scanning.
- Uppercase PDF extensions.
- Hebrew filenames.
- Unicode paths.
- Paths containing spaces.
- Duplicate inputs.
- Identical filenames from different directories.
- Existing destination files.
- Source and destination aliases.
- Symbolic links.
- Permission failures.
- Simulated disk-write failures.
- Cancellation.
- Concurrent destination creation.

### Acceptance criteria

- A complete batch can execute without Qt.
- Each input receives an accurate final status.
- Failures are isolated to individual documents.
- No existing file is overwritten.
- Cancellation produces consistent results.
- Summary counts match individual processing results.

---

## M3 — Desktop GUI

### Tasks

- Implement the application entry point.
- Implement the main window.
- Implement the file table.
- Implement file selection dialogs.
- Implement folder selection dialogs.
- Implement drag and drop.
- Implement the password list widget.
- Implement output-directory selection.
- Implement UI validation.
- Implement Light, Dark, and System themes.
- Implement non-secret settings persistence.
- Add application icons.

### Acceptance criteria

- Application launches successfully.
- Files and folders can be selected.
- Drag and drop works.
- Passwords can be added, edited, shown, hidden, and removed.
- Output directory can be selected.
- Themes are visually consistent.
- Sensitive values are not persisted.
- GUI tests pass.

---

## M4 — GUI Integration and Responsive Processing

### Tasks

- Implement the Qt worker.
- Connect the worker to batch processing.
- Implement progress updates.
- Implement file status updates.
- Implement safe cancellation.
- Implement processing-state controls.
- Implement batch completion summaries.
- Implement output-directory opening.
- Handle application shutdown during processing.
- Prevent concurrent batches.

### Acceptance criteria

- GUI remains responsive during PDF processing.
- Progress accurately reflects completed files.
- Per-file results appear during processing.
- Users can safely cancel operations.
- Remaining unprocessed files are marked correctly.
- The final summary is accurate.
- No orphaned worker threads remain.
- Users can start another batch after completion.

---

## M5 — Quality, Security, and Integration Testing

### Tasks

- Run complete integration tests.
- Review secret-handling paths.
- Review temporary-file handling.
- Review output collision behavior.
- Review error classification.
- Review cross-platform path handling.
- Review Qt thread lifecycle.
- Review settings persistence.
- Review accessibility.
- Review malformed PDF handling.
- Audit dependency compatibility and licenses.
- Remove dead code.
- Update documentation.

### Test coverage targets

- Core services: at least 90% line coverage.
- Overall project: target at least 80% line coverage.
- Explicit tests for all critical safety behavior.

Do not artificially inflate coverage with meaningless tests.

### Acceptance criteria

- All automated tests pass.
- No known critical security defects.
- No unintended network functionality.
- No persistent password storage.
- No source-file modification.
- No silent output overwrite.
- All known limitations are documented.

---

## M6 — Cross-Platform Packaging

Use PyInstaller.

Do not assume that PyInstaller can cross-compile binaries for different operating systems.

Build on the corresponding target operating system and architecture.

### Windows

Produce:

```text
PDF-Unlocker-Windows-x64.exe
```

Requirements:

- Standalone executable.
- No Python installation required.
- No console window during normal GUI operation.
- Application icon.
- Embedded resources.
- Successful launch on Windows 11.

### macOS

Produce separate compatible application bundles for the targeted architectures:

```text
PDF-Unlocker-macOS-arm64.app
PDF-Unlocker-macOS-x64.app
```

Package application bundles in distributable archives.

A DMG may be added if practical.

Document code-signing and notarization requirements.

Do not claim that unsigned releases will bypass Gatekeeper restrictions.

### Linux

Produce an initial standalone Linux distribution artifact:

```text
PDF-Unlocker-Linux-x64.tar.gz
```

Use a PyInstaller executable or application directory.

Build against a documented Linux compatibility baseline.

Document required system libraries and display-server compatibility.

AppImage support is optional and must not block the first release.

### Packaging requirements

- Include Qt platform plugins.
- Include pikepdf and required native libraries.
- Include icons and QSS resources.
- Include third-party license notices.
- Verify application resource paths.
- Test packaged applications rather than only source execution.
- Document any unsupported platform or architecture.

### Acceptance criteria

- Build succeeds on each available target environment.
- Packaged applications launch successfully.
- Packaged applications complete a synthetic PDF decryption workflow.
- Packaged applications operate without a separately installed Python interpreter.
- Failures and untested targets are reported explicitly.

---

## M7 — CI/CD and Release Preparation

### Continuous integration

Configure GitHub Actions to run on pushes and pull requests.

Run:

- Dependency installation.
- Ruff linting.
- Ruff formatting validation.
- mypy.
- pytest.
- Coverage reporting.
- Core integration tests.
- GUI tests where the runner supports them.

Use appropriate headless display configuration for Linux GUI tests.

Verify available GitHub runner labels before configuring the platform matrix.

### Release workflow

Trigger release builds from version tags, for example:

```text
v1.0.0
```

The workflow should:

1. Run the complete test suite.
2. Build artifacts for each configured platform.
3. Perform packaged-application smoke tests where feasible.
4. Generate SHA-256 checksums.
5. Upload release artifacts.
6. Create or update release notes.

Do not automatically create public releases, push commits, or create remote repositories without authorization.

### Acceptance criteria

- CI configuration is valid.
- Build jobs use platform-appropriate runners.
- Failed tests block release builds.
- Release artifacts have clear platform names.
- Checksums are generated.
- Release limitations are documented.

---

## 17. Testing Strategy

Use synthetic documents created during tests.

Use pytest temporary directories rather than permanent test output folders.

Separate:

- Unit tests.
- Integration tests.
- GUI tests.
- Packaging smoke tests.

### Critical safety invariants

The following invariants must be covered by automated tests:

1. Original PDFs never change.
2. Existing destination files are never overwritten.
3. Incorrect passwords never produce a successful result.
4. Successful output files are not encrypted.
5. Unencrypted input files are skipped.
6. Passwords are not persisted.
7. Cancellation leaves no unfinished published files.
8. Verification failure does not publish output.
9. Concurrent destination creation does not cause overwrite.
10. A failure in one file does not silently corrupt batch results.

Use source-file hashes to verify original-file integrity where appropriate.

Mock external failures only when reproducing them safely with real operations is impractical.

Do not mock away the main PDF processing integration tests.

---

## 18. Development Commands

Provide and maintain documented commands equivalent to:

```bash
python -m venv .venv
```

```bash
python -m pip install -e ".[dev]"
```

```bash
python -m pdf_unlocker
```

```bash
ruff check .
```

```bash
ruff format --check .
```

```bash
mypy src
```

```bash
pytest
```

```bash
pytest --cov=pdf_unlocker --cov-report=term-missing
```

```bash
pyinstaller packaging/pdf_unlocker.spec
```

Document environment activation separately for Windows, macOS, and Linux.

Ensure all documented commands match the actual repository implementation.

---

## 19. Documentation Requirements

### README.md

Include:

- Project overview.
- Main features.
- Screenshots when available.
- Supported platforms.
- Download and installation instructions.
- Usage instructions.
- Development setup.
- Testing commands.
- Security considerations.
- Known limitations.
- License information.

### ARCHITECTURE.md

Describe:

- System components.
- Dependency direction.
- Data flow.
- Processing workflow.
- Worker lifecycle.
- Error handling.
- Output safety strategy.

### SECURITY.md

Describe:

- Threat model.
- Password handling.
- Offline operation.
- Temporary-file handling.
- Untrusted PDF limitations.
- Digital signature limitations.
- Memory-residency limitations.

### DEVELOPMENT.md

Describe:

- Environment setup.
- Coding conventions.
- Test execution.
- Dependency management.
- Contribution workflow.

### RELEASE.md

Describe:

- Platform-specific packaging.
- Build commands.
- Compatibility baselines.
- Release artifacts.
- Code-signing limitations.
- Smoke-test procedures.

### DECISIONS.md

Record important architectural decisions, alternatives, and reasons.

### PROGRESS.md

Maintain an accurate implementation status.

For every milestone, record:

- Status.
- Completed tasks.
- Pending tasks.
- Test results.
- Coverage results.
- Known issues.
- Changed files.
- Next milestone.

Do not mark work as complete unless it has actually been implemented and verified.

---

## 20. AGENTS.md Requirements

Create an `AGENTS.md` file containing persistent repository instructions for future coding agents.

Include the following rules:

- Keep all code and documentation in English.
- Preserve cross-platform compatibility.
- Do not store passwords persistently.
- Do not modify source PDFs.
- Do not overwrite existing destination files.
- Keep PDF processing independent from Qt.
- Use cooperative cancellation.
- Add tests for behavioral changes.
- Run validation before completing a task.
- Preserve unrelated repository changes.
- Do not claim unexecuted tests passed.
- Do not introduce unnecessary dependencies.
- Update project progress documentation.
- Do not publish releases without authorization.
- Do not commit personal documents or secrets.

---

## 21. Definition of Done

A milestone is complete only when:

- Required functionality is implemented.
- Relevant tests are implemented.
- Relevant tests have actually been executed.
- Validation commands have passed or failures are documented.
- Critical edge cases are handled.
- Documentation reflects actual behavior.
- No unrelated regressions are introduced.
- Known limitations are reported.
- `PROGRESS.md` is updated.

The project is ready for version 1.0 only when all mandatory product requirements have been implemented and verified.

Do not confuse successful source-code execution with verified cross-platform release compatibility.

---

## 22. Execution Rules for Codex

Work incrementally and autonomously within the repository.

For every milestone:

1. Inspect the current implementation.
2. Identify the work required.
3. Create a concise implementation plan.
4. Implement the relevant functionality.
5. Add or update tests.
6. Execute the relevant validation commands.
7. Review the changes for correctness and security.
8. Update documentation.
9. Report actual results.
10. Continue only when milestone acceptance criteria are satisfied or blockers are explicitly documented.

Do not ask for confirmation for routine engineering decisions that can be safely resolved within this specification.

When a requirement is ambiguous:

- Prefer the simplest safe implementation.
- Preserve user data.
- Avoid destructive operations.
- Document the chosen behavior.

Request user input only when an unresolved decision materially affects security, irreversible changes, licensing, publication, or product behavior.

Never fabricate implementation results, test results, coverage percentages, platform compatibility, or release artifacts.

Do not make unrelated changes.

Do not push changes to remote repositories without authorization.

---

## 23. Milestone Completion Report

After each milestone, provide a report using this structure:

```text
Milestone:
Status:

Implemented:
- ...

Files created:
- ...

Files modified:
- ...

Validation commands executed:
- ...

Test results:
- ...

Coverage:
- ...

Security considerations:
- ...

Technical decisions:
- ...

Known limitations:
- ...

Remaining work:
- ...

Next milestone:
- ...
```

Clearly distinguish:

- Implemented and verified.
- Implemented but not verified.
- Planned.
- Blocked.

---

## 24. Initial Execution Task

Begin with M0 and M1.

First inspect the repository and the existing `unlock_pdfs.py` script, if present.

Then:

1. Create the project infrastructure.
2. Create `AGENTS.md`.
3. Save this implementation specification in `docs/IMPLEMENTATION_PLAN.md`.
4. Create the initial architecture and progress documentation.
5. Implement the PDF decryption engine.
6. Implement safe output creation and verification.
7. Generate synthetic encrypted PDF fixtures.
8. Implement comprehensive unit tests.
9. Execute the actual validation commands.
10. Review the implementation.
11. Update `docs/PROGRESS.md`.
12. Produce the milestone completion report.

Do not begin GUI implementation until the core PDF engine has passed its acceptance criteria.

Prioritize correctness, filesystem safety, and maintainability over speed of implementation.