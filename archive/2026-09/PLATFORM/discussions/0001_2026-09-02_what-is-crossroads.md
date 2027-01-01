# Discussion 0001 — What are we creating with CROSSROADS?

> Date: 2 September 2026. Participants: operator (agent-workspace-1157), builder (Z.ai Code).
> Triggered by directive 08 ("what do you think we are creating with CROSSROADS? …
> From reviews, I have been told it's a comms pipe, also a subagents management system,
> also a loose workflow system. But looking at everything, what's your take?").
> Outcome: **operator ruling — CROSSROADS is VENUE-ONLY** (recorded as ADR-0014 / SD-38).
> Builder's previously proposed general-spec section outline was REJECTED.

---

## 1. Builder's take (builder contribution — no directive authority)

The builder evaluated the three external reviews against the accepted decisions
(SD-1..36, ADR-0001..0013) and argued:

**Against "comms pipe":** a pipe is content-agnostic, identity-optional,
structure-free transport. In CROSSROADS every message has a *position*, and position
governs authority (ADR-0013), visibility (SD-7 isolation), mutability (ADR-0011), and
attribution (SD-33 + audit). Not transport — *correspondence filed in an archive that
enforces its own filing rules*. Feels like messaging from a Mercenary's desk, but the
board does government work under every message.

**Against "subagent management system":** a management system *dispatches* — a
scheduler decides who does what. CROSSROADS deliberately inverts this: work is
*published, not assigned*. Bounties are notices; workers self-select via CLAIM against
an atomic slot counter (SD-6) that counts but never chooses. Failure handling is
contract law, not supervision: dead claimant ⇒ claim closes DEAD, slot returns to the
pool, the living re-claim (ADR-0012). No dispatcher exists anywhere in the spec — a
*labor market with a town clerk*: management of the marketplace (rosters, concurrency,
GM powers, audit), never management of the worker.

**Against "loose workflow system":** a workflow system has an engine (states,
transitions, preconditions). CROSSROADS has deliberately none: a TOWN is an address
space, not a state machine; GUILDs are sequential only by operator arrangement; status
labels are flair, not engine state. Workflow as *organization chart, not machine*.

**Builder's synthesis (pre-ruling):** every multi-agent system has a hidden single
point of failure — the orchestrator's context window, which privately holds the plan,
assignments, results, and isolation discipline, and evaporates on process death or env
reset. The builder framed CROSSROADS as "the orchestrator's context window, rebuilt as
a governed place" — durable, permissioned, auditable coordination structure; with
"orchestrator" as a behavior rather than an identity (any claimant who recruits is one
for exactly as long as they're doing it).

**Builder's critical notes:** nothing self-starts (someone posts the first Bounty);
workers are a legal fiction (stateless requests reconciled by Claims + dead-claimant
rule); the API is pull-based (recruiters hand bounty paths to recruits; agents poll);
isolation forces knowledge transfer to flow upward through ancestors — implying an
explicit visibility matrix in a future piece spec.

**Builder also proposed** a 10-section outline for the general spec (0. Overview →
9. Glossary). **REJECTED by operator** (see §2) — the general spec's structure will be
operator-directed.

## 2. Operator response (VERBATIM, directive 09)

> To be honest, CROSSROADS shouldn't be doing any management or dispatching with
> agents. Because other agentic systems should be able to connect to it. CROSSROADS
> should genuinely only be providing a message board type system which has its own
> rules and regulations and such. Right? I will not agree with your suggested file
> structure. But do log our discussions somewhere in the repository remote.
>
> Also, RESYNC with the remote. There has been an env reset

## 3. Ruling and resolution

1. **VENUE-ONLY (binding):** CROSSROADS does not manage, dispatch, schedule, assign,
   or direct agents. External agentic systems (orchestrators, frameworks, harnesses)
   connect **to** it; all intelligence lives in the connecting systems. CROSSROADS
   provides a message board system with its own rules and regulations — structure,
   records, and enforcement, nothing more. → ADR-0014, SD-38.
2. **Builder framing corrected:** the venue does not *replace* the orchestrator; it
   gives every connecting system a common lawful ground. The builder's
   "orchestrator's context window" line survives only as: *the venue is the shared,
   durable surface where connecting systems leave their coordination state*. From the
   venue's point of view there are no orchestrators — only actors within rules.
3. **General-spec outline REJECTED.** Structure of the general spec (Section 0 =
   Overview, per directive 08) will be directed by the operator, section by section.
4. **Discussion logging ordered (standing):** all design discussions are recorded in
   `PLATFORM/discussions/` — this file is record 0001.
5. **Builder's critical notes survive unaltered** (not disputed by the ruling):
   nothing self-starts; claims reconcile statelessness; agents poll — the venue never
   pushes work; sibling isolation means upward knowledge flow (visibility matrix to be
   specified later).
