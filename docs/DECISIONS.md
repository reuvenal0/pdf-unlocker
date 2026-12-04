# Project decisions

## Runtime and desktop

- Use Python 3.12, PySide6 for Qt Widgets, and pikepdf for PDF processing.
  Keep discovery, batch processing, and output publication independent of Qt.
- Use one resizable workspace that reflows the existing Qt widgets as width
  changes. Keep the header and batch actions visible above and below the
  scrollable panels. Use a shared stylesheet with Light and Dark palettes and
  follow the OS appearance in System mode.
- Store only theme, recursive scanning preference, and window geometry.
  Keep passwords, input selections, and output paths in the current session.
  Use an application-owned file browser without persistent directory history.
- Publish verified output with a hard link. Allocate numbered suffixes for
  occupied names and show the published filename in the table.

## Packaging and distribution

- Build native PyInstaller packages for Windows x64, macOS ARM64,
  and Ubuntu 22.04 x64. Use a Windows one-file executable and macOS/Linux
  application archives.
- Generate platform icons from the application SVG. Include the MIT
  project license, third-party notices, and build manifest in the package.
- Validate candidate packages in GitHub Actions on protected main. CI has no
  artifact upload path. Candidate builds use no distribution signing identity.
- Record owner approval here for public distribution, the Qt licensing and
  library replacement arrangement, and the signing and notarization choices.
  All three decisions are pending.
