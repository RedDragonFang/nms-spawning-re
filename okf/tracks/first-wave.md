---
type: Research Track
title: First wave of ships at a station
description: Which ships arrive on entering a system or station; the pool is address-derived, the wave comes from save RNG state, and order is not deterministic.
tags: [track-c, ships, recovered-5.97]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
sources:
  - id: mem-fw
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/first-wave-mechanic.md
    title: First-wave notes, phases 15–20
---

# 5.97 conclusion (live-tested) [^mem-fw]

Three layers:
1. **Pool**: fixed and derived from the address. Predictable offline, including whether an exotic is possible.
2. **Wave composition** (about 5–6 ships): deterministic per save state. The same restore point gives the same set; a new save or arrival rerolls it. The input is event `record+0x20`, set from `request+0x98`, which is save-state RNG: 0/54 matches from the address.
3. **Order**: not deterministic.

An earlier "re-rolled every load" conclusion was wrong; it mixed up fresh arrivals with same-save reloads.

# 5.97 anchors

`cGcSimulation::Update → FUN_1415d2fe0 → FUN_1415d3e60` over event records at `mgr+0xe0`; `FUN_1415d6050` sets `record+0x20`.

[^mem-fw]: First-wave notes.
