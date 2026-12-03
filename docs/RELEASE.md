# Release

There are no release artifacts or release automation in M0. Packaging is
deferred until the application and its runtime behavior are implemented.

Future releases should run the full validation suite, build platform-specific
artifacts, smoke-test them where feasible, and publish checksums with the
artifacts. Creating public releases requires explicit authorization.

Before distributing an artifact, select and add a license for this project and
include required third-party notices. The audited runtime packages report
PySide6 6.12.1 under `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` and
pikepdf 10.18.3 under `MPL-2.0`; pikepdf's distribution also includes
third-party notices. PyInstaller 6.22.3 is a development dependency and reports
GPLv2-or-later with a special exception for applications it packages. Confirm
the applicable terms and notice requirements for the final distribution
format. This repository currently has no top-level `LICENSE` or `NOTICE`.
