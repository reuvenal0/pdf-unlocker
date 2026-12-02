I’ll review the project-specific instructions and M0 plan sections, then map them into an actionable milestone plan without modifying files.

Read 
Completed with input: {
  "path": "C:\\Users\\reuve\\code\\pdf-unlocker\\AGENTS.md"
}

Read , lines 1 to 240
Completed with input: {
  "path": "C:\\Users\\reuve\\code\\pdf-unlocker\\docs\\IMPLEMENTATION_PLAN.md",
  "view_range": [
    1,
    240
  ]
}

Read 
Completed with input: {
  "path": "C:\\Users\\reuve\\code\\pdf-unlocker\\unlock_pdfs.py"
}

"Read" failed
Completed with input: {
  "path": "C:\\Users\\reuve\\code\\pdf-unlocker\\docs\\PROGRESS.md"
}
Tool execution failed: Path does not exist

Search for `M0|Project Infrastructure|dependencies|acceptance|repository|pytest|Ruff|mypy...`

Read , lines 885 to 930
Completed with input: {
  "path": "C:\\Users\\reuve\\code\\pdf-unlocker\\docs\\IMPLEMENTATION_PLAN.md",
  "view_range": [
    885,
    930
  ]
}

Read , lines 1200 to 1335
Completed with input: {
  "path": "C:\\Users\\reuve\\code\\pdf-unlocker\\docs\\IMPLEMENTATION_PLAN.md",
  "view_range": [
    1200,
    1335
  ]
}

Read , lines 1420 to 1485
Completed with input: {
  "path": "C:\\Users\\reuve\\code\\pdf-unlocker\\docs\\IMPLEMENTATION_PLAN.md",
  "view_range": [
    1420,
    1485
  ]
}

Read , lines 1550 to 1576
Completed with input: {
  "path": "C:\\Users\\reuve\\code\\pdf-unlocker\\docs\\IMPLEMENTATION_PLAN.md",
  "view_range": [
    1550,
    1576
  ]
}

Find files matching `{pyproject.toml,.gitignore,README*,requirements*.txt,docs/**,.github/**,src/*...`

# M0 — Project Infrastructure

## 1. Scope

M0 establishes a clean, installable, testable Python 3.12 project. It should not implement PDF decryption, GUI behavior, or packaging workflows beyond enough packaging metadata to prepare for later milestones.

This milestone corresponds to `the M0 tasks and acceptance criteria`.

The existing repository currently contains `unlock_pdfs.py`, `AGENTS.md`, and `IMPLEMENTATION_PLAN.md`. The `docs/PROGRESS.md` file required by the repository workflow does not yet exist.

## 2. Proposed repository structure

Retain the existing script initially as a behavioral reference. Do not delete it in M0 because unrelated work or future migration decisions may depend on it.

```text
pdf-unlocker/
├── .github/
│   └── workflows/
│       └── ci.yml
├── src/
│   └── pdf_unlocker/
│       ├── __init__.py
│       ├── __main__.py
│       ├── application.py
│       ├── models.py
│       ├── exceptions.py
│       ├── core/
│       │   ├── __init__.py
│       │   └── __init__.py
│       ├── ui/
│       │   └── __init__.py
│       ├── config/
│       │   └── __init__.py
│       └── resources/
│           ├── icons/
│           └── styles/
│               └── .gitkeep
├── tests/
│   ├── conftest.py
│   ├── unit/
│   ├── integration/
│   └── ui/
│       └── __init__.py
├── packaging/
│   └── pdf_unlocker.spec
├── docs/
│   ├── ARCHITECTURE.md
│   ├── SECURITY.md
│   ├── DEVELOPMENT.md
│   ├── RELEASE.md
│   ├── DECISIONS.md
│   ├── IMPLEMENTATION_PLAN.md
│   └── PROGRESS.md
├── unlock_pdfs.py
├── .gitignore
├── pyproject.toml
├── AGENTS.md
└── README.md
```

M0 may create only directories that are immediately useful. Empty package directories should contain only minimal `__init__.py` files.

Relevant structural decisions:

- Use a `src` layout to prevent accidental imports from the repository root.
- Keep all future PDF logic under `pdf_unlocker.core`.
- Keep all Qt-dependent code under `pdf_unlocker.ui`.
- Put application metadata and public data types in `models.py`.
- Keep tests separate from runtime source code.
- Do not move or rewrite `unlock_pdfs.py` in M0 unless migration is part of the implementation task.

