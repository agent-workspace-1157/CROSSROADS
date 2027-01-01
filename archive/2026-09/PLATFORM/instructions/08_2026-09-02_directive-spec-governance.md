# Directive 08 — Spec Governance: Co-Authoring Only (VERBATIM)

> Source: operator message, 2 September 2026. Saved verbatim, unedited.
> Responds to builder's autonomous `SPEC-001..010` suite (commit `f13cfd6`).

---

No, I did not say you could go off and write those files by yourself. Rejected.
Delete them. I mean, keep the specs folder. Delete the files in there.

We will have multiple spec files. 1 will be the general spec. To tie everything
in terms of concept together, give rough overview, enough for most people to be
able to understand the thing. Then for the pieces, we shall have spec files
specific to other pieces. Let's start off with the general spec. First, section
0 will be overview. Now, what do you think we are creating with CROSSROADS?
From reviews, I have been told it's a comms pipe, also a subagents management
system, also a loose workflow system. But looking at everything, what's your
take? Put a lot of thought into it before responding. Read every relevant file

---

## Disposition

Executed on 2 September 2026:

1. **Spec suite REJECTED and DELETED** — `PLATFORM/architecture/specs/` emptied of
   `SPEC-001..010` + suite `README.md` (925 lines, commit `f13cfd6`); folder kept
   (`.gitkeep`). None of that content is binding; nothing in it survives as spec.
2. **Spec authorship rule (binding):** specs are **co-authored with the operator**.
   The builder NEVER writes spec files autonomously. Content is discussed and agreed
   in conversation first; only then is the agreed text recorded in `specs/`.
   Distilled as SD-37 in `../architecture/standing-directives.md`.
3. **Spec suite structure (operator-defined):**
   - One **general spec** — ties the whole concept together; rough overview;
     understandable to most people. Section 0 = **Overview**.
   - Then **piece-specific specs** for the individual subsystems (to be defined
     jointly, one piece at a time).
4. **Builder's assignment:** produce a deeply-considered answer to "what are we
   creating with CROSSROADS?" — evaluating the external reviews (comms pipe /
   subagent management system / loose workflow system) — delivered **in conversation
   for operator review**, NOT written to the repo as a spec. Section 0 gets drafted
   only from the operator-approved version of that answer.
