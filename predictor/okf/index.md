---
okf_version: "0.1"
---

# nms-spawn-predictor Knowledge Bundle

Structured, cross-linked knowledge for the NMS 5.97 spawn-predictor
reverse-engineering project. This bundle exists because the project has
been worked on across many sessions by several different LLM tools (see
the ad hoc `../docs/*_handoff.md` files this bundle supersedes as the
entry point) — [Open Knowledge Format](https://github.com/GoogleCloudPlatform/knowledge-catalog/tree/main/okf)
gives any agent or human the same on-ramp regardless of which tool is
reading it.

Note on links: this bundle lives at `okf/` inside the larger project repo.
Per the OKF spec, a leading `/` in a link resolves to *this bundle's*
root, not the repo root — so links to code, docs, or data outside `okf/`
use relative `../` paths instead.

**Start here if you are new to this repo**: read this file, then
`tracks/index.md` for the five work areas, then `findings/index.md` for
the facts you must not re-derive or contradict. `open_questions/index.md`
is the actual remaining work — read it before proposing a research plan.

This bundle documents *knowledge* (what's true, what's proven, what's
open). It does not replace the code (`4_seed_engine/`), the validators
(`5_validation/`), or the narrative research logs (`docs/*.md`) — concepts
here link out to all three rather than duplicating them, so this bundle
stays cheap to keep in sync.

# Sections

* [tracks](tracks/index.md) — the five work areas (A-E) from `docs/finish_plan.md`, and how close each is to its shippable milestone.
* [findings](findings/index.md) — confirmed, validator-gated reverse-engineering facts. Treat these as ground truth; do not re-open without new live evidence.
* [modules](modules/index.md) — map of `4_seed_engine/*.py`, what each ports, and its confidence level.
* [validators](validators/index.md) — the six `5_validation/*.py` suites: what each gates and how to run it.
* [tools](tools/index.md) — live-capture and offline-analysis tooling, and when to reach for each.
* [open_questions](open_questions/index.md) — the real remaining work, ranked, with what's already ruled out so it isn't re-tried.

# Ground rules for anyone (human or agent) working in this repo

1. Run `python -B 5_validation/validate_{galaxy,ships,crash_sites,ship_appearance,first_wave,expert_boundaries}.py` before and after any change to `4_seed_engine/`. See [validators](validators/index.md).
2. A finding is not true because a previous session's doc says so — verify against a fixture or a fresh live capture before relying on it for new work. Several `findings/` entries exist specifically to correct an earlier wrong "CLOSED" claim; see each finding's `status` field and body for what overturned what.
3. Don't guess struct offsets, constants, or seed formulas from decompile alone — every finding here was live-verified against the running game, not just read from Ghidra output. New claims should follow the same bar before being added here.
4. Prefer bounded, offline-testable RE tasks over open-ended live-capture grinding; time-box live-only hunts and record negative results in `data/*/fixtures/` rather than silently abandoning them.
5. When Ghidra's pseudocode drops or miscounts a call's arguments, don't guess — `objdump -d` against the real `NMS.exe` on disk resolves the actual Win64 register/stack wiring directly (see `AGENTS.md` rule 7 for the exact invocation and a worked 2026-07-04 example).
6. See `../AGENTS.md` at the repo root for the fuller version of these rules (this list is the short form for orientation inside this bundle).

# Citations

[1] [docs/finish_plan.md](../docs/finish_plan.md) — the master cross-track tracker this bundle's `tracks/` section is derived from.
[2] [docs/crash_site_generation.md](../docs/crash_site_generation.md) — the detailed narrative research log behind most `findings/` entries.
[3] [README.md](../README.md) — project overview, setup, and UI/API usage.
