---
type: RE Finding
title: System RNG draw ledger up to the ship pool (attractor loop)
description: After the second reseed_scrambled(UA), the system generator spends 38 fixed shuffles, then 1 + 4k + accepted per planet in the ATTRACT_%i loop (k in [30,65]), then 3, before the civilian pool. Fits both live systems exactly; the sentinel seed is pool start + 84. The accepted (non-rejected) attractor counts are still read from memory.
resource: ../../predictor/4_seed_engine/system_rng.py
tags: [ships, system-generator, rng, ship-pool, sentinel, current-binary, live-capture]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-12T22:10:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-12T22:05:00-07:00
    method: validate_ship_appearance.validate_system_rng_attractor_ledger — systems 0xa300fc164930 and 0xd300fc164930; ledger gives pool starts 996 / 898 and solar+0x2490 bit-exact, with accepted counts read from solar+0x2470 in snap-20261112-211028-space-home and snap-20261112-211401-sysB-moon
sources:
  - id: gen
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x141680920.c
    title: FUN_141680920 system generator (local decompile, not committed)
  - id: attract
    resource: /var/home/admin/nms-re-work/decomp-26540391/0x141688bb0.c
    title: FUN_141688bb0 NEAR_STATION and ATTRACT_%i locators (local)
  - id: snaps
    resource: /var/home/admin/nms-re-work/live-26540391/
    title: Live snapshots 2026-11-12 (space-home, sysB-space, sysB-moon)
---

# Result

The system generator `FUN_141680920` seeds its RNG (`+0x510`) with `reseed_scrambled(packed UA)` twice: once at the start, and again in `FUN_141683e60` (generator line 403). Draw counts below are shuffles after the **second** seeding.

| Step | Shuffles | Code |
|---|---|---|
| Fixed prefix | 38 | `FUN_141686400` (spawn point), `FUN_141687120`, the NEAR_STATION part of `FUN_141688bb0` (fitted, not hand-counted) |
| Per planet p (`solar+0x2544`, 4 in both systems; moons excluded) | 1 + 4·k_p + a_p | `ATTRACT_%i` loop: k_p = GenInt[30, 65] (`DAT_1452f1a20`=30, `DAT_1452f1a18`=65, live `.data`); each attractor uses 4 shuffles (direction ×2, radius, type roll <5% → type 3), plus 1 mirror roll (<20%, `DAT_1452f1a14`) only if it passes the overlap test |
| Tail | 3 | generator lines 424–441 (`+0x24f0`, `+0x24e0`, `+0x24dc`) |
| Civilian pool | 2 per entry | seed at `+0x20` of 0x40-byte records |
| Sentinel seed `solar+0x2490` | GenSeed at pool start + 84 | constant in both systems; not yet derived from code |

| System | Pool start | Sentinel draw | Rolled k | Accepted a | Rejected |
|---|---|---|---|---|---|
| 163 `0xa300fc164930` (home) | 996 | 1080 | 38, 61, 37, 56 | 38, 60, 36, 49 | 0, 1, 1, 7 |
| 211 `0xd300fc164930` (Altaydu-Amoi) | 898 | 982 | 41, 50, 32, 49 | 41, 49, 28, 47 | 0, 1, 4, 2 |

C = 38 with tail = 3 is the **only** fit over C < 400 and tail < 12. The tail matches the 3 inline draws in the decompile, and k ≥ a holds for all 8 planets.

How the inputs were read:
- **Pool arrays:** `0x15717020` (home) and `0x170a3020` (system 211). Entries are every 2 draws, and the sentinel draw is missing at the same slot in both.
- **Sentinel seed:** `solar+0x2490` of the solar object at `0xb27f6010`. It held draw 982 in system 211 and 1080 at home.
- **Accepted counts:** the locator list copied to `solar+0x2470` (`FUN_14168aa60`, 0x50-byte `cGcSolarSystemLocator` records, name at `+0x28`, radius/type at `+0x20`/`+0x24`). It has 9 NEAR_STATION records, then the ATTRACT_p records. Type 1 or 3 are accepted attractors; type 0 are mirrors (no draw).

# Negative results

- Assuming no rejections (1 + 4k per planet, any planet count 1–8, C < 300, tail 3) gives no fit. Rejections are real.
- 3 shuffles per attractor instead of 4 also gives no fit (a miscount).
- The generator object is transient. Its RNG state after 50–5000 shuffles is not in the snapshots, so `+0x6b4` (the overlap-list count) can't be read live. The only hits were stale copies at n = 105/110.
- `FUN_14168a930` (adds a locator) and `FUN_141686d70` (cleanup) don't draw. Nothing in the decompiled generator callees writes `+0x6b0..+0x6b8`; it's only cleared at generator line 287.
- `galaxy.planet_layout_from_address` gives 5 bodies for both systems. The loop count of 4 shows `+0x2544` counts planets without moons.

# Next

To be fully offline, port the overlap test: a rejected attractor lies within `500 + r` of an entry in the generator's `+0x6b8` list (8 floats per entry: xyz at 0–2, radius at 4). That needs the list's writer, likely planet or moon exclusion spheres from the first generator pass, and the planet positions at `solar+0x20c0 + 16·p` (`FUN_141683ec0`). The live locator positions in both snapshots are ground truth for that port. After that, replace `ships.py`'s plain `system_seed` reseed with `system_rng.pool_entry_seeds`.
