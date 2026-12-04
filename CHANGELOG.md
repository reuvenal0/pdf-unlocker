# Changelog

## 0.1.0 release candidate

- Limit packaged platform support to Windows x64, Apple Silicon macOS, and Ubuntu x64.
- Use private output staging and keep the selected source open throughout authentication.
- Browse files and folders without persistent dialog history.
- Clear stale queue results on rescan and reuse names when a file produces no output.
- Verify the qpdf version from inside each packaged application before staging.

- Unlock batches of PDFs offline with passwords supplied for the current run.
  Add files and folders by selection or drag and drop, with optional recursive
  scanning.
- Follow per-file progress, cancel a batch, and open the output folder from
  the app. Verified outputs preserve source PDFs and use numbered suffixes
  when names are occupied.
- Use a two-pane workspace that stacks on narrow windows, with a document
  drop area, readable per-file statuses, and batch actions in a fixed footer.
- Choose Light, Dark, or System appearance from the window header.
- Passwords are masked by default. Passwords and nicknames stay available
  between batches during the current session.
- Explain denied output-folder access in batch results, with a Windows
  Security hint for possible Controlled folder access blocks.
- Prepare standalone packages for Windows x64, macOS arm64 and x64, and
  Linux x64. See the [release status](docs/PROGRESS.md) for verification.
