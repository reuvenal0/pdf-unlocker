# Architecture

The project uses a `src` layout so imports resolve from the installed package,
not accidentally from the repository root.

Future PDF-processing logic belongs under `pdf_unlocker.core` and must remain
independent of Qt. Qt-dependent presentation code belongs under
`pdf_unlocker.ui`. Application startup coordinates these layers. Filesystem
operations use `pathlib`.

M0 intentionally provides only package metadata and a non-interactive
placeholder entry point. No GUI, PDF-processing, or persistence modules are
created before they are needed.
