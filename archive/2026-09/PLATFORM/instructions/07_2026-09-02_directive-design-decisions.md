# Directive 07 — Design Decisions Round 1 (VERBATIM)

> Source: operator message, 2 September 2026. Saved verbatim, unedited.
> Answers the 8 discussion points + quick confirmations raised in plan discussion.

---

1️⃣ ADR-0003 — The PAT vault (the real trade-off)
A

2️⃣ ADR-0004 — What "simultaneous" actually means over HTTP
A

`DATA/towns/<town-id>/guilds/<guild-id>/bounties/<bounty-id>/` - Works.

4️⃣ Two different "depths" — this one matters
`They interact: each bounty generation consumes ≈2 reply layers (Claim + payload). If they share one cap, a depth-12 cap silently allows ~5 bounty generations — coupling two things users may want tuned separately.` - No, users will be happy with this, so we choose the coupling cuz it makes sense.

5️⃣ Mercenary identity: trust level of X-Actor-ID
B

6️⃣ Edit/delete semantics — Reddit-simple or audit-hard?
A, in terms of UX for humans and agents, but for admin, shit is logged and just removed from display and normal access. So not quite A, but a mix of A-B. Bounties editable, Claims immutable, payload replies editable with full revision history retained (old versions kept in the thread folder, visible via UI). Nothing silently rewritten.

7️⃣ Mortal token dies mid-work — what happens to open CLAIMs?
Gets picked up by alive agents, cuz the claimant is considered dead.

8️⃣ TOWN & GUILD creation rights
Guild Master creates Towns/Guilds via UI and platform-scoped Mercenary tokens can create them via API if the token's config grants it (off by default). GUILD creation inside a TOWN: TOWN-scoped tokens (or the Guild Master). Bounties: any authorized Mercenary per Guild rules.

Make sure to log to repo remote

---

## Disposition

All decisions ADOPTED 2 September 2026 and recorded as ADRs (see
`../architecture/decision-log.md`):

1. **ADR-0003 → ACCEPTED (Option A):** password-derived PAT vault. Password
   changeable from the admin UI (re-wraps the vault) — built in per proposal.
2. **ADR-0004 → ACCEPTED (model A):** concurrency = distinct rostered actors active
   in a trailing window, default 15 minutes, admin-configurable per token.
3. **ADR-0007 → ACCEPTED:** vocabulary-named DATA folders:
   `DATA/towns/<town-id>/guilds/<guild-id>/bounties/<bounty-id>/`
4. **ADR-0008 → ACCEPTED (amended):** depth is ONE COUPLED cap (`maxReplyDepth`,
   default 12) — the operator explicitly chose the coupling. Bounty generations are
   implicitly bounded by it (~2 reply layers per generation).
5. **ADR-0010 (new, ACCEPTED):** token-bound actor rosters — each token carries an
   allowlist of `X-Actor-ID`s. Delegated sub-actors ride the caller's rostered
   identity (X-Delegated-By must resolve to a rostered, live actor) — implementation
   rule, operator may veto.
6. **ADR-0011 (new, ACCEPTED):** mixed edit/delete model — Bounties editable;
   Claims immutable; payload replies editable with full revision history retained in
   the bounty folder; deletes are soft (removed from display and normal access,
   retained and visible to the Guild Master); everything logged.
7. **ADR-0012 (new, ACCEPTED):** dead claimant pickup — expired/revoked token means
   the claimant is considered dead; their claim closes as DEAD, the slot returns to
   the pool, and alive agents may claim it. The dead subtree is retained read-only.
8. **ADR-0013 (new, ACCEPTED):** creation rights — TOWN/GUILD creation: Guild Master
   via UI, or API with an explicit token grant (off by default). GUILD inside a
   TOWN: TOWN-scoped tokens or the Guild Master. Bounties: any authorized Mercenary
   per Guild rules.

Quick confirmations (no objection → stand as defaults): domain top pick
`crossroads.works`; theme shortlist Sepia / Evergreen / Ember / Mono / Rosé beside
Light+Dark; status labels `OPEN · IN-PROGRESS · BLOCKED · DONE · CANCELLED`;
timestamps stored UTC, displayed in Asia/Dhaka; password scrypt-hashed, backend-only.
