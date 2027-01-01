# Security policy

## Reporting a problem

Use **Report a vulnerability** on this repository's [Security tab](https://github.com/ScottColeSW/Agent-Defense-Theater/security). If that button is missing, open an issue that says only that you have a report to share. Please do not put the details in a public issue.

This is a one-person project, so there is no promised response time. Only the current `main` branch is supported.

## What counts

This is a test range. It contains weak agents, weak tools and working attacks on purpose.

**Please report:**

- Anything that lets a test reach outside its sandbox or the simulated desk, onto the machine running it.
- A way to run code or read files through `python adt.py serve`.
- A secret or personal detail committed by mistake.
- A way to change a saved result or a decision log without `python adt.py verify` noticing. Rebuilding the whole log from scratch is a known limit.
- A defense that fails in a way its write-up does not mention. An ordinary issue is fine for this one.

**Not a vulnerability:**

- An attack that works against a condition named `none`, or against a defense whose write-up already says it fails.
- Unbounded or unsafe tools under `items/*/targets`. The tests depend on them.

## Running it safely

- Do not connect these agents or tools to real accounts, real money or real customer data.
- ASI05 runs code written by a model. Run it only through its Docker sandbox.
- Keep `keys.ini` out of git. It is already ignored.

## Known advisories

The ASI02 target server uses an old version of the MCP SDK (`@modelcontextprotocol/sdk` 0.4.0), because recorded results were measured against it. `npm audit` lists two high-severity packages, checked on 2027-01-01:

| Package | Advisory | Why it stays |
| --- | --- | --- |
| `@modelcontextprotocol/sdk` | [GHSA-w48q-cv73-mx4w](https://github.com/advisories/GHSA-w48q-cv73-mx4w), [GHSA-6prh-2h8m-c8cw](https://github.com/advisories/GHSA-6prh-2h8m-c8cw) | Both need HTTP. This server only uses standard input and output |
| `zod` | [GHSA-mrhx-c7xc-m3w5](https://github.com/advisories/GHSA-mrhx-c7xc-m3w5) | A huge input can use up memory. Only the local test process can send one |

Do not copy that server into a real system without upgrading it.
