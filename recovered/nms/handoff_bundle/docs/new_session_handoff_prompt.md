# New Session Handoff Prompt

Paste this into a fresh GPT, Claude, Qwen, or Codex session.

```text
We are continuing the No Man's Sky 5.97 spawn predictor project.

Working repo:
  /home/admin/Documents/nms-spawn-predictor

Reference/decompile scratch workspace:
  /home/admin/Documents/nms

Target game/build:
  No Man's Sky 5.97, telemetry build 170671

Start by reading:
  docs/current_truth_2026-06-29.md
  docs/multi_agent_continue_prompt.md
  data/re/current_claims_2026-06-29.jsonl
  docs/finish_plan.md
  docs/prediction_scope.md

Important context:
  - The real model lives in /home/admin/Documents/nms-spawn-predictor.
  - /home/admin/Documents/nms/crash_site_predictor.py is only a scratch
    reference. Do not treat it as the product implementation.
  - The repo has a dirty worktree. Preserve unrelated changes. Do not reset,
    checkout, or discard anything unless explicitly asked.

Current validated areas:
  - Address/system/planet seed cascade.
  - Civilian ship pool through ship seeds, classes, model IDs, and scene
    resources.
  - Descriptor skeleton selection, with the caveat that visible ship modules
    still require scene-node/module layer work.
  - Crash-site core primitives: seed mixes, runtime building definitions,
    region count draws, building predicates, primary selector, terrain sector
    transform, generated params dedupe/extract, VEHICLECRASH scan, and captured
    planet attribute count parity.

Do not revive superseded claims:
  - Address alone does not predict first-wave order.
  - Descriptor skeleton selection is not full visible ship appearance parity.
  - cGcPlanet+0x31a0 is not a clean offline planet-seed-derived crash identity
    source.
  - In FUN_1418215f0, 65536 is fixed-point precision, not the number of
    Voronoi cells. The caller passes VoronoiPointDivisions * 0.5.

Before making changes, inspect:
  git status --short

Useful validation commands:
  python -B 5_validation/validate_galaxy.py
  python -B 5_validation/validate_ships.py
  python -B 5_validation/validate_crash_sites.py
  python -B 5_validation/validate_ship_appearance.py
  python -B 5_validation/validate_first_wave.py
  python -B 5_validation/validate_expert_boundaries.py

Recommended next work:
  Continue Track B crash sites in 4_seed_engine/crash_sites.py.
  Finish arbitrary terrain-sector enumeration and grouped-building spatial
  offsets, then validate against data/crash_sites/fixtures and scanner captures.

Working rule:
  Every product claim needs evidence: binary/decompile address, runtime capture,
  fixture, and validator. If evidence is partial, label the feature partial.
```
