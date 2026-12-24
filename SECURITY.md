# Security policy

## Scope

Hera Quant AI is an early research prototype and is not designed to execute
live orders. The current source does not include broker credentials or
production trading infrastructure. Historical archives may be retained for
reference; the current default branch is the recommended code for review.

## Reporting a vulnerability

For a suspected security issue, first check whether the repository's
Security tab offers a private vulnerability reporting option. If available,
use that option. Otherwise, use a private contact channel listed by the
repository owner on GitHub, if available, to request a secure reporting
channel.

Do not create a public issue containing exploit details, credentials, account
information, or private data. A useful initial report includes the affected
file or version, a concise description, impact, and reproduction steps that
do not expose secrets. Please do not test systems without authorization.

There is no guaranteed response or remediation timeframe. This is an early
project, not a managed vulnerability reward program.

## Handling data and secrets

Never commit exchange or broker credentials, API keys, private keys, payment
information, customer data, or licensed datasets. If a secret is accidentally
published, revoke or rotate it promptly and remove it from affected
repositories and build artifacts as appropriate. Deleting a current file
alone does not erase its Git history.
