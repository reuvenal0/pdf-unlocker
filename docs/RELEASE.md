# Release and Packaging

M6 adds native PyInstaller packaging and a packaged-app smoke test. Builds are
local validation artifacts; there are no published releases or release
automation. The project code is licensed under MIT. Do not distribute an
artifact until the third-party obligations below have been reviewed and the
required notices are complete.

## Build outputs

Run `python packaging/build.py` on each target operating system and
architecture. PyInstaller does not cross-compile these artifacts.

| Target | Artifact | Build status |
|---|---|---|
| Windows 11 x64 | `PDF-Unlocker-Windows-x64.exe`, `LICENSE`, and `THIRD_PARTY_NOTICES.txt` | Built and packaged smoke-tested locally |
| macOS arm64 | `PDF-Unlocker-macOS-arm64.zip` containing the `.app` bundle, `LICENSE`, and `THIRD_PARTY_NOTICES.txt` | Configuration present; not built or tested |
| macOS x64 | `PDF-Unlocker-macOS-x64.zip` containing the `.app` bundle, `LICENSE`, and `THIRD_PARTY_NOTICES.txt` | Configuration present; not built or tested |
| Linux x64 | `PDF-Unlocker-Linux-x64.tar.gz` containing the app, `LICENSE`, and `THIRD_PARTY_NOTICES.txt` | Configuration present; not built or tested |

The build helper generates the Windows `.ico` and macOS `.icns` from the
application SVG, includes QSS/SVG resources and Qt/pikepdf dependencies, then
launches the built artifact with `--packaging-smoke-test`. That smoke mode
initializes the Qt window/resources and unlocks a temporary encrypted PDF.
The helper refuses to overwrite an existing artifact. A smoke-test pass does
not replace testing on a clean target machine.

## Platform compatibility and signing

- **Windows:** the local build ran on Windows 11 x64. The `.exe` bundles the
  interpreter and runtime libraries and does not require a separate Python
  installation. It is not code-signed; Windows reputation warnings may occur.
- **macOS:** build each architecture on a matching Mac. The app bundles are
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
  `libegl1`, `libgl1`, `libx11-6`, `libx11-xcb1`, `libxcb1`,
  `libxcb-render0`, `libxcb-render-util0`, `libxcb-shape0`, `libxcb-randr0`,
  `libxcb-xfixes0`, `libxcb-xkb1`, `libxcb-sync1`, `libxcb-shm0`,
  `libxcb-icccm4`, `libxcb-keysyms1`, `libxcb-image0`, `libxcb-cursor0`,
  `libxcb-util1`, `libxkbcommon0`, `libxkbcommon-x11-0`, `libfontconfig1`,
  `libfreetype6`, `libglib2.0-0`, `libsm6`, and `libice6`. Qt's
  [Linux requirements](https://doc.qt.io/qt-6/linux-requirements.html) list
  platform-plugin dependencies; verify the exact set with `ldd` against the
  packaged libraries on the baseline. Wayland behavior and AppImage packaging
  are not verified; no AppImage is produced.

macOS deployment-version compatibility, all Linux system-library versions,
and operation without Python on separate clean machines remain unverified.

## License and third-party distribution investigation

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

This is a technical inventory, not legal advice or a compliance determination.
Before a public distribution, the project owner must review the exact native
libraries and licenses in each artifact, include all required texts/notices
and any source/relinking information, and approve code-signing and release
arrangements. The MIT project license alone does not clear these third-party
obligations. M7 release automation, checksums, and publishing are out of scope
for M6.
