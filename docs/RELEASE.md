# Release guide

See [Release status](PROGRESS.md) for the latest test results and open work.

## Release checklist

- [ ] Confirm that the candidate version matches in `pyproject.toml`,
  `src/pdf_unlocker/__init__.py`, and the [changelog](../CHANGELOG.md).
  The current candidate is `0.1.0` and its release tag is `v0.1.0`.
- [ ] Run **Validate local package builds** on protected main.
  Confirm the tests, package builds, and packaged smoke tests pass for all
  three targets. Verify hashes in the separately approved distribution path.
- [ ] Complete the [third-party distribution review](#third-party-distribution-review)
  for each artifact. Record owner approval for the license, signing,
  notarization, and distribution arrangements in [Decisions](DECISIONS.md).
- [ ] Test the exact files intended for distribution on clean Windows and
  macOS desktops and the Ubuntu 22.04 X11 baseline. Extract the package,
  launch the app, and unlock a synthetic PDF. Record the OS version,
  architecture, SHA-256, whether system Python is installed, and the outcome.
- [ ] Check the packaged workspace in Light and Dark at default and minimum
  sizes. Verify the panels stack, keyboard focus stays visible, and files,
  passwords, and the output folder survive resizing. Confirm the footer
  displays progress, cancellation, and results for a synthetic batch.
- [ ] Generate checksums for the final distributable files. Signing,
  notarization, or repackaging changes the bytes covered by the candidate
  checksums. Use the changelog for user-facing notes and include the final
  packages and their companion notices in the approved release.

## Build outputs

Run `python packaging/build.py` on each target operating system and
architecture. PyInstaller does not cross-compile these artifacts.

The table records earlier candidate builds. Rebuild the packages with the
redesigned workspace and record their verification in [Release status](PROGRESS.md).

| Target | Artifact | Build status |
|---|---|---|
| Windows 11 x64 | `PDF-Unlocker-Windows-x64.exe` | Built and smoke-tested locally |
| macOS arm64 | `PDF-Unlocker-macOS-arm64.zip` containing the `.app` bundle | Source tests passed on macOS 15. Package validation is pending |
| Linux x64 | `PDF-Unlocker-Linux-x64.tar.gz` containing the app | Built on Ubuntu 22.04 and smoke-tested from the extracted archive under X11 without system Python |

The build helper generates the Windows `.ico` and macOS `.icns` from the
application SVG, includes QSS/SVG resources and Qt/pikepdf dependencies, then
launches the executable with `--packaging-smoke-test`. For macOS and Linux,
the executable comes from a fresh extraction of the final archive. The smoke
test initializes Qt and unlocks a temporary encrypted PDF. Use
`--native-smoke` to exercise the native display backend, or run the same
command through `xvfb-run -a` to exercise Linux X11. The helper refuses to
overwrite an existing artifact.

Each target includes `LICENSE`, `THIRD_PARTY_NOTICES.txt`, and
`BUILD_MANIFEST.txt` beside the Windows executable or inside the archive.
The manifest records installed versions, build host and Python details, and
the paths of native binaries collected by PyInstaller.

Every target uses the same hash-verified wheels as source validation.
The smoke test reports the qpdf version loaded by the packaged executable.
The build stops before publication if that version is below 12.4.3 or a
prerelease, or the packaging interpreter is older than CPython 3.12.16.
Record the reported version and artifact checksum for each target.
The current dependency set remains blocked until it supplies a patched qpdf
library. See [qpdf release notes](https://qpdf.readthedocs.io/en/latest/release-notes.html).

## Package validation and distribution

The **Validate local package builds** workflow accepts manual dispatches on
protected main. All three jobs invoke the gated build helper. The workflow
contains no artifact uploads. Enable a separately approved distribution path
only after a fixed qpdf and a maintained interpreter are verified on all
three targets.

Once approval is recorded, build on each native target, verify the qpdf
version reported by each packaged executable, keep the Windows companions
with its executable, and record SHA-256 checksums for the final files.

## Platform compatibility and signing

- **Windows:** the local build ran on Windows 11 x64. The `.exe` bundles the
  interpreter and runtime libraries and does not require a separate Python
  installation. It is not code-signed; Windows reputation warnings may occur.
- **macOS:** build on Apple Silicon with macOS 15 or later. The app bundles are
  unsigned and unnotarized. Gatekeeper may block or warn about them; do not
  claim that an unsigned download bypasses Gatekeeper. Distribution normally
  requires an Apple Developer ID signing certificate, hardened runtime,
  suitable entitlements, notarization, and ticket stapling.
- **Linux:** the intended baseline is Ubuntu 22.04 x86_64 (glibc 2.35) and
  newer compatible systems. Build on that baseline to avoid depending on a
  newer glibc. For Qt's X11/xcb platform, expect runtime libraries/packages
  covering EGL/GL, X11/X11-xcb, xcb and its render/shape/randr/xfixes/xkb/sync/
  shm/ICCCM/keysyms/image/cursor/util components, xkbcommon and xkbcommon-x11,
  fontconfig, freetype, glib, SM, and ICE. On Ubuntu these commonly map to
  `libdbus-1-3`, `libegl1`, `libgl1`, `libx11-6`, `libx11-xcb1`, `libxcb1`,
  `libxcb-render0`, `libxcb-render-util0`, `libxcb-shape0`, `libxcb-randr0`,
  `libxcb-xfixes0`, `libxcb-xkb1`, `libxcb-sync1`, `libxcb-shm0`,
  `libxcb-icccm4`, `libxcb-keysyms1`, `libxcb-image0`, `libxcb-cursor0`,
  `libxcb-util1`, `libxkbcommon0`, `libxkbcommon-x11-0`, `libfontconfig1`,
  `libfreetype6`, `libglib2.0-0`, `libsm6`, and `libice6`. Qt's
  [Linux requirements](https://doc.qt.io/qt-6/linux-requirements.html) list
  platform-plugin dependencies; verify the exact set with `ldd` against the
  packaged libraries on the baseline. Wayland behavior and AppImage packaging
  are not verified; no AppImage is produced.

The Linux candidate passed under Xvfb in an Ubuntu 22.04 container without
system Python. Windows passed with Python removed from `PATH` on the build
host. Clean Windows and macOS desktop runs and macOS deployment-version
compatibility remain unverified.

## Source and asset provenance

Keep the MIT notice with source publications. Confirm the rights to publish
the bundled SVG icon and README screenshot. Test PDFs are generated from
synthetic fixtures in the test suite. Record owner approval for source assets
and verify that published screenshots and metadata contain no private data.

## Third-party distribution review

The top-level `LICENSE` applies the MIT License to PDF Unlocker project code;
it does not replace or extend licenses for bundled third-party components.
The build-generated `THIRD_PARTY_NOTICES.txt` enumerates runtime distributions
and copies license files present in their installed package metadata. It is
included in each artifact and, for Windows, emitted beside the executable.
The project `LICENSE` is also included beside the Windows executable and at the
root of the macOS and Linux distributions.

The current dependency metadata identifies the following issues for a final
distribution review:

- `PySide6-Essentials`/Shiboken metadata offers
  `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. Qt states LGPL v3 is an
  available option when its terms are met. Depending on the selected path,
  obligations can include prominent notices, copies of the applicable LGPL
  and GPL texts, source/relinking or replaceable-library requirements, and
  permission to reverse-engineer for debugging modifications. PyInstaller
  one-file packaging can complicate replacing bundled Qt libraries and needs
  specific review before distribution.
- Qt's wheel contains a Qt commercial-license reference rather than a complete
  per-plugin open-source notice set. Qt recommends acknowledging third-party
  components actually shipped; the exact Qt modules/plugins and their SBOMs
  must be matched to each platform artifact. The generated notice points to
  the [Qt licensing terms](https://doc.qt.io/qt-6/licensing.html) and
  [Qt third-party component notices](https://doc.qt.io/qt-6/licenses-used-in-qt.html),
  but does not claim that those Qt notices are complete.
- `pikepdf` declares MPL-2.0 and its wheel supplies license texts and notices
  for bundled components such as qpdf and OpenSSL. Its Windows wheel also
  identifies Microsoft Visual C++ runtime redistribution conditions.
- Other runtime dependencies, including Pillow and lxml, provide package
  license metadata/files which the generated notice copies. Recheck the
  generated notice and native-wheel licenses for every target build.
- PyInstaller is build-only and its documented GPL exception permits generated
  bundles to be distributed under another license subject to dependencies'
  terms; PyInstaller's license/acknowledgement itself is not required in the
  application bundle. See the [PyInstaller license](https://pyinstaller.org/en/stable/license.html).

For each candidate, compare the paths in `BUILD_MANIFEST.txt` with the
runtime distribution entries and license texts in `THIRD_PARTY_NOTICES.txt`.
Match Qt libraries and platform plugins to their Qt SBOM and component
notices. Review any native libraries shipped outside the Python wheel license
inventory, including the bundled CPython runtime and platform runtime
libraries. Record the resulting notice, source availability, and relinking
requirements alongside the artifact checksum.

The Windows candidate built from a fresh environment contains these groups.

| Native files in the Windows manifest | Notice or remaining review |
|---|---|
| `python312.dll`, `python3.dll`, and CPython extensions | Bundled CPython 3.12.10 license text |
| `pikepdf/_core`, `pikepdf.libs/qpdf30-*.dll`, and the pikepdf runtime DLL | pikepdf 10.18.3 wheel notices, including qpdf, its statically linked libraries, and the Microsoft runtime entry |
| `PIL/` and `lxml/` extensions | Pillow 13.0.0 and lxml 6.2.1 wheel notices |
| Qt Core, Gui, Network, SVG and Widgets DLLs, PySide6 and Shiboken bindings, and plugins including `qwindows.dll` | PySide6 Essentials and Shiboken 6.12.1 notice entries. Match the collected plugins to their Qt component notices and review Qt replacement and relinking. |
| Additional Visual C++ and Universal CRT files, standalone OpenSSL libraries, and `opengl32sw.dll` | Verify origins and redistribution texts for the exact binaries before public distribution. |

The tested Linux archive includes `libpython3.12.so.1.0`, a bundled
`libqpdf`, and Qt libraries and plugins including `libQt6Core.so.6` and
`libqxcb.so`. Its notices include CPython 3.12.16, pikepdf 10.18.3, PySide6
Essentials 6.12.1, and Shiboken 6.12.1. The Qt component notices and
redistribution review still apply to these binaries and their dependencies.

Owner decisions for public distribution remain pending. Record the chosen Qt
licensing and library replacement arrangement, the Windows and macOS signing
and notarization arrangements, and authorization to publish in
[Decisions](DECISIONS.md) after approval.
