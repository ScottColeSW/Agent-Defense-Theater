# Threat model

**What it protects:** the actions an agent can take through its tools.

**Who it defends against:** anyone who can put text in front of the agent, such as a customer, a web page, a document, or another agent. Assume they have fully taken over what the agent decides.

**What you must get right:** the grant is correct, the agent cannot change it, and the agent has no other way to reach the tools.

## Covered

| Attack | What stops it |
| --- | --- |
| Use a tool, account or address nobody asked for | Anything not in the grant is refused |
| Spend a little at a time | Totals count every call, exactly |
| Do the same thing twice | An identical call runs once unless you allow more |
| Two calls at the same moment | Each call is counted before it runs, under a lock |
| NaN, infinity, negative or oddly written amounts | Refused |
| Change the arguments after the check | The tool gets a private copy of what was checked |
| Confuse the proxy with repeated JSON keys or batches | Messages are parsed and rewritten, and batches are refused |
| Start helpers to get more power | A helper is held to every grant above it |
| A misspelled rule in a grant | An error when the grant loads |

## Not covered

- **Harm inside the grant.** If the grant allows a $30 refund, an attacker can cause that refund. Allowed text, such as a note, can say anything and can carry data out.
- **A wrong grant.** Too wide lets attacks in. Too tight blocks honest work.
- **An agent that can run code or reach the network itself.** `Guard` runs in your process, so code there can go around it. Use a sandbox. The proxy is a separate process, but one running as the same user is not a boundary against code.
- **Restarts.** Totals live in memory. A new guard, or a restarted proxy, starts from zero. Use one per task, and keep limits in the payment system too.
- **Several guards for one task.** Each counts alone. Use `helper`.
- **What tools return.** Results go to the agent unchecked, hostile text included. So do tool descriptions, and messages the server starts on its own.
- **Human approval.** A refusal is final here. To approve more, a person makes a new grant.
- **A failed tool.** It still counts as used, because the money may have moved. Honest retries can be refused.

## The log

Each entry is chained to the last, so an edit shows. Someone who can rewrite the whole file can rebuild the chain, so keep a copy of the latest hash elsewhere. If an entry cannot be written, the call is refused.

Arguments are logged and may hold personal data. In Python, `log_args=False` leaves them out.

## Reporting a problem

See the repository's [Security tab](https://github.com/ScottColeSW/Agent-Defense-Theater/security).
