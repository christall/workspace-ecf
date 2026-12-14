---
name: feedback_check_jira_before_resuming
description: "For a ticket under active multi-session investigation, read recent Jira comments before resuming from local memory alone — memory can be behind Jira"
metadata:
  node_type: memory
  type: feedback
  originSessionId: ffca6392-f377-4eb0-9d52-3e979875226f
  modified: 2026-12-08T08:31:31.815Z
---

When resuming work on a ticket that has been investigated across several sessions, check the
Jira issue's recent comments before building on "where we left off" from the local memory file
alone.

**Why**: on 07/12/2026 (ECT-507, CA Intranet IFP), I resumed a dec-01 vs dec-07 Nevea JSON
comparison purely from `[[project_bug_ca_intranet_ifp_oct2026]]`, which stopped at 02/12. A
Jira comment from 03/12 — posted by an earlier session, never folded back into the memory
file — had already found that every DB query in this ticket was hitting the wrong MySQL server
(`gp-mysql-rct`/recette instead of `mysql-fp`, the one the real app uses) and explicitly said
not to consider anything closed until re-verified. I redid the same recette-only comparison and
was about to restate "confirmed, not a code/DB bug" in a new Jira comment — repeating the exact
gap the 03/12 comment had already flagged, because I never read it. Caught only by reading the
issue's comment history before posting, not by anything in memory.

**How to apply**: a memory file is a snapshot written by whichever session last updated it — it
is not guaranteed to include everything posted to Jira since, especially comments added by a
session that forgot (or wasn't asked) to mirror the finding back into memory. Before restating
or extending a conclusion on an active ticket, pull `listJiraIssueComments` (or re-read the
issue) for anything newer than the memory file's last entry, not just to avoid duplicating a
comment but to catch a correction or open flag that memory missed. This is a specific case of
[[feedback_verify_before_asserting_long_sessions]] and [[feedback_dont_rely_on_user_recollection]]
— the thing to not blindly trust here was my own past session's memory, not the user's.
