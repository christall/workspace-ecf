---
name: feedback-jira-assignee-christophe
description: Tout ticket Jira créé par Claude doit être assigné à Christophe Alléon
metadata:
  node_type: memory
  type: feedback
  originSessionId: d44de303-0709-472d-a2ac-c91dc2737f6a
  modified: 2026-12-03T15:32:00.665Z
---

Toujours attribuer (`assignee`) les tickets Jira créés à Christophe Alléon, accountId
`712020:de7e6bc4-4979-480c-9939-59df840ca76b` (email `christophe.alleon@ecf-cerca.fr`).

**Why:** demandé explicitement le 03/12/2026, après la création de ECT-514 sans assignee — il
veut les retrouver sur sa file, pas en non-assigné.
**How to apply:** passer `fields: {"assignee": {"accountId": "712020:de7e6bc4-4979-480c-9939-59df840ca76b"}}`
dès `createJiraIssue` (pas besoin d'un `editJiraIssue` séparé après coup), sauf si Christophe
demande explicitement d'assigner quelqu'un d'autre pour un ticket donné. Voir aussi
[[reference_tempo_api]] pour l'accountId côté Tempo (même personne, même id).
