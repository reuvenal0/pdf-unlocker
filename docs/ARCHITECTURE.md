# Architecture

PDF Unlocker processes authorized PDFs locally using passwords supplied for
the current batch. Project scope covers batch decryption and verified output
publication. The source package uses a `src` layout and targets Python 3.12.

## Input selection and batch processing

PDF processing and file discovery belong under `pdf_unlocker.core` and remain
independent of Qt. The Qt Widgets presentation layer belongs under
`pdf_unlocker.ui`; it reuses the core discovery service to populate its input
table. `pdf_unlocker.application` creates the Qt application and main window.
Selection discovery runs in the Qt thread pool. Only the latest requested
scan updates the table. Batch processing receives the displayed file snapshot
and its discovery errors. The engine checks the opened file handle against
the discovery snapshot and uses that same handle throughout authentication.
The queue discards old results when a rescan detects a new file version.

Discovery deduplicates physical files where filesystem identities are
available. Discovery skips symbolic links and Windows junctions before opening
selected documents. The engine tries distinct candidate passwords in supplied order
and preserves the exact text of each password.

The batch processor checks names case-insensitively and allocates the first
available numbered suffix for an occupied name. The table displays the
published filename. If another process occupies the allocated destination
before publication, the app reports `OUTPUT_EXISTS` and preserves that file.
See [Security](SECURITY.md) for output verification and cleanup.

## Desktop state and packaging

The main window keeps its header and batch footer outside a scrollable Qt
Widgets workspace. From 960 logical pixels of available workspace width, the
queue sits beside the password and output panels. Below that width, the
same widgets stack vertically. The footer presents validation while idle,
progress and cancellation during processing, and the result after completion.

Non-secret preferences are stored through `QSettings` in
`pdf_unlocker.config.settings`. The settings interface exposes only the theme,
recursive-scan preference, and window geometry. Passwords and selected file
paths are held in memory. The application-owned path browser keeps folder
navigation in memory. One bundled stylesheet uses the Light and Dark
palette values. System mode follows Qt's platform color-scheme signal and uses
Light when the platform supplies no preference.

The synchronous, Qt-independent batch processor runs in a `QObject` moved to a
dedicated `QThread`. Queued worker signals carry progress and per-file results
back to the GUI thread. A thread-safe cancellation token is checked at safe
boundaries in batch processing and PDF handling; active pikepdf calls are not
interrupted. Each worker receives a snapshot of the password entries and
releases it on exit. The GUI retains passwords and nicknames between batches
and clears both fields and their undo history when entries are removed.

The PyInstaller spec packages the application resources, Qt imports and
platform plugins, pikepdf native dependencies, and a build-environment-specific
third-party notice. The build helper generates Windows/macOS icons and runs a
packaged smoke mode that initializes the main window and performs a synthetic
PDF unlock and reports the qpdf version loaded by the packaged process
before publishing the artifact. The smoke mode creates all test
files and passwords in a temporary directory.
