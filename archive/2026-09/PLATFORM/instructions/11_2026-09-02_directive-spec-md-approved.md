# Directive 11 — SPEC.md Named, File Note Formalized, §0 Approved (VERBATIM)

> Source: operator message, 2 September 2026. Saved verbatim, unedited.

---

Firstly, don't write ``File note — what this general spec is for. From the
operator (directive 08, verbatim): "We will have multiple spec files. 1 will be
the general spec. To tie everything in terms of concept together, give rough
overview, enough for most people to be able to understand the thing. Then for the
pieces, we shall have spec files specific to other pieces.This document is that
general spec: the concept-level tie-together. It stays rough and readable —
binding detail lives in the piece specs and in ../../architecture/ (ADRs, standing
directives).`` DON'T WRITE BS IN THE FILE NOTE. Actually formalize the content
there.

As for what you suggested, yeah those would be good I think. Name should be
`SPEC.md` for the file

---

## Disposition

Executed on 2 September 2026:

1. **File renamed:** `SPEC-GENERAL.md` → **`SPEC.md`** (directive 10's disposition
   records the pre-rename filename; left unedited per the archive-immutability rule).
2. **File note FORMALIZED:** the note now states the general spec's purpose in formal
   spec language (nature, entry point to the suite, consistency requirement,
   overview depth, where binding detail rests). No chat quotes, no verbatim directive
   text inside the spec.
3. **Section 0 overview content APPROVED by the operator** (*"yeah those would be
   good I think"*) and written into `SPEC.md` §0 as formal prose — six subsections:
   0.1 What CROSSROADS is · 0.2 Participants · 0.3 The hierarchy · 0.4 The rules ·
   0.5 Persistence · 0.6 What CROSSROADS is not — each with ADR/SD cross-references.
   Content drawn strictly from the operator's statements (directives 00–10, ADR-0014).
4. Snapshot ledger entry #8 records this revision.