## 3. Proposed package configuration

Create `pyproject.toml` with:

- Package name: `pdf-unlocker`.
- Import name: `pdf_unlocker`.
- Python requirement: `>=3.12,<3.13`.
- Editable-package support.
- `src/` package discovery.
- Project metadata and version.
- Runtime dependencies.
- Optional development dependencies.
- PyInstaller as a development dependency.
- Ruff, mypy, pytest, pytest-cov, and pytest-qt configuration.
- Console entry point for `python -m pdf_unlocker`.

### Runtime dependencies

| Dependency | Purpose |
|---|---|
| `PySide6` | Desktop UI |
| `pikepdf` | PDF decryption and output generation |

The package should pin or constrain versions only after dependency compatibility is verified. Avoid unnecessary speculative upper pins.

### Development dependencies

| Dependency | Purpose |
|---|---|
| `pytest` | Test runner |
| `pytest-cov` | Coverage reporting |
| `pytest-qt` | Qt widget testing |
| `Ruff` | Linting and formatting |
| `mypy` | Static type checking |
| `PyInstaller` | Standalone packaging |

Runtime and development dependencies should be separated with a `[project.optional-dependencies]` or equivalent configuration.

## 4. Proposed tool configuration

### Ruff

Configure:

- Target Python 3.12.
- Line length of 88 or another project-wide documented value.
- Standard import sorting.
- `pyupgrade`, bugbear, or similarly low-risk core rules where compatible.
- Explicit exclusions for generated, build, and virtual-environment directories.
- Formatting through Ruff rather than Black.

Initial lint rules should remain practical. Do not enable broad, disruptive policies that cause unrelated existing-script failures before M0 is established.

### mypy

Configure:

- `python_version = "3.12"`.
- Strict checking for newly implemented package modules.
- Existing `unlock_pdfs.py` may initially remain outside `mypy src` and be migrated or analyzed later.
- No global `Any` suppression.
- Third-party package stubs or `ignore_missing_imports` only where genuinely unavailable.

The initial implementation target should be `mypy src`, with no incomplete package modules excluded merely to obtain a passing result.

### pytest

Configure:

- `testpaths = ["tests"]`.
- Strict marker and warning policies only if the initial suite is compatible.
- Coverage target for future milestones rather than an M0 percentage requirement.
- `pytest-qt` only where Qt tests are present.
- Temporary directories for filesystem tests.
- Synthetic PDF fixtures rather than committed personal documents.

## 5. Application entry point

M0 should provide only enough application startup code to verify importability and execution.

Recommended behavior:

- `python -m pdf_unlocker` prints a placeholder version or startup message.
- `pdf_unlocker.application` exposes a minimal application launch function.
- `pdf_unlocker.__init__.py` exposes the package version or minimal public metadata.
- No password prompt or PDF processing is required.

At this stage, Qt initialization is optional. The entry point should avoid performing GUI work until the GUI milestone.

## 6. Initial files and documentation

Create:

- `README.md` with project summary and short setup instructions.
- `docs/ARCHITECTURE.md` describing the intended separation of core and UI.
- `docs/SECURITY.md` covering password memory, source immutability, and output collision safety.
- `docs/DEVELOPMENT.md` covering setup and validation commands.
- `docs/RELEASE.md` covering the future release process.
- `docs/DECISIONS.md` recording key M0 decisions.
- `docs/PROGRESS.md` with M0 status and validation results.

The final implementation workflow also requires updating progress after implementation, as defined in `AGENTS.md`.

## 7. Configuration files

Create `.gitignore` covering:

- Python bytecode and cache directories.
- Virtual environments.
- Build and distribution directories.
- PyInstaller output.
- Local coverage data.
- IDE-specific settings that are not intentionally shared.
- OS-generated files.
- Local environment variable files containing secrets.
- Generated test output.

Do not ignore source files, lock-like dependency declarations, or project documentation.

M0 CI should at minimum run:

- Python 3.12 setup.
- Dependency installation.
- Editable installation.
- Ruff lint.
- Ruff format check.
- mypy.
- pytest.
- Coverage reporting.

