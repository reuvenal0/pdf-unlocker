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

M3 supplies the desktop interface and validation. PDF batch execution,
progress updates, cancellation, and worker lifecycle belong to M4 and are not
connected yet.
