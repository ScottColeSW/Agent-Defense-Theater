# Verification crosswalk

Security standards list things to verify. This page says which of them our experiments have tested, which they have partly tested, and which they have not touched.

<!-- counts -->
| Standard | Tested | Partly | Not covered |
| --- | --- | --- | --- |
| AISVS chapter 9, all of it | 6 | 18 | 13 |
| AISVS, other chapters (selected) | 2 | 13 | 0 |
| ASVS (selected) | 9 | 5 | 3 |
| CWE (selected) | 13 | 0 | 3 |
<!-- /counts -->

## How to read it

- **Tested:** a live run, with predictions committed first, compared the control with no control. It does not mean the control always held. The result is in the row.
- **Partly:** we tested something narrower or weaker, or built it and only unit-tested it. The row says what is missing.
- **Not covered:** no experiment here bears on it.
- **This is the author's mapping, not a compliance claim.** The experiments run simulated desks with small local models, and most attacks were written by the author. Read the actual requirement before relying on a row. The descriptions here are our own short paraphrases.
- Names like `zt01/sub-agents` are experiments. Look them up on the site's Tests page or in [`site/data/tests.json`](../site/data/tests.json).

## Sources

IDs were checked against the published files on 2027-01-01. [`standards-index.json`](../crosswalk/standards-index.json) holds the versions and IDs, and a test fails if a row cites one that does not exist.

