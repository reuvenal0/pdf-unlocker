# PDF Unlocker

PDF Unlocker is an offline, cross-platform desktop application for removing
PDF encryption using passwords supplied by the user. It is intended for
documents users are authorized to access.

Add files and folders, enter your known passwords, and follow the progress
of each PDF. The app keeps passwords in memory for the current run and
writes verified copies to a folder you choose.

## Packages

Version `0.1.0` is in release-candidate preparation. Standalone packages
bundle Python. The Windows x64 build has been tested on Windows 11 and the
Linux x64 archive on Ubuntu 22.04 with X11. Native macOS validation is pending
for Apple Silicon and Intel. See the [release status](docs/PROGRESS.md).

## Unlock PDFs

1. Add PDFs or folders with the file picker or by dragging them into the window.
   Select **Include subdirectories** to scan nested folders.
2. Enter the known passwords in the order they should be tried. For an
   encrypted PDF that opens without a password, add an empty password entry.
3. Choose an existing output folder and select **Unlock PDFs**. The folder
   must support hard links, which the app uses to publish verified PDFs
   without overwriting existing files.
4. Check each row's **Output** column, then open the output folder from the
   app. An occupied filename gets a numbered suffix such as `report (2).pdf`.

Rewriting a signed PDF may invalidate its digital signature.

## Documentation

- [Changelog](CHANGELOG.md) for user-facing release notes.
- [Development](docs/DEVELOPMENT.md) for Python setup and tests.
- [Release guide](docs/RELEASE.md) for building, verifying, and staging packages.
- [Architecture](docs/ARCHITECTURE.md) and [Security](docs/SECURITY.md) for
  how the app processes and protects files.

## License

PDF Unlocker project code is available under the [MIT License](LICENSE).
See the [distribution review](docs/RELEASE.md#third-party-distribution-review)
for the libraries bundled in the desktop packages.
