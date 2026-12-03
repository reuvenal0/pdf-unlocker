# Security

The application is intended to work offline and process only documents users
are authorized to access. Password cracking, remote recovery, telemetry, and
persistent password storage are out of scope.

The password widget masks entries by default and keeps them in process memory.
Passwords are passed only to the batch worker, are not written to `QSettings`
or logs, and are cleared from the GUI (including undo history) when processing
starts, when explicitly cleared, or when the window closes. The worker drops
its password tuple on exit. This is not memory zeroization: Python strings are
immutable, and Python, Qt, the operating system, swap, or crash dumps may
retain copies.

The core leaves source PDFs unchanged, writes to a temporary file in the
selected output directory, verifies the result, and publishes with an atomic
no-clobber hard link. It has no weaker overwrite fallback. Temporary-file
permissions are restrictive on POSIX; on Windows, ACLs are inherited from the
output directory. Cancellation is cooperative and cannot interrupt a pikepdf
operation already in progress.

The application has no network or telemetry functionality. It is not a PDF
malware sandbox and does not remove malicious content; users should only open
documents they trust. No file-size or processing-time limit is imposed.