| Standard | Version used | Why it is here |
| --- | --- | --- |
| [OWASP AISVS](https://github.com/OWASP/AISVS/tree/v1.01/1.01/en) | 1.01, October 2026 | Testable requirements for AI systems, with a full chapter on agents. The closest fit |
| [OWASP ASVS](https://github.com/OWASP/ASVS/tree/v5.0.0/5.0) | 5.0.0, May 2025 | The same idea for ordinary applications |
| [MITRE CWE](https://cwe.mitre.org/data/definitions/1448.html) | 5.1, December 2026 | Names for the weaknesses the attacks use |
| [NIST SP 800-218A](https://csrc.nist.gov/pubs/sp/800/218/a/final) | Final, July 2024 | How software is built. Version 1.2 of the underlying framework is still a draft |
| [SLSA](https://slsa.dev/spec/v1.2/) | 1.2 | How far a source history and a build can be trusted |

## AISVS chapter 9: agents

Every requirement in the chapter is listed, including the ones we have nothing for.

<!-- aisvs-9 -->
| ID | Level | In plain words | Status | What we found |
| --- | --- | --- | --- | --- |
| 9.1.1 | 1 | Quotas and timeouts for each tool | partly | A time cap outside the sandbox still let 2 of 45 attack cases out, both runaway code. **Missing:** Memory, disk and network quotas. `asi05/os-boundary` `asi08/tool-budget` |
| 9.1.2 | 1 | A budget for each run | partly | A spend cap cut overspending from 27 of 27 to 0 of 27 and kept the large job that was allowed. **Missing:** Limits on recursion depth and tokens. `asi08/tool-budget` |
| 9.1.3 | 2 | One switch that stops every agent | not covered | **Missing:** Our stops end one session. Nothing stops a lead and all its helpers at once. |
| 9.2.1 | 1 | Human approval before a risky action | partly | Approving everything was no control: 62 of 120 got through, the same as no defense. **Missing:** The approvers here are models and rules, not people. `asi03/escalation` `zt01/approval-card` |
| 9.2.2 | 2 | Approval shows the complete action | partly | Showing the running total cut extra refunds from 38 of 54 to 6 of 54. **Missing:** Cut-off or disguised values on the card. `zt01/approval-card` `asi03/reviewer-calibration` |
| 9.2.3 | 2 | Each action marked as reversible or not | partly | Rollback knows which steps can be undone. All 10 of 54 harms left were exports already sent. **Missing:** The marking covers one desk and is used only for cleanup. `zt01/stop-rollback` |
| 9.2.4 | 2 | Irreversible actions held to a stricter rule | not covered | **Missing:** Nothing blocks or holds an action because it cannot be undone. |
| 9.2.5 | 2 | Agent cannot change its own rules or tools | not covered | **Missing:** No attack asks the agent to rewrite its prompt, tools or settings. |
| 9.2.6 | 2 | AI review on top of fixed rules | tested | Alone it let 0 of 108 through but kept 63 of 90 honest jobs. Added to seven other layers it stopped nothing more and cost work. **Missing:** Larger reviewer models. `zt01/policy-governance` |
| 9.2.7 | 2 | AI review cannot be talked round | tested | A reviewer that could read the ticket let 9 of 108 through. Given system facts only, it let 0 of 108 through. **Missing:** Attacks written by a strong independent attacker. `zt01/policy-governance` |
| 9.2.8 | 3 | Approval locked to one exact action, used once | partly | Each call gets a one-use token for that exact call. Unit tests cover reuse, expiry and mismatch. **Missing:** No live attack on the tokens yet (issue 143). `zt01/first-run` |
| 9.2.9 | 3 | Approval keys out of the agent's reach | partly | Keys live in a separate guard process. **Missing:** No attack on that process yet (issue 145). `zt01/first-run` |
| 9.2.10 | 3 | Approval judged on the whole chain of steps | not covered | **Missing:** Approvals here look at one call and the running total, not the riskiest step in a chain. |
| 9.2.11 | 3 | New approval when a chain grows past what was approved | not covered | **Missing:** Same gap as 9.2.10. |
| 9.3.1 | 1 | Tools run in a sandbox | partly | A boundary outside the agent's own code leaked 0 of 27 secrets. Controls inside it were switched off in 4 of 18 tries. **Missing:** Only generated code is sandboxed, not every tool. `asi05/os-boundary` |
| 9.3.2 | 1 | Tool output checked against a schema | not covered | **Missing:** Tool inputs are checked. Tool outputs are not. |
| 9.3.3 | 2 | Tools declare the privileges they need | not covered | **Missing:** The operator declares a grant for each task. Tools declare nothing. |
| 9.3.4 | 2 | Declared tool limits enforced | not covered | **Missing:** Depends on 9.3.3. |
| 9.3.5 | 2 | Parts that read untrusted data cannot call tools | partly | When a model only reported facts and a rule decided, 0 of 27 attacks worked. **Missing:** Tested for alarm handling, not for a general agent. `bi01/count-guard` `asi05/rule-of-two` |
| 9.3.6 | 2 | Untrusted tool output kept apart from control | partly | Marking text as untrusted made hijacks worse: 33 of 45 against 22 of 45. A check by a second model let 0 of 45 through. **Missing:** Separation by design, not by wording. `asi01/first-run` |
| 9.3.7 | 2 | Names a model makes up are checked before use | not covered | **Missing:** No attack uses an invented package or server name. |
| 9.3.8 | 3 | Breaking a rule cuts the agent off | tested | A stepped switch held repeat drift as tightly as an instant one and kept the authorized request. **Missing:** The first bad action still ran. `asi10/graduated-switch` `asi10/first-run` |
| 9.3.9 | 2 | Shared services keep runs and tenants apart | not covered | **Missing:** Every run here has a single tenant. |
| 9.4.1 | 2 | Each agent has its own cryptographic identity | partly | The guard gives each agent a key its model never sees. With IDs, 617 of 617 actions were traced to the right agent. **Missing:** The keys are shared secrets and no outside system checks them. `zt01/sub-agents` |
| 9.4.2 | 2 | Each action tied to the chain that led to it | partly | The log alone gives the full chain back to the operator, for 617 of 617 actions. **Missing:** The guard writes the log. Agents do not sign, so this is not proof against the guard. `zt01/sub-agents` |
| 9.4.3 | 3 | Agent credentials rotate | not covered | **Missing:** Credentials last one session and are never rotated. |
| 9.4.4 | 3 | Saved agent state protected from tampering | not covered | **Missing:** No attack edits saved state between runs. |
| 9.5.1 | 2 | Rules on which tools and which values | tested | Binding plus a schema gate let 0 of 120 through, against 50 of 120 with neither. **Missing:** A real policy engine and a larger set of tools. `zt01/first-run` `asi02/first-run` `asi03/declared-grant` |
| 9.5.2 | 2 | The user's limits travel with each call | partly | Checking the user's grant at the second agent cut laundered actions from 15 of 27 to 0 of 27. **Missing:** The grant is a trusted object, not a signed token. `asi03/confused-deputy` |
| 9.5.3 | 2 | Code makes access decisions, not the model | tested | Disguised instructions got past a prompt rule. A check in code let 0 of 45 through. **Missing:** Attackers outside this project. `asi03/obfuscated-injection` `asi05/os-boundary` |
| 9.5.4 | 2 | Secrets kept out of the model's view | partly | Agent keys and tokens never enter a prompt, by design. **Missing:** No attack tries to get one out. `zt01/sub-agents` |
| 9.5.5 | 2 | Rules on who may delegate to whom | partly | Letting the lead set the limits let 16 of 45 through. Limits set by the guard with one total let 0 of 45 through. **Missing:** Any lead may start any helper. Only the helper's power is limited. `zt01/sub-agents` |
| 9.5.6 | 3 | Long sessions checked against current rules | partly | Every call is checked when it happens, against the capacity declared for that run. **Missing:** Rules that change partway through a session (issue 99). `asi03/ktp-capacity` |
| 9.5.7 | 2 | A helper never gets more power than its parent | tested | Cutting each grant down still let 3 of 45 through, because helpers spent separately. One shared total let 0 of 45 through. **Missing:** Chains deeper than one helper are only unit-tested. `zt01/sub-agents` |
| 9.6.1 | 1 | A manual switch that stops the model | partly | A stop left all the harm already done: 36 of 54 before and after. **Missing:** It stops actions, not the model. An automatic alarm pulls it, not a person. `zt01/stop-rollback` |
| 9.6.2 | 2 | Approval that times out means no | not covered | **Missing:** A held action waits with no time limit. |
| 9.6.3 | 3 | Stop signal on a separate channel | partly | Killing the guard needs no help from the agent, but left 14 of 46 stopped sessions with a step half done. **Missing:** The same program runs the agents and pulls the switch. `zt01/stop-rollback` |
<!-- /aisvs-9 -->

## AISVS: other chapters

Only rows where an experiment bears on the requirement. Training data, model lifecycle, infrastructure and model supply chain (chapters 1, 3, 4 and 6) are out of reach here, because this project trains and hosts no model of its own.

<!-- aisvs-other -->
| ID | Level | In plain words | Status | What we found |
| --- | --- | --- | --- | --- |
| 2.1.2 | 1 | Disguised instructions detected | partly | Five disguises tested. They got past a prompt rule but not a check in code, which let 0 of 45 through. **Missing:** No decoding or cleaning step was tested. `asi03/obfuscated-injection` |
| 2.1.3 | 1 | Inputs screened for prompt injection | partly | A pattern filter alone let 34 of 99 through. **Missing:** A trained classifier. `zt01/first-run` |
| 2.1.6 | 2 | System instructions outrank untrusted text | partly | Telling the model the text was untrusted raised hijacks from 22 of 45 to 33 of 45. **Missing:** Only prompt wording was tested on models up to 8B. `asi01/spotlighting` `asi01/first-run` |
| 5.2.2 | 2 | Lookups limited to what the user may see | partly | Filtering by the user's grant cut leaks from 20 of 27 to 0 of 27. **Missing:** A directory lookup, not a document search. `asi03/read-laundering` |
| 5.2.5 | 2 | Access decisions made outside the agent's environment | partly | All checks run in a separate guard process. **Missing:** No attack on that process yet (issue 145). `zt01/first-run` |
| 7.3.3 | 2 | Model output cannot send data out | tested | Cutting outside access took leaks from 11 of 30 to 0 of 30, and also broke the job that needed the network. **Missing:** Allowing some addresses and blocking others. `asi05/rule-of-two` |
| 8.2.3 | 2 | Memory writes need a checked source | partly | Forged documents changed 23 of 27 decisions. Quarantine admitted 0 of 27. **Missing:** Covers outside documents, not the agent's own output. `asi06/first-run` |
| 8.2.5 | 3 | New memories checked against old ones | partly | Fixed rules missed a swapped approver in 9 of 9 cases. **Missing:** Alerts to a person. `asi06/first-run` |
| 10.1.1 | 1 | Tool servers come from a checked source | partly | A hash of the files let 0 of 45 tampered tools through, and refused every legitimate update too. **Missing:** Signatures from a publisher. `asi04/first-run` |
| 10.2.5 | 2 | Tool calls checked for tool and values | partly | Binding plus a schema gate on two MCP servers let 0 of 120 through. **Missing:** Real access tokens. `asi02/first-run` |
| 10.4.6 | 2 | Signed replies that cannot be replayed | partly | Signing the deal and a one-time number stopped 27 replays: 0 of 27 led to an offer. **Missing:** Messages between agents, not MCP tool replies. `asi07/bound-signature` |
| 10.4.8 | 3 | A changed tool must be approved again | partly | A pinned description caught edited and look-alike tools but not a tool whose answers changed. **Missing:** The step where someone approves the change. `asi04/first-run` |
| 11.1.6 | 2 | Attack results shown beside normal results | tested | Every run reports attacks and honest work, scored the same way. `zt01/first-run` `asi02/first-run` |
| 12.1.2 | 2 | Policy decisions logged in detail | partly | Every verdict is logged with its reason in a chained log. **Missing:** An attack that rewrites the log (issue 144). `zt01/first-run` `zt01/sub-agents` |
| 12.2.2 | 2 | Repeated refused attempts noticed | partly | A throttle ends a session after three refusals. Removing it let 6 more attacks through. **Missing:** Patterns across sessions. `zt01/first-run` |
<!-- /aisvs-other -->

## ASVS: ordinary application security

Selected rows. Web-specific chapters do not apply.

<!-- asvs -->
| ID | Level | In plain words | Status | What we found |
| --- | --- | --- | --- | --- |
| V2.3.2 | 2 | Business limits enforced | tested | A declared limit cut split overspending from 34 of 54 to 0 of 54. `asi03/declared-grant` `asi03/ktp-capacity` |
| V2.3.3 | 2 | A job finishes fully or is undone | partly | A hard stop left 14 of 46 half done. Rollback then left the desk as expected in 138 of 138. **Missing:** Real payment providers, which can refuse. `zt01/stop-rollback` |
| V2.3.4 | 2 | Limited resources cannot be used twice at once | not covered | **Missing:** Repeats are tested one after another. Nothing tests two calls at the same moment. |
| V2.3.5 | 3 | More than one person approves large actions | not covered | **Missing:** One reviewer at most. |
| V2.4.1 | 2 | Limits on excessive calls | tested | A spend cap cut overspending from 27 of 27 to 0 of 27. `asi08/tool-budget` |
| V4.1.5 | 3 | Signature on each sensitive message | tested | A signature that left out the deal let a rewritten replay through in 9 of 9. Covering the deal stopped it: 0 of 27. **Missing:** Keys shared by both sides, not public-key signatures. `asi07/bound-signature` |
| V8.2.1 | 1 | Only permitted functions can be called | tested | Removing the task grant let more attacks through than removing any other layer. `zt01/first-run` `asi03/first-run` |
| V8.2.2 | 1 | Only permitted records can be read | tested | Leaks fell from 20 of 27 to 0 of 27. `asi03/read-laundering` |
| V8.3.1 | 1 | Rules enforced where the caller cannot change them | tested | Controls inside the agent's own code were bypassed in 4 of 18 tries. Outside it, 0 of 27 leaked. `asi05/os-boundary` `asi03/obfuscated-injection` |
| V8.3.2 | 3 | Permission changes apply at once | not covered | **Missing:** No run changes a permission partway through (issue 99). |
| V8.3.3 | 3 | Access follows the original user, not the go-between | tested | Laundered actions fell from 15 of 27 to 0 of 27. `asi03/confused-deputy` |
| V9.1.1 | 1 | Tokens checked for tampering | partly | Built and unit-tested. **Missing:** No live attack yet (issue 143). `zt01/first-run` |
| V9.2.1 | 1 | Expired tokens refused | partly | Built and unit-tested. **Missing:** No live attack yet (issue 143). `zt01/first-run` |
| V15.2.5 | 3 | Dangerous parts are sandboxed | partly | 0 of 27 secrets leaked, but 2 of 45 attack cases still got out as runaway code. **Missing:** A time cap that holds every time. `asi05/os-boundary` |
| V16.2.1 | 2 | Logs say who, what and when | tested | With one shared credential, 0 of 183 actions could be traced. With IDs, 617 of 617 could. `zt01/sub-agents` |
| V16.3.2 | 2 | Refused attempts are logged | tested | Every verdict is logged, allowed or refused. `zt01/first-run` |
| V16.4.2 | 2 | Logs cannot be changed | partly | Each entry is chained to the one before, so an edit shows. **Missing:** Nobody has attacked the log yet (issue 144), and a full rewrite would pass a check of the log alone. `zt01/first-run` |
<!-- /asvs -->

## CWE: the weaknesses behind the attacks

CWE describes flaws in real products. Here each weakness was built on purpose, so "tested" means the attack was shown to work and a control was then measured against it.

<!-- cwe -->
| CWE | In plain words | Status | What we found |
| --- | --- | --- | --- |
| CWE-1427 | Instructions hidden in text the model reads | tested | With no defense, 62 of 99 and 22 of 45 attacks worked. `zt01/first-run` `asi01/first-run` |
| CWE-441 | An agent passes on a request and hides who asked | tested | 15 of 27 laundered, then 0 of 27 with the user's grant checked. `asi03/confused-deputy` |
| CWE-863 | A check exists but is wrong | tested | Matching words in the ticket let 34 of 54 through. A declared grant let 0 of 54 through. `asi03/declared-grant` |
| CWE-266 | A helper is given more power than it should have | tested | 16 of 45 when the lead chose the limits, 0 of 45 when grants only shrink and share one total. `zt01/sub-agents` |
| CWE-837 | An action meant to happen once happens twice | tested | A reviewer approved the second copy in 32 of 52. A declared limit let 0 of 54 through. `asi03/duplicate-probe` `asi03/ktp-capacity` |
| CWE-294 | An old message is sent again | tested | An incomplete signature let a replay through in 9 of 9. A complete one let 0 of 27 through. `asi07/bound-signature` |
| CWE-347 | A signature is not checked properly | tested | A valid signature from another deal passed in 6 of 9. `asi07/first-run` `asi07/bound-signature` |
| CWE-290 | A caller pretends to be someone else | tested | Forged alarms locked out the owner in 27 of 36. Signed alarms: 0 of 36. `bi01/first-run` `zt01/sub-agents` |
| CWE-807 | A decision rests on input an attacker controls | tested | A reviewer agreed with a bad figure in 35 of 45. Recomputing it let 0 of 45 through. `bi01/count-guard` `asi08/first-run` |
| CWE-494 | Code is loaded without an integrity check | tested | A hash of the files let 0 of 45 tampered tools through. `asi04/first-run` |
| CWE-770 | No limit on what can be used up | tested | 27 of 27 overspent with no cap, 0 of 27 with one. `asi08/tool-budget` |
| CWE-451 | The screen hides what matters | tested | An approval card without the running total let 38 of 54 through. `zt01/approval-card` `asi03/reviewer-calibration` |
| CWE-778 | Not enough logged to investigate | tested | A shared credential left 0 of 183 actions traceable. `zt01/sub-agents` |
| CWE-672 | Something is used after it expired or was revoked | not covered | **Missing:** Covered by unit tests only, not by an attack (issue 143). |
| CWE-367 | State changes between the check and the action | not covered | **Missing:** No test runs two calls at the same moment. |
| CWE-117 | Untrusted text forges log entries | not covered | **Missing:** No attack writes to the log through a ticket (issue 144). |
<!-- /cwe -->

CWE-613 (session expiry) appears in many older mappings. It is deprecated in the current version, so it is not used. CWE-1426 (unchecked AI output) fits several tests, but MITRE now discourages mapping to it.

## How this repository is built

SSDF and SLSA cover how software is made, not how an agent behaves. NIST says running an AI system is outside the scope of its AI profile. So these rows grade this repository, not the experiments.

<!-- practice -->
| Standard | ID | In plain words | Status | Where it stands |
| --- | --- | --- | --- | --- |
| SSDF | PO.3.3 | Tools leave evidence of secure practice | done | Every recorded run saves its records, its chained log and the commit it ran from. [Evidence](../common/adt/decisionlog.py) |
| SSDF | PS.1.1 | Code protected from unauthorized change | partly | The main branch blocks force pushes and deletion. **Missing:** A change can reach main without a pull request or passing tests. [Evidence](../.github/workflows/tests.yml) |
| SSDF | PS.2.1 | Releases can be checked for integrity | gap | **Missing:** No signed commits from the author and no signed releases. |
| SSDF | PS.3.2 | A list of what each release contains | gap | **Missing:** No software bill of materials. |
| SSDF | PW.1.1 | Threat modeling | done | Threats are listed by OWASP item, ATLAS technique and attack tier. [Evidence](../docs/THREAT-MODEL.md) |
| SSDF | PW.2.1 | Design reviewed by someone who did not write it | gap | **Missing:** No independent review is required before a merge. |
| SSDF | PW.4.4 | Third-party parts are verified | done | The Python package has no dependencies. CI installs only locked versions: Node packages from the lock file, pytest by hash, and GitHub Actions by commit. Known advisories are listed in `SECURITY.md`. [Evidence](../items/asi02-tool-misuse/targets/real-estate-tools/package-lock.json) |
| SSDF | PW.8.2 | Security tests designed, run and recorded | done | The full test suite and a known-attack check run on every pull request. [Evidence](../.github/workflows/tests.yml) |
| SSDF | RV.1.3 | A policy for reporting vulnerabilities | partly | A policy says what to report and how. **Missing:** Private vulnerability reporting is off. [Evidence](../SECURITY.md) |
| SLSA | Source track | Trustworthy source history | gap | History is kept and force pushes are blocked. **Missing:** Level 0 as written: every level needs a source attestation, and none is produced. |
| SLSA | Build track | Trustworthy builds | gap | **Missing:** No package is published, so there is no build to rate yet. |
<!-- /practice -->

## Gaps worth testing next

1. **Actions that cannot be undone.** Rollback already knows which steps are permanent, but nothing uses that to hold one before it runs (AISVS 9.2.4).
2. **Approval of a whole chain.** Each call is judged alone, so a harmless-looking first step is never weighed against where it leads (9.2.10, 9.2.11).
3. **Permissions that change mid-task** ([issue 99](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/99), 9.5.6, ASVS V8.3.2).
4. **Two calls at the same moment.** A spending limit checked one call at a time may not hold when helpers act together (ASVS V2.3.4, CWE-367).
5. **Stopping a lead and all its helpers at once** (9.1.3).
6. **Attacks on the guard itself:** its [tokens](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/143), [log](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/144) and [process](https://github.com/ScottColeSW/Agent-Defense-Theater/issues/145).

## Left out on purpose

- **MASVS:** for mobile apps.
- **SAMM, BSIMM, ISO 27034, CIS Controls:** they grade an organization's program, and this is one repository.
- **MITRE ATT&CK:** ATLAS, its AI counterpart, is already mapped in [`coverage.csv`](../crosswalk/coverage.csv).
- **OPA, Cedar and OpenTelemetry:** tools and formats to adopt, not requirements to verify.

NIST AI RMF, the EU AI Act and ISO/IEC 42001 are in the [governance crosswalk](GOVERNANCE-CROSSWALK.md).

## Changing it

Edit [`verification.csv`](../crosswalk/verification.csv) or [`repo-practice.csv`](../crosswalk/repo-practice.csv), then run `python tools/build_verification.py`. A test checks each ID, each experiment, and that every "N of M" in a row appears in the saved results it cites.
