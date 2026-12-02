# M1 — PDF Decryption Engine

## Baseline and constraints

- M1 is scoped after the M0 baseline commit `a2ca108` and has been approved for
  implementation.
- The project venv is Python 3.12.10 with pikepdf 10.18.3. Probes confirmed
  `Pdf.open(..., password=...)`, `Pdf.is_encrypted`,
  `Pdf.save(..., encryption=False)`, context-manager use, and
  `pikepdf.PasswordError` for a wrong password. A synthetic encrypted PDF
  reopened as unencrypted after saving with `encryption=False`.
- Keep core code Qt-independent, use `pathlib`, never mutate source PDFs, never
  expose/persist passwords, and preserve `unlock_pdfs.py`.
- TDD: add focused failing tests for each increment, implement only enough to pass, then run relevant tests and Ruff/mypy. M1.5 adds real-pikepdf integration tests and a security-invariant review.

## Incremental tasks

### M1.1 — Domain models and engine contracts

- **Files:** Create `src/pdf_unlocker/models.py`, `src/pdf_unlocker/core/__init__.py`, and `src/pdf_unlocker/core/pdf_engine.py`; add `tests/unit/test_models.py` and `tests/unit/test_pdf_engine.py`.
- **Public interfaces:** `FileStatus`; immutable, slotted `ProcessingResult(source, destination, status, attempts=0, error=None)`; `unlock_pdf(source: Path, output_directory: Path, passwords: tuple[str, ...]) -> ProcessingResult`.
- **Expected behavior:** Specify the engine contract and structured terminal statuses before PDF I/O is implemented. Passwords are runtime arguments only and are excluded from result objects, representations, and error text. Keep models independent of Qt and pikepdf.
- **Edge cases:** Empty password sequence, empty-string password, whitespace-preserving password values, duplicate passwords, and absence of password data in results.
- **Tests:** Model construction/immutability and enum values; contract-level result typing and secret-safe representations.
- **Acceptance:** Typed, test-covered contracts establish status/result behavior without introducing GUI or persistence coupling. Defer batch summary and scanning configuration until batch processing needs them.

### M1.2 — PDF encryption detection and password authentication

- **Files:** Modify `src/pdf_unlocker/core/pdf_engine.py`; extend `tests/unit/test_pdf_engine.py`; add synthetic PDF fixtures in `tests/conftest.py` only if shared fixtures are warranted.
- **Public interfaces:** Implement the M1.1 `unlock_pdf` contract and internal pikepdf adapter/helpers as needed; do not expose pikepdf objects.
- **Expected behavior:** Open with candidate passwords in input order, remove exact duplicates without reordering, stop at first successful authentication, and distinguish unencrypted input, wrong passwords, malformed PDFs, and unsupported encryption. Empty-password encrypted PDFs are supported. Do not trim or normalize passwords; do not retry after non-password errors.
- **Edge cases:** Unencrypted, corrupted, empty-password, Unicode and whitespace passwords; AES-128, AES-256, and legacy formats supported by the installed pikepdf/QPDF build; wrong password before a later valid password.
- **Tests:** Verify statuses and attempt counts, order/deduplication/early stop, no password in failures, and explicit handling of `PasswordError` versus parse/I/O errors.
- **Acceptance:** Detection/authentication outcomes are structured and correctly classified; no password is logged, stored, or echoed.

### M1.3 — Safe unencrypted output generation

- **Files:** Create `src/pdf_unlocker/core/output_service.py`; modify `src/pdf_unlocker/core/pdf_engine.py`; add `tests/unit/test_output_service.py` and extend engine unit tests.
- **Public interfaces:** Internal output operations for secure temporary creation, verified-output publication, and cleanup; retain the public `unlock_pdf` interface.
- **Expected behavior:** Create an unpredictable temporary file in the destination directory with restrictive permissions where supported; save with `encryption=False`; never write through to the source. Reject source/destination aliases and unsafe destination symlinks. Publish via same-directory `os.link(temp, destination)` as the atomic no-clobber operation, then remove the temporary link. Treat unsupported hard links/filesystems as an explicit safe failure; never fall back to `exists()` plus replace or expose a partial final file.
- **Edge cases:** Existing destination and broken symlink, concurrent destination creation, source equal to or aliased by destination, invalid/unwritable destination, disk-full/write error, cleanup failure, and filesystems without hard-link support.
- **Tests:** Preserve source bytes/hash; destination remains unchanged on collision; race a competing destination creation; assert temporary cleanup and no partial published file on failure; exercise actual hard-link behavior on supported CI filesystems.
- **Acceptance:** Successful outputs are new files and source bytes remain unchanged; publication cannot overwrite a concurrent or existing destination; failures leave no incomplete published output.

### M1.4 — Output verification and error handling

- **Files:** Modify `src/pdf_unlocker/core/output_service.py` and `src/pdf_unlocker/core/pdf_engine.py`; extend engine/output unit tests.
- **Public interfaces:** Internal verification helper; public `unlock_pdf` returns the established structured result for verification and filesystem failures.
- **Expected behavior:** Before publication, reopen the temporary PDF without a password, confirm it is unencrypted, nonempty, and has the source page count. Classify verification failure separately; classify expected input, password, unsupported-encryption, and I/O errors without swallowing unrelated programming errors. Clean temporary artifacts on all failed paths.
- **Edge cases:** Empty/corrupt generated output, output still encrypted, wrong page count, unreadable verification output, permission/disk-space failures, and cleanup when verification fails.
- **Tests:** Inject/reproduce each verification failure; assert no final output and temp cleanup; validate result status, safe error text, and attempt counts.
- **Acceptance:** Only verified output is published; failures are explicit and leave no partial final artifact.

### M1.5 — Integration tests and security review

- **Files:** Add `tests/integration/test_pdf_engine.py`; extend shared synthetic fixtures only as needed; update `docs/PROGRESS.md` after implementation and checks pass. Do not modify `unlock_pdfs.py`.
- **Public interfaces:** No new public API; validate end-to-end `unlock_pdf`.
- **Expected behavior:** Exercise real pikepdf encryption, authentication, output, verification, and publication in pytest temporary directories. Review source integrity, password handling, temporary-file lifecycle/permissions, symlink/alias handling, and no-clobber behavior against M1 invariants. Document filesystem limitations discovered.
- **Edge cases:** Wrong and later-correct password, empty password, Unicode/whitespace, already-unencrypted and corrupt PDFs, destination collision/race, and injected write/verification failures.
- **Tests:** Use only programmatically generated PDFs; hash source before/after; reopen success output without a password and check encryption/page count; assert failures publish nothing, preserve existing destinations, clean temporary files, and reveal no password in results/errors.
- **Acceptance:** Relevant tests, Ruff lint/format checks, and mypy pass in the project venv; security review finds no source mutation, password disclosure, unsafe overwrite, or leaked temporary output. Record actual results/limitations in `docs/PROGRESS.md`.

## Confirmed decisions

- Use same-directory `os.link` for atomic no-clobber publication; fail safely if hard links are unsupported rather than use a weaker fallback.
- Keep M1.1 limited to file-level domain types and the engine contract; defer `BatchSummary` and batch/scanning configuration to M2.
