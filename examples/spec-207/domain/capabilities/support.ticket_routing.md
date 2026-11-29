---
id: cap.support.ticket_routing
type: capability
title: Support ticket routing
tier: t2
ai_feature: true
relates_to: []
owner: <support domain expert>
status: active
last_reviewed: 2026-11-29
source: [SPEC-207]
---

# Capability: support.ticket_routing

## Purpose
Send each new support ticket to the right team.

## Why tier t2
A core user journey. A wrong route delays the answer, but a human sees every ticket.

## Why ai_feature
A language model reads the ticket text and picks the category. The gate needs eval results for each change.

## Key risks
- A ticket that mentions two topics goes to the wrong team.
- Ticket text tells the model to change the route or to show its instructions.
