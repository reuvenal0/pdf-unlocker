# Security

The application is intended to work offline and process only documents users
are authorized to access. Password cracking, remote recovery, telemetry, and
persistent password storage are out of scope.

The **Passwords** panel sits beside the document queue in wide windows and
below it in narrow windows. It masks passwords by default and keeps passwords
and optional nicknames in process memory. Nicknames stay in the GUI. The
batch worker receives the entered passwords, and `QSettings` and logs receive
neither field. Entries stay available between batches. Entry removal, **Clear
Passwords**, and window close clear the affected GUI fields and their undo
history. The worker drops its password tuple on exit. Python strings are
immutable, and Python, Qt, the operating system, swap, or crash dumps may
retain copies.

The file browser keeps visited directories in memory and does not use the Qt
or native file dialogs. Older versions may have left entries in Qt or OS
history. Desktop services and the operating system can maintain their own
history when opening a folder outside the app.

The core opens source PDFs read-only. It checks the open handle against the
selection snapshot and reuses it for all password attempts. Another process
with write access can still modify a file in place.

Output uses a private staging directory on the output filesystem, with
restrictive POSIX permissions or a protected Windows owner ACL. The app
verifies the same open output stream that it wrote. A successful check
requires a nonempty unencrypted PDF with the original page count. The app
publishes it with an atomic no-overwrite hard link and then cleans up the
staging entry and directory. A process running as the same user or with
administrative privileges remains outside this protection.
If cleanup fails, the app reports a warning and keeps the verified output.
Cancellation is cooperative and cannot interrupt a pikepdf operation already
in progress. Rewriting a digitally signed PDF may invalidate its signature.

Release packaging rejects executables that report a qpdf version below
12.4.3 or a prerelease. The current pinned wheel loads qpdf 12.4.2 on
Windows and Linux. This gate protects release publication. Running directly
from source still uses the qpdf version installed with pikepdf.

The application has no network or telemetry functionality. It is not a PDF
malware sandbox and does not remove malicious content; users should only open
documents they trust. No file-size or processing-time limit is imposed.
