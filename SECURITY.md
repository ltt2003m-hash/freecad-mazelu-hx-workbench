# Security Policy

## Architecture & Security Posture

`freecad-mazelu-hx-workbench` operates completely offline with zero third-party runtime dependencies:

- No network calls, telemetry, or automatic background updates.
- No subprocess execution, shell invocation, or dynamic `eval`/`exec`.
- No hardcoded shared temporary folders: all CAD exports (DXF, STL, STEP) write exclusively to user-selected paths via Qt save dialogs.

## Supported Versions

| Version | Supported |
| :--- | :---: |
| `1.1.x` | Yes |
| `< 1.1.0` | No |

## Reporting a Vulnerability

If you discover a security issue (such as unsafe path handling, file-write issues, or malformed CAD parsing/export edge cases), please report it privately rather than opening a public issue:

- **GitHub Private Security Advisory**: Use the **Security -> Advisories -> Report a vulnerability** workflow on `https://github.com/ltt2003m-hash/freecad-mazelu-hx-workbench`.
- **Direct Security Contact**: `sales@wxjnhr.com` (subject line: `[SECURITY] freecad-mazelu-hx-workbench`).

We aim to acknowledge reports within 3 business days and coordinate a fix before public disclosure.
