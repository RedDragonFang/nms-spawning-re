---
type: RE Finding
title: StarSystemKeyAttributes and body layout in build 26540391 (purple, gas giants, centre regions)
description: The current key-attribute function FUN_141354ac0 (via FUN_1413545b0 with region counts from FUN_141354330) and the body layout FUN_141355660, ported and matched field by field against the game's own code run in the emulator on 1500 random systems (500 purple).
resource: ../../predictor/4_seed_engine/galaxy.py
tags: [galaxy, system-attributes, purple, gas-giant, current-binary, emulator]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-14T01:00:00-07:00
verified:
  - by: claude-code/claude-opus-5-5
    at: 2026-11-14T01:00:00-07:00
    method: tools/emu_nms.py key-attrs / bodies on snap-20261112-210736-crash-visit, 6000 random systems (2000 purple); fixture predictor/data/galaxy/key_attributes_emulated_26540391.json (1500), gate validate_system_attributes.emulated
  - by: human:RedDragonFang
    at: 2026-11-14T14:55:00-07:00
    method: in-game cold check of system 198 "Zadgadala" (00C6FC164930, never visited before, address read from the save after the warp); discovery panel 5 planets, Vy'keen, Construction // Satisfactory, Stable = predicted 5 bodies no moons, Vy'keen, Manufacturing, Average, Low
sources:
  - id: decomp
    resource: /var/home/admin/nms-re-work/decomp-26540391/
    title: FUN_1413545b0, FUN_141354ac0 (file 0x141355290.c), FUN_141354330, FUN_141355660, FUN_141682bf0 (local)
---

# Functions

| Role | Address |
|---|---|
| Entry: region counts + Threefry key RNG + attributes | `FUN_1413545b0(ua, out)` |
| Region counts | `FUN_141354330(xzy shorts, out)` |
| Key attributes | `FUN_141354ac0(threefry, index, region, out, ua)` |
| Body types/parents/seeds (clamps X/Z to ±2047, Y to ±127 first) | `FUN_141355660(ua, system)` |

Output ints: trading, wealth, conflict, race, star, tag, anomaly, base count, prime limit, (bytes +0x24 abandoned, +0x25 pirate), additional count; bytes **+0x2c giant planet**, **+0x2d gas giant**. In the system struct they land at +0x680.. (+0x6a6 / +0x6a5); the biome function reads the gas-giant flag at `+0x755` (= +0x6a5 in its base).

# Region counts (FUN_141354330)

prime 120, black hole 1, Atlas 1 (all 0 when |x,y,z| < 8 regions, `DAT_14533d814`), purple 65 from index 1000, and **centre = 120 − clamp(int((d − 8)·120/1440), 0, 120)** for 8 < d < 1440 (d = trunc |x,y,z| in regions), else 0.

# Differences from the 5.97 port (all now in galaxy.system_key_attributes)

- Systems with index < centre get an extra star roll `1 + int(3u)` after the race draw (coloured stars near the centre); centre ≥ 10 also skips the prime-limit roll.
- An abandoned system skips the empty-system draw (the port drew it).
- Two extra bodies need two free slots (`6 − base ≥ 2`).
- Wealth and the abandoned/empty/pirate tests compare in float32.
- Purple (star 4): additional = base + extra, base = 0; draw → 15% giant planet; if so draw → 66% gas giant, which sets base 0, additional 6.
- Layout: with either flag, body 0 is type 4 then `additional − 1 + base` moons parented to it (port had one too many). Body 0 is biome 15 (GasGiant) only when the gas-giant flag is set; otherwise a ValidGiantPlanetBiome.
- Body positions (FUN_141683ec0): with no base bodies there is no radius step and no draw.

Rates in random purple systems: 10.2% gas giant, 5.5% giant rocky planet (of 2600; 15% × 66% expected). Before the fix 18% of non-prime systems in any galaxy had at least one wrong attribute; save systems (home region, d ≈ 1780) were unaffected, which is why the 196/196 save check passed.

# Not modelled

Runtime inputs: the wealth bump from discovered settlement stats (`FUN_140427500` on `G+0x315cd0`), Atlas-station removal (`FUN_1405ab130`) and game-mode overrides (`FUN_141679900`). Biomes of purple bodies are ported but not emulator-checked. Giant planets are not scanned for buildings (≈29 M sites at radius 523,264).

# In-game cold check (2026-11-14)

Warped to an arbitrary unvisited system; the save gave system 198 "Zadgadala" (`00C6FC164930`). Predicted before the user reported anything about it: Vy'keen, Manufacturing, Average, Low conflict, yellow star; 5 small planets and no moons (Dead, Frozen, Scorched, Frozen, Swamp). The discovery panel showed 5 Planets, Vy'keen, "Construction // Satisfactory", "Stable": 5/5 shown fields match, read through the game's display synonyms (Construction = Manufacturing, Satisfactory = Average, Stable = Low). Star colour and biomes weren't checked.

