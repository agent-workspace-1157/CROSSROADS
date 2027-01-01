# PLATFORM — Snapshots

This folder documents (and will later contain) **source code snapshots** of the platform
application, pushed after every update per the absolute rules in the root README.

## Snapshot policy

1. **Trigger:** after every update to the platform (code, configs, schema, docs, data).
2. **Debounce:** writes are batched with a short debounce window (~3s) so bursts of
   updates ride one snapshot commit — still "after every update" in effect, but safe
   for GitHub API rate limits (~5,000 req/hr).
3. **Runtime method:** GitHub REST API only (blob → tree → commit → ref update) —
   nothing in the local environment. Bootstrap/operator method: git push over HTTPS.
4. **Commit messages:** full loaded description — `[scope] summary` + body covering
   what changed, why, which dataflow, and affected entity IDs.
5. **Recovery:** after an environment reset, the working tree is rebuilt from this
   repo: restore application source → rebuild the local SQLite index from `DATA/` →
   resume queued writes. The repo always wins over local state.
6. **Layout (from Phase 1 onward):** application source snapshots mirror the sandbox
   project tree (`src/`, `prisma/`, config files, `package.json`) — never `node_modules/`,
   `.next/`, or generated binaries.

## Snapshot ledger

| Commit | Phase | Contents |
|---|---|---|
| #1 (2026-09-02) | 0 — bootstrap | rules README, instructions 00–05, architecture docs, DATA skeleton |
| merge (2026-09-02) | 0 — naming | integrated operator's remote commit `10ab6c5` (`PLATFORM-NAME.txt`): platform named **CROSSROADS**, ADR-0002 ACCEPTED |
| #2 (2026-09-02) | 0 — naming docs | README + decision-log updated to CROSSROADS → TOWN → GUILD → BOUNTY → CLAIM |
| #3 (2026-09-02) | 0 — roles | ADR-0009 ACCEPTED: GUILD MASTER (admin/mods) & MERCENARIES (agents); directive 06 archived; SD-28 added; README vocabulary extended |
| #4 (2026-09-02) | 0 — design decisions | ADR-0003/0004/0007/0008 ACCEPTED; ADR-0010–0013 ACCEPTED (rosters, edit/delete, dead-claim pickup, creation rights); directive 07 archived; SD-29–36 added |
| #5 (2026-09-02) | 0 — spec governance | Operator directive 08: autonomous SPEC-001..010 suite REJECTED and deleted (specs/ kept empty via .gitkeep); spec authorship = co-drafting only; SD-37 added; directive 08 archived; suite structure set: one general spec (Section 0 = Overview) + piece specs, co-drafted |
| #6 (2026-09-02) | 0 — venue-only ruling | Operator directive 09: ADR-0014 ACCEPTED (VENUE-ONLY — no management/dispatch; agents poll, venue never pushes); SD-38/39 added; PLATFORM/discussions/ created (record 0001: what-is-CROSSROADS + ruling); builder's general-spec outline rejected; env-reset resync verified (74a62ae == origin/main) |
| #7 (2026-09-02) | 0 — general spec started | Directive 10: PLATFORM/architecture/specs/SPEC-GENERAL.md created (Section 0 file note quoting directive 08 + overview PENDING — nothing filled beyond operator's words); directive 10 archived; candidate Section 0 overview presented in chat for approval (co-drafting per SD-37) |
| #8 (2026-09-02) | 0 — SPEC.md approved §0 | Directive 11: SPEC-GENERAL.md renamed → SPEC.md; file note FORMALIZED (formal purpose statement, no chat quotes); §0 Overview content APPROVED by operator and written as formal prose (0.1 What CROSSROADS is / 0.2 Participants / 0.3 The hierarchy / 0.4 The rules / 0.5 Persistence / 0.6 What CROSSROADS is not) with ADR/SD cross-references |
| #9 (2026-09-02) | 0 — spec cleanup | Directive 12: status blockquote removed from SPEC.md; §1 Vocabulary proposed as next section, candidate text presented in chat for approval (co-drafting per SD-37) |
| #10 (2026-09-02) | 0 — vocabulary corrections | Directive 13: GUILD redefined as bounty board (many per TOWN, like subreddits); BOUNTY meaning widened to include recruitment/subagent-calling at any depth; "GUILD is always singular" struck as builder over-reading; revised §1 candidate in chat pending approval |
| #11 (2026-09-02) | 0 — vocabulary corrections 2 | Directive 14: RECRUITMENT becomes its OWN vocabulary entry (subagent/multi-agent calling) — not embedded in BOUNTY's definition; BOUNTY restored to clean form; revised §1 candidate re-presented in chat pending approval |
| #12 (2026-09-02) | 0 — §1 Vocabulary APPROVED | Directive 15: SPEC.md §1 Vocabulary written as approved (9 normative terms incl. RECRUITMENT as own entry; rules 1–5); knock-ons landed together: §0.3 gloss → bounty board, ADR-0001 amendment block, SD-40 (amends SD-25), root README vocabulary line + RULE 5 diagram updated |
