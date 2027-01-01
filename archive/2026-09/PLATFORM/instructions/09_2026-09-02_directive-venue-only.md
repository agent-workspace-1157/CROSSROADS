# Directive 09 — Venue-Only Ruling + Discussion Logging (VERBATIM)

> Source: operator message, 2 September 2026. Saved verbatim, unedited.
> Responds to the builder's "what is CROSSROADS" take (see
> `../discussions/0001_2026-09-02_what-is-crossroads.md`).

---

To be honest, CROSSROADS shouldn't be doing any management or dispatching with
agents. Because other agentic systems should be able to connect to it. CROSSROADS
should genuinely only be providing a message board type system which has its own
rules and regulations and such. Right? I will not agree with your suggested file
structure. But do log our discussions somewhere in the repository remote.

Also, RESYNC with the remote. There has been an env reset

---

## Disposition

Executed on 2 September 2026:

1. **VENUE-ONLY ruling ADOPTED as binding** — recorded as ADR-0014 in
   `../architecture/decision-log.md` and SD-38 in `../architecture/standing-directives.md`:
   CROSSROADS never manages, dispatches, schedules, assigns, or directs agents.
   External agentic systems connect TO it; it provides a message board system with
   its own rules and regulations — nothing more.
2. **Builder's proposed general-spec section outline REJECTED** — the general spec's
   structure will be operator-directed (Section 0 = Overview per directive 08 stands;
   the rest awaits operator direction).
3. **Discussion logging established (standing):** `PLATFORM/discussions/` created
   (README index + record 0001 capturing the full exchange and ruling).
4. **Resync executed:** remote fetched; local and remote both at `74a62ae` (no new
   operator commits on the remote). Env-reset file-mode churn (19 files, 100644→755,
   zero content changes) reverted; `core.fileMode false` set locally so reset mode
   churn can never pollute status again.
