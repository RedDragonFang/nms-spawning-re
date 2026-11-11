# AGENTS.md — nms-spawn-predictor

This file is the vendor-neutral entry point for any LLM or coding agent
working in this repository — Claude, GPT/Codex, Qwen, or otherwise. It
exists because this project has been worked on by several different tools
across many sessions (see the per-tool handoff docs in `docs/`), and their
conclusions have drifted without a shared, structured source of truth. Read
this file first, in full, before making changes.

## What this project is

A reverse-engineering project that ports No Man's Sky 5.97's procedural
generation (galaxy/system/planet seeding, civilian ship pools, crash-site
placement, ship appearance) into deterministic Python
(`4_seed_engine/`), so a portal address or in-game context can predict
spawns without running the game. See `README.md` for setup and `okf/index.md`
for the structured knowledge base.

## Read this first: the OKF knowledge bundle

**`okf/index.md`** is the canonical, structured knowledge base for this
project — confirmed facts, open questions, module/validator/tool maps,
organized as an [Open Knowledge Format](https://github.com/GoogleCloudPlatform/knowledge-catalog/tree/main/okf)
bundle (plain markdown + YAML frontmatter, no tooling required to read it).

- `okf/findings/` — confirmed, validator-gated facts. Treat these as ground
  truth. Several exist specifically to correct an earlier wrong "CLOSED"
  claim from a prior session/tool — read the `status` field.
- `okf/open_questions/` — the actual remaining work, ranked, with dead ends
  already marked so they aren't retried.
- `okf/tracks/`, `okf/modules/`, `okf/validators/`, `okf/tools/` — maps of
  the work areas, engine code, validation gates, and live-capture tooling.

If you learn something new and validate it, **update the bundle** (edit the
relevant concept file, or add a new one following the pattern of its
siblings) rather than leaving it only in a chat transcript or a new ad hoc
doc. Run `python -B tools/validate_okf_bundle.py` after editing the bundle.

The narrative research logs in `docs/*.md` (especially
`docs/finish_plan.md` and `docs/crash_site_generation.md`) are still the
detailed history behind these findings and are cited from the bundle — the
bundle is a distilled index into them, not a replacement.

## Ground rules

1. **Verify, don't trust prior LLM conclusions.** This repo has many
   handoff docs from different sessions/tools that confidently assert
   conclusions later shown wrong or mislabeled — e.g. a "CLOSED: NOT
   derivable" verdict on `cGcPlanet+0x31a0` was contradicted by a fixture
   already sitting in the repo. Before building on a documented "closed"
   conclusion, check it against actual fixtures/live data rather than
   citing the doc. When correcting a stale claim, check whether other docs
   repeat it and flag those too — one fix can leave the same stale claim
   live elsewhere.
2. **Live-verify before claiming an RE fact is true.** Don't guess struct
   offsets, constants, or seed formulas from decompile alone. Every
   `okf/findings/` entry was checked against the running game or a real
   fixture, not just read from Ghidra output. New claims should meet the
   same bar.
3. **Prefer bounded, deterministic work over speculative live-RE grinding.**
   Several sessions were spent on blind breakpoint/heap-signature guessing
   that mostly burned time; the sessions that paid off ported already-
   decompiled functions or fixed tool bugs. When resuming work: inventory
   what's deterministically portable and do that first; time-box any
   open-ended live-capture hunt and bank partial artifacts (VAs, xref maps,
   raw dumps) as fixtures when the box expires; when an offline test comes
   back negative, record the exact parameters and interpretation in a
   fixture or `okf/` concept so the next session doesn't redo it.
4. **Run the validation gates before and after any change to
   `4_seed_engine/`**:
   ```
   python -B 5_validation/validate_galaxy.py
   python -B 5_validation/validate_ships.py
   python -B 5_validation/validate_crash_sites.py
   python -B 5_validation/validate_ship_appearance.py
   python -B 5_validation/validate_first_wave.py
   python -B 5_validation/validate_expert_boundaries.py
   ```
   Add a new validator beside any new feature rather than a one-off script
   or notebook.
5. **Label confidence honestly in UI/API output.** Human-readable claims
   first, raw seeds/diagnostics in expert sections, and never state a
   prediction more strongly than its validator actually proves — see
   `okf/tracks/track_d_ui_api.md` and `validate_expert_boundaries.py`.
6. Live memory-read tools (`tools/scan_crashed_ships.py`,
   `tools/gdb_capture_sector_transform.py`, etc.) attach read-only to the
   running Proton NMS process — no game modification. If one of them
   returns nothing despite a live target being present, check for a
   regression in the tool (e.g. a stale size cap) before assuming the
   underlying signature broke; see `okf/tools/scan_crashed_ships.md` for a
   concrete example of exactly this happening.
7. **When Ghidra's pseudocode drops or miscounts a call's arguments
   (declared param count doesn't match arguments passed at a call site —
   this has happened repeatedly, e.g. trig calls with no visible argument,
   or a callee declaring 10 params for a 16-argument call), don't guess the
   wiring from the pseudocode alone.** `objdump -d -Mintel
   --start-address=<va> --stop-address=<va>` against the actual
   `NMS.exe` on disk (path: `.../Steam/steamapps/common/No Man's Sky/
   Binaries/NMS.exe`, a PE32+/x86-64 image, `objdump -h` confirms
   `ImageBase 0000000140000000` matching the Ghidra VA convention used
   throughout this repo, i.e. Ghidra VAs are usable directly as
   `--start-address`) gives the real Win64 register/stack argument
   assignment at both the call site and the callee's own prologue —
   resolved a real case 2026-07-04 (the `FUN_14181f840` terrain-noise call)
   where Ghidra's declared signature silently dropped how a 16-argument
   call actually wired up. Cross-check the caller's arg setup and the
   callee's own stack reads/prologue against each other; don't trust either
   alone. This is a real tool available in this dev environment, not a
   hypothetical — reach for it before guessing.

## Where things live

- `4_seed_engine/` — the deterministic engine (see `okf/modules/index.md`).
- `5_validation/` — validation gates (see `okf/validators/index.md`).
- `tools/` — live-capture and offline-analysis scripts (see `okf/tools/index.md`).
- `data/` — extracted game data and captured fixtures (ground truth for validators).
- `docs/` — narrative research logs and per-session handoff docs.
- `6_ui/` — the local Flask UI/API.
- `okf/` — this knowledge bundle.

## Tool-specific notes

Claude Code reads `CLAUDE.md`, which points back here — this file is the
one to keep up to date. If your tool reads a different convention file
(e.g. `.cursorrules`), point it at this file rather than duplicating it.
