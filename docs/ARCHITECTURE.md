# Architecture

The project uses a `src` layout so imports resolve from the installed package,
not accidentally from the repository root.

PDF processing and file discovery belong under `pdf_unlocker.core` and remain
independent of Qt. The Qt Widgets presentation layer belongs under
`pdf_unlocker.ui`; it reuses the core discovery service to populate its input
table. `pdf_unlocker.application` creates the Qt application and main window.

Non-secret preferences are stored through `QSettings` in
`pdf_unlocker.config.settings`. The settings interface exposes only the theme,
recursive-scan preference, and window geometry; passwords and selected file
paths are not persisted. Light and dark themes apply explicit palettes, while
system theme mode leaves palette colors to the Qt platform integration.

The synchronous, Qt-independent batch processor runs in a `QObject` moved to a
dedicated `QThread`. Queued worker signals carry progress and per-file results
back to the GUI thread. A thread-safe cancellation token is checked at safe
boundaries in batch processing and PDF handling; active pikepdf calls are not
interrupted. The worker releases its password tuple on exit, while the GUI
clears the password fields and their undo history when entries are removed.

The PyInstaller spec packages the application resources, Qt imports and
platform plugins, pikepdf native dependencies, and a build-environment-specific
third-party notice. The build helper generates Windows/macOS icons and runs a
packaged smoke mode that initializes the main window and performs a synthetic
PDF unlock before publishing the artifact. The smoke mode creates all test
files and passwords in a temporary directory.
