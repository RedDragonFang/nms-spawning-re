# Multi-Agent Continue Prompt

Use this prompt to continue in GPT, Claude, Qwen, or Codex.

```text
You are continuing the No Man's Sky 5.97 spawn predictor project.

Work in:
  /home/admin/Documents/nms-spawn-predictor

Reference-only scratch/decompile workspace:
  /home/admin/Documents/nms

Target:
  No Man's Sky 5.97, telemetry build 170671

Read first:
  docs/current_truth_2026-06-29.md
  docs/README.md
  docs/finish_plan.md
  docs/prediction_scope.md
  docs/crash_site_generation.md
  docs/ship_descriptor_selection.md
  docs/first_wave_research.md
  docs/BLOCKERS.md
  data/re/current_claims_2026-06-29.jsonl

Prime directive:
  Every prediction claim needs evidence: binary/decompile address, runtime
  capture, fixture, and/or validator. If evidence is partial, label the output
  partial. Do not upgrade hypotheses to product claims.

Before editing, run or inspect:
  git status --short
  python -B 5_validation/validate_crash_sites.py

Full validation sweep when relevant:
  python -B 5_validation/validate_galaxy.py
  python -B 5_validation/validate_ships.py
  python -B 5_validation/validate_crash_sites.py
  python -B 5_validation/validate_ship_appearance.py
  python -B 5_validation/validate_first_wave.py
  python -B 5_validation/validate_expert_boundaries.py

Current status:
  - Galaxy/address/planet cascade is validated.
  - Civilian ship pool is validated through ship seeds/classes/model resources.
  - Descriptor skeleton selection is ported, but visible ship modules still need
    scene-node/module layer parity.
  - Crash-site core primitives are validated: seed mixes, runtime building
    definitions, predicates, primary selector, terrain sector transform,
    generated params dedupe/extract, VEHICLECRASH scan, and captured planet
    count parity.
  - First-wave manager seed findings exist, but order/timing is not a validated
    predictor.

Do not revive superseded claims:
  - Address alone does not predict first-wave order.
  - Descriptor skeletons are not full visible ship appearance.
  - `cGcPlanet+0x31a0` is not a clean offline planet-seed-derived crash identity
    source.
  - `65536` in FUN_1418215f0 is fixed-point precision, not the number of
    Voronoi cells.

High-value next action:
  Continue Track B in 4_seed_engine/crash_sites.py. Finish arbitrary
  terrain-sector enumeration and grouped-building spatial offsets, then validate
  against data/crash_sites/fixtures and live scanner captures.

Working style:
  - Keep changes narrow.
  - Add or update validators with each algorithm claim.
  - Preserve the dirty worktree; never reset unrelated changes.
  - Prefer structured fixtures under data/ over chat-only notes.
  - Update data/re/current_claims_2026-06-29.jsonl or append a newer claims file
    when a claim is validated, rejected, or superseded.
```
```

## Agent-Specific Nudges

GPT: be especially strict about reconciling old docs that conflict. Prefer the
claim ledger and validators over prose confidence.

Claude: keep implementation momentum, but pause before exposing UI/API claims
unless a validator backs them.

Qwen: act as the skeptic. Build or update evidence ledgers for every algorithm
you touch.

Codex: preserve unrelated user changes, use focused patches, and keep validation
commands visible in the handoff.
