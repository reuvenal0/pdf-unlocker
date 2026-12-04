# PDF Unlocker

**Unlock a batch of PDFs using passwords you already know.**

PDF Unlocker is an offline desktop app for Windows x64, Apple Silicon macOS,
and Ubuntu x64. Drop in
files or whole folders, enter the passwords, and choose where to save the
unlocked copies. Your original PDFs stay intact, and passwords stay in memory
for the current run.

[Quick start](#quick-start) · [Known issues](#known-issues) · [Run from source](#run-from-source) ·
[Release status](docs/PROGRESS.md)

![The dark PDF Unlocker workspace showing the document queue, a masked password, an output folder, and the Unlock PDFs button](docs/images/pdf-unlocker-workspace.png)

## Quick start

1. **Add PDFs.** Drop files or folders into **Documents**, or use **Add Files**
   and **Add Folder** in the drop area. Enable **Include subdirectories** to
   scan nested folders.
2. **Enter the passwords.** In **Passwords**, select **Add Password** once for
   each known password. The numbered rows show the order the app tries them.
   You can add a nickname to any row. The app preserves spaces in passwords.
   If an encrypted PDF opens with a blank password, leave one entry empty.
3. **Choose an output folder.** Enter a path in **Output Folder** or select
   **Browse…**. Choose an existing folder on a filesystem that supports hard
   links. The app uses them to publish verified copies safely.
4. **Select Unlock PDFs.** Follow progress in the footer and per-file details
   in **Status**. Use **Cancel** if needed. After the batch, check **Output**
   for saved filenames and select **Open Output Folder** to see the copies.
   Passwords and nicknames stay available for the next batch. Use **Clear
   Passwords** or close the app to clear them all.

If a filename is already taken, the app saves the new copy as
`report (2).pdf` or the next available name. Rewriting a digitally signed
PDF may invalidate its signature.

In wider windows, **Passwords** and **Output Folder** sit beside the document
queue. They stack below it in narrower windows, with the action bar always
visible. Choose **Light**, **Dark**, or **System** from **Theme** in the header.
**Reset Preferences** restores the default appearance, scan option, and size.

## Known issues

### Intermittent I/O errors when saving to OneDrive on Windows

On Windows 11, saving to a OneDrive-backed output folder was reported to fail
with **I/O error**, while the same PDF unlocked successfully when saved to a
local Downloads folder outside OneDrive. A later attempt to the same OneDrive
folder succeeded. The cause is unconfirmed. The Defender log check found no
matching Controlled Folder Access event for the reported folder.

Use **Browse…** to select a writable local output folder outside OneDrive.
You can move the unlocked copy into OneDrive afterward. If the issue recurs,
check the **Status** tooltip or **Failure details** in the batch summary and
include the error text when reporting it. Omit personal filenames and paths.

### Windows output folder access

Microsoft Defender's Controlled folder access can block writes to protected
folders, including Documents, Pictures, or Desktop redirected into OneDrive.
If PDF Unlocker reports that access was denied, check **Windows Security >
Protection history** for a matching block. [Microsoft Defender documentation](https://learn.microsoft.com/en-us/defender-endpoint/controlled-folder-access-overview)

To retry with protection enabled, use **Browse…** to choose another writable
local folder outside the protected locations and start the batch again.

## Release and platform status

**Version `0.1.0` is a release candidate.** Downloadable releases are pending a patched qpdf build and platform verification.
You can run the app from source today. The standalone packages bundle Python.
The table records the earlier candidate builds. See [Release status](docs/PROGRESS.md)
for verification of the redesigned workspace.

| Platform | Verification |
| --- | --- |
| Windows 11 x64 | Standalone executable passed a native smoke test |
| macOS 15 Apple Silicon | Source tests passed. Package validation is pending |
| Ubuntu 22.04 x64 | Extracted archive passed an X11 smoke test without system Python |

See the [release guide](docs/RELEASE.md) to build a package for your platform.

## Run from source

Use trusted PDFs only. The current pinned pikepdf wheel uses qpdf 12.4.2 on
Windows and Linux, and source execution uses the installed PDF library
directly. Distribution stays disabled pending the upstream fixes and native
verification. See [Security](docs/SECURITY.md).

Clone or download the repository. Run these commands from its root with
**Python 3.12** installed.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pdf_unlocker
```

**macOS and Linux**

```bash
python3.12 -m venv .venv
./.venv/bin/python -m pip install -e .
./.venv/bin/python -m pdf_unlocker
```

See the [development guide](docs/DEVELOPMENT.md) for Ubuntu's Qt libraries,
dependency constraints and test commands.

## Project documentation

- [Changelog](CHANGELOG.md) for release notes.
- [Architecture](docs/ARCHITECTURE.md) for the Qt interface and PDF engine.
- [Security](docs/SECURITY.md) for password handling, output verification,
  and file safety.

## License

PDF Unlocker is available under the [MIT License](LICENSE). See the
[third-party distribution review](docs/RELEASE.md#third-party-distribution-review)
for the libraries bundled in the desktop packages.
