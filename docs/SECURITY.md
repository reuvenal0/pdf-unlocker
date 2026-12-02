# Security

The application is intended to work offline and process only documents users
are authorized to access. Password cracking, remote recovery, telemetry, and
persistent password storage are out of scope.

Future processing must keep passwords session-only and out of logs, leave
original PDF files unchanged, and avoid overwriting existing output files.
These are design requirements, not behavior verified by M0: PDF processing has
not been implemented. M0 contains no password-handling or PDF code.
