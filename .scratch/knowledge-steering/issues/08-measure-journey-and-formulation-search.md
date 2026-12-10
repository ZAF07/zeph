# 08 — Measure how well Journey and Formulation searches pick knowledge

Status: needs-triage
Blocked by: 07

Split out of issue 07 (grill, 10 Dec 2026, G4). Issue 07 fixes only the Casual search and guards Journeys and Formulations against getting worse.

## Problem

Two other searches use the same embedder and have never been measured properly:

- **Journey stage extras** (`StageKnowledgeSearch`, `core/stage_knowledge.py`): up to 2 items matched to the Journey quotes (plus the latest message or the change goal). Issue 05's check found the right items for one Validate example, but that is a single case.
- **Formulation matching** (`core/formulations.py`, `describe_pattern_for_search`): picks the item that explains a Pattern. Never checked.

## What to do

Add cases for both to issue 07's measuring set (real Journey quotes and Patterns, read-only from prod, with the owner's should-find and must-not-find items), measure, and decide at triage whether either needs a fix.

## Acceptance criteria

- [ ] To be written at triage.

## Comments
