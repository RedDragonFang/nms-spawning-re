---
type: RE Finding
title: The building Voronoi path is unchanged in the current binary
description: Planet seed to Voronoi seeds, divisions, sector transform and the x999 slot roll were re-located in the current NMS.exe, match 5.97 logic, and the re-ported Python reproduces the 5.97 live gates.
resource: ../../predictor/4_seed_engine/crash_sites.py
tags: [crash-sites, voronoi, relocation, slot-roll, current-binary]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-11T00:10:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-11T00:05:00-07:00
    method: decompile and objdump comparison (current vs recovered 5.97 pseudocode); validate_crash_sites.py 14/14 mSeed gate, locator pins and k=0 live seed tuple
sources:
  - id: val
    resource: ../../predictor/5_validation/validate_crash_sites.py
    title: validate_mseed_sector_enumeration, validate_building_sector_locator, validate_voronoi_seed_derivation
  - id: fixture
    resource: ../../predictor/data/crash_sites/fixtures/placed_crashed_ships_runtime.json
    title: 14 live crashed-ship mSeeds, system 0x2700fc164930 (5.97)
  - id: codex
    resource: ~/.codex/sessions/2026/07/04/rollout-2026-07-04T16-09-14-019f2f2d-bc35-7e22-a220-b92e4a096792.jsonl
    title: July 4 Codex log holding the k=0 live tuple (radius 98304, divisions 412, sector 1991, point 2888)
---

# Result

The July 2026 float32 Voronoi block was lost and has been re-ported from the decompile. The re-port reproduces every surviving 5.97 live result:

- **14/14** live crashed-ship mSeeds appear as direct `sector_id`s in their own planet's lattice [^val] [^fixture].
- **Human anchor**: k=3 mSeed `0x49d8774ad0a1153d` lands at (25.4662, 130.1126); the visor read (25.46, 130.11).
- The July locator pins (FIGHTER anchor and two override sites on planet `0xA019D3E2E567EE72`) match with zero difference.
- k=0 seed derivation matches the only surviving live tuple: point seed 2888, sector seed 1991, divisions 412 at radius 98304 [^codex].

# Current-binary relocation (MD5 `99d4e94c…`)

| Piece | 5.97 | Current | Anchor | Same? |
|---|---|---|---|---|
| Sector transform | `FUN_1418215f0` | `FUN_1419c2cb0` | xrefs to the face-basis tables at `0x145188fa0`/`ff0`/`89040` (`.data`) | same: decompile identical; objdump shows scalar SSE, no FMA; hash input via `movd` (float bits) |
| `cGcPlanet::Generate` sub-seeds | `FUN_14154f870` | `FUN_1416c5a40` (also `FUN_1416c7db0`) | `mov [reg+0x3374], 0x437a0000` (Spacing = 250.0f) | same: 13×2 GenSeed loop; reseed order 0, 1, 2, 12, 19, 4, then **3** before the Voronoi call |
| Voronoi setup / divisions | `FUN_1414d9490` | `FUN_141638d00` | π/6 float at `0x144bf573c` | same: `2*ceilf((2r/spacing)*0.5235988*0.5)`; radius `(2^ceil(log2) - max(1, ...))*32*32` |
| Placement / seed draws | `FUN_1414db6d0` | `FUN_14163b270` | `imul 0x2710` after `imul 0x5a76f899` | same: first two RNG uses → `+0x33dc` (point), `+0x33e0` (sector) |
| Slot roll | `FUN_1414d5d10` @ `0x1414d5daf` | `0x1416355xx` (placement selector) | `999.0f` at `0x144bf62f8`, normalizer double `2^-32+2^-64` at `0x144bf46c8` | same: `cvttss2si(((float)(double(s0)*N)+0.0f)*999.0f)`; reject if `prob <= (float)(double(s0')*N)+0.0f` |
| Threefry key path | `FUN_141216440` | `FUN_1413541e0` | `0x1BD11BDAA9FC1A22` | same: decompile identical apart from callee addresses |
| `system_seed` hash | `FUN_141227420` | inlined (48 sites; checked `0x140466bb5`) | `0x1DDA411120D4608B` | same: xor, `*kMul`, `>>47 ^ ^ packed`, `*kMul`, `>>47 ^`, `*kMul` |
| BuildingClassEnum | libMBIN dump | reflection table `0x144f8da80` | `{u64 value, char* name}` pairs | 63 entries; Portal = 16, DistressSignal = 20 |

Every `cGcPlanet` building field moved by **+0xE0**: Spacing `0x32f4`→`0x33d4`, divisions `0x32f8`→`0x33d8`, point seed `0x32fc`→`0x33dc`, sector seed `0x3300`→`0x33e0`, size class `0x3aa0`→`0x3b80`.

Not compared yet: the 9 KB key-attribute function (5.97 `FUN_141216950`, current `FUN_1413546f0`).

# Surprises recorded

- **Divisions 66 on three fixture planets.** k=0 enumerates at divisions 412 (radius 98304), and k=1 and k=3 at 546 (radius 130048). k=2, k=4 and k=5 match only at **66**, which at spacing 250 means radius 15360. All six of those mSeeds match exactly, so 66 is correct, but the radius looks physically wrong. Either these planet types (3 and 6) use a different radius source, or Spacing is overwritten later. This is an open question.
- **Cell 31 vs enum.** A July note put the underwater distress scene at cell 31. The current enum has 31 = `WaterAbandoned` and 32 = `WaterDistressSignal`. Either the 5.97 enum was shifted by one before 31, or the note was wrong.
- The recovered `terrain_sector_record` was the **pre-fix** double-precision version, despite a docstring claiming f32. Its old self-regression pins (`0xDF24E1300BBC4500` and others) were artifacts and were re-pinned.

# Negative results (don't redo)

- Divisions search, first pass: 80 candidates nearest 412 (divisions 242–580, radius about 57k–138k) found nothing for k=2/4/5. The second pass covered radius `1024*n`, n = 4..260; the only hit was divisions 66.
- `search_bytes` through rea for the face tables found nothing (the tables are in `.data`); a direct file scan found them.

[^val]: Validator gates, run 2026-11-11.
[^fixture]: 5.97 live capture.
[^codex]: Surviving July fixture block.
