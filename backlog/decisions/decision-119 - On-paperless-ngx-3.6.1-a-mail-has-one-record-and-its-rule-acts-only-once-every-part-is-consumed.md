---
id: decision-119
title: >-
  On paperless-ngx 3.6.1 a mail has one record, and its rule acts only once
  every part is consumed
date: '2026-12-16T09:54:04Z'
status: accepted
---
## Context

<!-- SECTION:CONTEXT:BEGIN -->
decision-83 states, as probed on 3.5.1, that a rule with `eml_and_attachments` queues the mail itself and its attachments apart, each with the action behind it, so the rule acts as soon as one half is consumed and a mail can have two records. The full E2E run 49759328808 before v0.6.0 failed in four IMAP tests on 3.6.1. In 3.6.0 upstream `MailAccountHandler._handle_message` builds every consume task of a mail and queues them in one chord (`queue_consumption_tasks`): its body `apply_mail_action` runs the action and writes one SUCCESS record (or FAILED if the action fails), and its error callback writes one FAILED record (get_or_create) when a part fails. A mail with nothing to consume gets one PROCESSED_WO_CONSUMPTION record and no action. decision-116 says that where 3.6.1 behaves differently, 3.6.1 governs. The owner approved adapting the server before v0.6.0 on 2026-12-16 ("Ja, zuerst anpassen", on the question "Soll ich den Mail-Import an Paperless 3.6 anpassen, bevor v0.6.0 erscheint?").
<!-- SECTION:CONTEXT:END -->

## Decision

<!-- SECTION:DECISION:BEGIN -->
- On 3.6.1 a fetch writes one record per mail and rule. Every part the rule takes (the mail itself, the files, or both) is queued together; the rule acts once every part is consumed. A part that fails leaves a FAILED record and the rule does not act; the parts that were consumed stay imported. A mail without anything to consume gets PROCESSED_WO_CONSUMPTION and no action.
- The texts of processed mail say so: for `eml_and_attachments` the rule acts "once the mail itself and every one of the files are consumed".
- The rules of decision-83 stand unchanged. Other records of the same mail are still looked for and named: records written by 3.5.x, or under another UIDVALIDITY, can still keep a mail out.
- This decision does not supersede decision-83; it replaces the statement of its context on `eml_and_attachments`, which reports 3.5.1.
<!-- SECTION:DECISION:END -->

## Consequences

<!-- SECTION:CONSEQUENCES:BEGIN -->
- A fetch cannot make a pair of records of one mail any more, so the E2E deletion test takes the one record; pairs stay covered by the service tests.
- The IMAP E2E tests describe 3.6.1 only (decision-116: live tests do not branch on the release).
<!-- SECTION:CONSEQUENCES:END -->


## Enforcement

- `tests/services/test_processed_mail.py`: the outcome text for every consumption scope and status.
- `tests/e2e/test_mail_import.py` (Paperless 3.6.1): a mail and its attachment have one SUCCESS record, a mail without attachments one SUCCESS record, a failing file one FAILED record and no action, and the one record of a mail names no other.