It is reasonable to restrict the initial CI matrix to Ubuntu. Cross-platform CI can be expanded in later milestones once Qt GUI tests and platform-specific packaging requirements are introduced.

## 8. Development commands

Document these commands consistently:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m pdf_unlocker
ruff check .
ruff format --check .
mypy src
pytest
pytest --cov=pdf_unlocker --cov-report=term-missing
```

For macOS and Linux, document activation with:

```bash
source .venv/bin/activate
```

For PowerShell, continue to document the Windows activation command rather than relying on bash syntax.

Document a UTF-8-safe `PYTHONPATH` or `src` layout expectation, although editable installation should make it unnecessary for normal development.

## 9. Initial tests

M0 tests should verify infrastructure rather than PDF behavior.

### Package tests

- `import pdf_unlocker` succeeds.
- `pdf_unlocker.__version__` exists and is a string.
- `python -m pdf_unlocker` can reach a deterministic placeholder result.

### Entry-point tests

- The application entry function can be invoked without launching an interactive UI.
- Invalid or unexpected startup arguments produce a defined result if argument parsing is introduced.

### Configuration tests

- A fixture verifies the test suite runs in a temporary directory.
- Basic typed dataclass/model imports succeed once `models.py` is created.

### No-PDF placeholder test

- A unit test confirms the package can initialize independently of pikepdf or Qt.
- Qt-dependent tests should not run unless PySide6 is imported successfully.

### Structural test

- Importing all newly created package modules succeeds.
- No M0 module opens a PDF or prompts for a password.

M0 should avoid claiming PDF safety validation from infrastructure tests. The existing script's invariants must be tested in M1.

## 10. Risks

| Risk | Mitigation |
|---|---|
| Dependency incompatibilities | Verify versions against Python 3.12 before installation or pinning |
| Qt binary/package size | Keep PySide6 in runtime dependencies and defer packaging optimization |
| pikepdf native dependencies | Document platform requirements and test imports on supported platforms |
| Strict mypy errors in M0 scaffolding | Begin strict checking on actual modules, without disabling entire rule groups |
| Ruff rules conflicting with existing script | Limit M0 lint scope or configure explicit legacy exclusions while preserving source quality |
| Ruff and mypy versions changing behavior | Record verified versions and update intentionally |
| Empty package files giving false validation confidence | Add import, entry-point, and configuration smoke tests |
| Sensitive password handling | Ensure no M0 code stores or logs passwords |
| Source overwrite | M0 must not modify `unlock_pdfs.py` |
| CI configuration before runner verification | Start with Ubuntu and validate labels before adding a platform matrix |
| `pypdf` versus `pikepdf` confusion | The existing script uses `pypdf`; the target architecture in `IMPLEMENTATION_PLAN.md` uses pikepdf |

## 11. Implementation sequence

1. Inspect repository status and preserve unrelated changes.
2. Add `.gitignore`.
3. Create `src/pdf_unlocker` package directories.
4. Add package metadata and `pyproject.toml`.
5. Create a minimal package version and entry point.
6. Add M0 documentation skeletons and update the plan/progress records.
7. Add minimal import and entry-point tests.
8. Configure test and coverage settings.
9. Configure Ruff and mypy.
10. Add Ubuntu CI for the core validation commands.
11. Create a minimal PyInstaller spec only if M0 explicitly includes packaging readiness; otherwise defer meaningful executable configuration to M6.
12. Run the documented validation commands.
13. Review and correct failures.
14. Update `docs/PROGRESS.md` with actual outcomes.

## 12. Acceptance criteria

M0 is complete only when all of the following are true:

- Editable installation succeeds with `python -m pip install -e ".[dev]"`.
- `import pdf_unlocker` succeeds.
- `python -m pdf_unlocker` executes successfully.
- The test suite discovers and executes initial tests successfully.
- Ruff linting passes.
- Ruff format checking passes.
- mypy passes for the implemented package modules.
- The repository uses the documented `src` layout.
- Runtime and development dependencies are declared in `pyproject.toml`.
- `.gitignore` excludes generated environments and artifacts.
- Documentation skeletons and `docs/PROGRESS.md` exist.
- CI configuration is syntactically valid and runs the expected validation commands.
- No passwords or personal PDF documents are committed.
- No original PDF-processing behavior is silently changed in M0.
- Actual test and lint results are recorded in progress documentation.