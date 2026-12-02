# M2 — File Management and Batch Processing

## Scope

Build the file-discovery and batch-processing layer on the M1 PDF engine. Keep
all new behavior independent of Qt. Do not start GUI or responsive-worker work
from M3/M4.

## Design

- `discover_pdfs(inputs, recursive=False)` returns ordered PDF paths and
  controlled per-input discovery errors. Directories are traversed in stable
  name order; recursion is opt-in. Accept `.pdf` case-insensitively and
  deduplicate paths by resolved identity while preserving first occurrence.
- Do not recurse into symbolic-link directories. Accept a selected or
  discovered symbolic-link file only when it resolves to a regular PDF; its
  resolved target participates in duplicate detection. Discovery failures are
  represented as `ProcessingResult` values with safe messages rather than
  aborting other inputs.
- Batch processing is sequential and returns one terminal result for each
  unique discovered PDF plus each discovery failure. `CancellationToken` is
  thread-safe and cooperative: cancellation is checked between documents, not
  inside pikepdf operations. Remaining documents receive `CANCELLED`.
- Progress callbacks receive `(completed, total, result)` after each terminal
  result, including discovery failures and cancelled files. A callback error is
  not hidden.
- `BatchSummary` stores the immutable result tuple and derives total,
  unlocked, already-unlocked, failed, and cancelled counts from those results.
- Keep output generation and verification in M1. For duplicate output names,
  choose the first unused basename, then append ` (2)`, ` (3)`, and so on before
  the suffix. Existing files and symlinks reserve names. A concurrent creation
  after allocation remains a safe `OUTPUT_EXISTS` result from M1's atomic
  publisher; never overwrite or retry with a weaker operation.

## Validation plan

Cover mixed files and directories, recursive and flat discovery, case-variant
extensions, Unicode/Hebrew and whitespace paths, duplicates and symlinks,
invalid/inaccessible inputs, deterministic output names and pre-existing
destinations, sequential execution, per-file failures, cancellation at start
and mid-batch, progress ordering, and summary counts. Run the full suite, Ruff
lint/format, mypy, and separate core/overall coverage checks. Review the final
diff for Qt coupling, unsafe output behavior, and error/password disclosure.
