# Security policy

## Reporting a vulnerability

Please do not open a public issue for security problems.

Use GitHub's private reporting: **Security tab → Report a vulnerability** on
[KNIHAL/causly-analyst](https://github.com/KNIHAL/causly-analyst/security/advisories/new).

Include what you found, steps to reproduce, and the version or commit. You will get a first reply as soon as the maintainer can, and we will agree on a fix and disclosure timeline with you.

## Supported versions

The project is pre-release. Only the `main` branch is supported until v0.1.0 ships.

## Scope

In scope: the Python runtime, the sandbox, connectors, credential handling, the desktop app.

Of particular interest: sandbox escapes, leaking API keys or connector credentials, and anything that lets a web page talk to the local runtime without the access token.

Out of scope: the runtime is single-user by design and runs with the user's own permissions; that alone is not a vulnerability.
