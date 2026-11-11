---
type: Algorithm
title: Packed universe address and system seeding
description: Bit layout of the 64-bit universe address (portal glyphs) and how the solar-system generator seeds from it.
tags: [address, portal, galaxy, recovered-5.97]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
sources:
  - id: mem-save
    resource: ~/.claude/projects/-var-home-admin-Documents-No-Man-s-Sky/memory/save-decode-and-validation.md
    title: UA packing pinned and validated, 2026-06-24
  - id: galaxy
    resource: ../../recovered/nms-spawn-predictor/4_seed_engine/galaxy.py.PARTIAL.txt
    title: Partial recovered galaxy.py (Threefry lane selection, system loop)
---

# Packed layout (bit ranges, low to high) [^mem-save]

| Bits | Field | Notes |
|---|---|---|
| 0–11 | X (voxel) | signed 12-bit |
| 12–23 | Z (voxel) | signed 12-bit |
| 24–31 | Y (voxel) | signed 8-bit |
| 32–39 | R | galaxy/realm index |
| 40–51 | SSI | solar-system index (1-based in seeding) |
| 52–55 | P | planet index; masked off (`~(0xF<<52)`) before system seeding |

The old `portal.py::unpack_universe_address` implemented this and was not recovered. Rewrite it from this table. Portal glyph order still needs documenting.

# System seeding (5.97)

- The solar-system/planet generator (5.97 `FUN_1412174f0`) seeds the RNG directly from address plus SSI.
- 5.97 `FUN_141216440` is **Threefry4x64-20 keyed by the voxel address**. `SSI-1` indexes the stream's 32-bit lanes (`word = words[lane>>1]`, then select the high or low half) [^galaxy].
- The planet loop interleaves `GenInt` and `GenSeed` with conditional extra-body insertions (for example `base_count = (s0>>30)+3`, a 30% roll for extra stars). The exact draw order was only partly ported [^galaxy].
- Save files store a per-system 64-bit `VP` value that `fmix64(packed UA)` does not reproduce. Its generator was never located.

[^mem-save]: Validated against 166 save-file discoveries.
[^galaxy]: Recovered lines 90–215 of galaxy.py.
