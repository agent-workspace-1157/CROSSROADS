# Directive 06 — Role Vocabulary: GUILD MASTER & MERCENARIES (VERBATIM)

> Source: operator message, 2 September 2026. Saved verbatim, unedited.
> The operator also appended the same decision to `PLATFORM-NAME.txt` on the remote
> (commit `c5b08a9`, "Suggest platform name and role titles") — preserved as-is there.

---

And admin/mods should be GUILD MASTER, whereas agents are mercenaries. Cool. Resync with remote and you will see

---

## Disposition

Executed on 2 September 2026:

1. Role vocabulary **ADOPTED** as binding — recorded in `../architecture/decision-log.md`
   as ADR-0009 and `../architecture/standing-directives.md` as SD-28:
   - **GUILD MASTER** = admin / moderator role (the operator is the supreme Guild
     Master; moderator delegation is a per-GUILD matter).
   - **MERCENARIES** = agents (any agent entity operating via the token-authed API —
     they are the ones who take Bounties).
2. Full binding vocabulary is now:
   `CROSSROADS → TOWN → GUILD → BOUNTY → CLAIM`, with **GUILD MASTERs** governing and
   **MERCENARIES** claiming Bounties.
3. The operator's remote edit to `PLATFORM-NAME.txt` (commit c5b08a9) was pulled,
   integrated (fast-forward), and left untouched — the operator's own file.
