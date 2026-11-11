---
type: Correction
title: Two hash constants were mis-converted in an old note
description: An old memory note gave wrong unsigned values for two negative Ghidra literals; the correct values are CityHash kMul and Stafford Mix02 C2.
tags: [constants, correction, hash]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-10T22:45:00-07:00
sources:
  - id: note
    resource: ~/.claude/projects/-var-home-admin-Documents-nms/memory/feedback_search_guidance.md
    title: Old note (now carries a correction banner)
---

| Ghidra literal | Wrong value in old note | Correct unsigned value | Identity |
|---|---|---|---|
| `-0x622015f714c7d297` | `0x9DD3C2DB50B3219F` | `0x9DDFEA08EB382D69` | CityHash `kMul` |
| `-0x1c955a39ec9ed669` | `0xE36AA3966B4F36E7` | `0xE36AA5C613612997` | Stafford Mix02 C2 |

Verified by computing `2^64 - x` [^note]. The main 5.97 engine (`crash_sites.py`, `prng.py`) already used the correct values. The side script `recovered/nms/crash_site_predictor.py` line 97 still uses the wrong C2, so don't reuse that script.

[^note]: The old note now carries a correction banner.
