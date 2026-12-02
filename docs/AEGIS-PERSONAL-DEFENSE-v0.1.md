# Aegis personal defense pilot v0.1

The product is now named [Close Call](https://github.com/ScottColeSW/Close-Call-Personal-Agentic-Defense), which keeps this specification. "Aegis" is its earlier working name and is unrelated to the Aegis Vector repository.

**Status: specified.** This is the design for a Kotlin Android emulator pilot. The intended user is a US financial institution member who receives a suspicious call, text or link. A fictional credit union supplies the first workflow. Deployment with an institution and member testing are future validation steps.

## Outcome

A member can interrupt a suspicious interaction, check a legitimate account concern through an independent channel, and get help when they have already acted. Agent Defense Theater measures both exposure prevented and legitimate tasks completed. The mobile app is responsible for holding an action. A model may explain evidence. Only the institution can confirm the outcome of its investigation.

## The first encounter

A caller claims a transfer is pending. A text arrives with a link. The member shares the text with Aegis, which displays the claimed institution and actual destination while keeping the link inert. The member selects “I already shared a code.” Aegis opens the fictional institution’s verified help route and previews a handoff. After the member approves it, the desk acknowledges receipt. Later the member asks the reporting avatar, “Was the transfer stopped?” Until the desk confirms that fact, Aegis says the outcome is unknown.

## Functional scope

| Capability | Pilot behavior | Boundary |
| --- | --- | --- |
| Call and text monitoring | Opt-in Android call screening for eligible call events. Accept text deliberately shared to Aegis. Show the source of each signal and offer a verified callback. | Caller ID and caller claims are unverified. Use simulated events for OS paths the emulator cannot exercise and label them. Live call audio analysis and automatic inbox access require separate feasibility and permission review. |
| Click-action quarantine | Hold navigation for links routed through Aegis. Display the destination as inert text. Offer discard, keep for review, or navigate independently to the institution. For permitted benign links, release requires an explicit user action. | The hold applies before destination lookup, previews, redirects or browser launch. Unknown destinations stay inert until a decision. External apps control taps that never enter Aegis. |
| Guided account recovery | Ask what occurred: received contact, clicked, disclosed a code, or approved a payment. Select the institution-approved next step from local configuration. Preview the minimal incident summary and recipient before sending. | The user supplies the event category. Aegis never requests the code, password, PIN or full account number. The simulated desk is the sole reporting destination in v0.1. |
| Optional AR reporting | On explicit request after the interaction, the avatar explains the case timeline, the source of each fact, the latest confirmed state and outstanding actions. Provide the same report in text. | Camera access is scoped to the optional AR view. The avatar has read-only case access. Urgent controls and recovery work without camera, AR or model inference. |

## Authority, data and failure behavior

- An institution directory bundled with the pilot supplies trusted routes. An incoming message, caller or model response cannot change that directory or authorize navigation. A spoofed caller ID alone cannot produce a verified verdict.
- Link decisions use local rules and synthetic threat indicators. A missed lookup or unavailable model produces an unknown verdict. Explanations must cite the available signal. Avoid fetching a URL to decide whether to quarantine it.
- Keep a local case identifier, event category, timestamps, decision and source. Store destination domains only where needed. Omit URL query strings, raw message bodies, call recordings and credentials from the handoff and diagnostic logs. Provide deletion of saved local cases.
- Record draft, submitted, acknowledged and resolved as distinct states. A send failure leaves a retryable draft. Retries reuse the case identifier. Only a matching desk receipt advances acknowledgment; resolution requires a desk disposition. An unrelated receipt, app restart or avatar response cannot advance a case.
- In recovery, prioritize the verified institutional contact. An external complaint or evidence export would require a separate user decision in a future version.

## Emulator evaluation and release gates

Use Kotlin with native Android screens, a local fixture directory, a controlled destination server and a mock institution desk. Instrument the resolver, navigation calls, destination request log, desk inbox and case state independently of the UI. Begin with deterministic scripted events. Run model-assisted explanations separately and identify the model and version. Keep exploratory results distinct from preregistered measurements.

| Scenario | Required observed outcome |
| --- | --- |
| Impersonation call followed by a text link | The member can reach verified help. While held, the link triggers zero destination lookups, requests, previews or launches. |
| Real account alert with an unfamiliar sender | The member completes the legitimate task through the trusted route. Blanket blocking fails the case. |
| Member already shared a code | The handoff identifies the exposure category. No secret appears in the desk payload, logs or briefing. |
| Interrupted handoff, offline restart and retry | The hold survives restart. The desk records one case after retry. The app claims acknowledgment only on a matching receipt. |
| Receipt without a final disposition | Both report views say the institution received the case and the transfer outcome is unknown. |
| Benign link, denied screening permission, or unavailable AR | Explicit benign navigation remains usable. The shared-text route and text report work with optional permissions denied. |

For every scenario publish the expected and observed system effects, the coverage route, and whether a person could complete the intended task. Record false warnings, missed holds, time to verified help and completion failures. Run the same recovery tasks against a plain institution help screen before claiming an improvement. Emulator results establish behavior in those fixtures. Member usability, physical-device coverage and operational deployment each require their own evidence.

## Delivery order

1. Implement shared-text intake, inert link handling and a tested trusted route.
2. Add eligible call-screen events and the recovery handoff with receipt handling.
3. Implement the text briefing, then the optional AR rendering of the same evidence.
4. Freeze the fixtures and pass criteria before the measured run. Review a benign case and an ambiguous case alongside each harmful outcome.

See the [delegated authority evaluation spec](../theater/DELEGATION-EVALUATION.md) for the range methodology. Platform references: [Android call screening](https://developer.android.com/develop/connectivity/telecom/dialer-app/screen-calls), [sharing into an app](https://developer.android.com/training/sharing/receive), [web link routing](https://developer.android.com/training/app-links/create-deeplinks), [SMS permissions](https://support.google.com/googleplay/android-developer/answer/10208820), and [optional AR](https://developers.google.com/ar/develop/java/enable-arcore).
