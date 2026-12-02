# Security

The application is intended to work offline and process only documents users
are authorized to access. Password cracking, remote recovery, telemetry, and
persistent password storage are out of scope.

The M3 password widget masks entries by default, keeps them in process memory,
does not pass them to `QSettings`, and clears its fields when explicitly
cleared or when the window closes. This does not guarantee memory zeroization:
Python, Qt, the operating system, swap, or crash dumps may retain copies.

The M1/M2 core leaves source PDFs unchanged and publishes outputs without
overwriting existing files. The M3 interface does not yet invoke that core;
background execution and lifecycle integration are planned for M4. The
application is not a PDF malware sandbox and does not remove malicious content.
