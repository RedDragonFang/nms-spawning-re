---
type: Research Track
title: Galaxy, systems and planets
description: From a universe address to system attributes and planet seeds; planet seeds reproduced 112/112 in 5.97.
tags: [galaxy, planets, seeds, recovered-5.97]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
sources:
  - id: mem-save
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/save-decode-and-validation.md
    title: 5.97 galaxy validation notes
---

# 5.97 state [^mem-save]

- Universe-address packing pinned ([universe-address](/algorithms/universe-address.md)).
- **112/112 planet seeds** in the save were reproduced from the galactic address, but as set membership only: the exact per-planet draw index needs a faithful port of the interleaved planet loop.
- System attributes (star type, economy, race, ship pool) were partly ported; see recovered `predictor.py`, `ships.py` and `validate_system_attributes.py`.
- Planet attributes from the seed (biome, type, size, water) were **not** derived. This is the keystone blocking fully offline crash-site prediction ([crashed-ships](/tracks/crashed-ships.md)).
- The per-system `VP` value stored in saves was never explained.

# Recovered code

`galaxy.py` (partial: Threefry lanes and system loop), `predictor.py` and `ships.py` (complete), `validate_planets.py` (complete, 260 lines).

[^mem-save]: 5.97 notes.
