---
type: Research Track
title: Ship appearance from seed
description: Mapping a ship seed to its visible parts; the walk is ported but pairing with a live rendered ship was never closed.
tags: [track-a, ships, recovered-5.97]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
sources:
  - id: mem-a
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/track-a-ship-descriptors.md
    title: Track A notes
  - id: mem-ent
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/crashed-ship-entity-components.md
    title: Live ship entity component walk, 2026-06-28
---

# Current state (2026-11-12)

The walk is re-ported from build 26540391 and reproduces 6-part live windows of 3 owned ships exactly; the appearance seed is the ship's `Resource.Seed`. See [ship-pool-and-part-walk-26540391](/findings/ship-pool-and-part-walk-26540391.md).

# 5.97 state

- The descriptor tree parser and the seeded walk are ported ([ship-part-selection](/algorithms/ship-part-selection.md)) [^mem-a].
- Visible modules come from `*.SCENE.MBIN` node descriptors, which are not parsed yet.
- Live entity layout: an interactable ship entity has a 13-component table at `+0x130..+0x190`. `cGcInteractionComponent` holds stable seeds at `+0x50` and `+0x60` and the system address at `+0x48`. `cTkRandomComponent` is live RNG state, **not** an identity seed [^mem-ent].
- **Open**: which of the two interaction seeds is the appearance seed. Close it by matching a live-captured selection against `select(forest, seed)` for both.

[^mem-a]: Track A notes.
[^mem-ent]: RTTI walk of a live TRADER ship.
