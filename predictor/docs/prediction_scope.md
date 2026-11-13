# Prediction Scope and Human Verification

## What can be verified today

| Output | Human-verifiable? | Current confidence (build 26540391, 2026-11-13) |
|---|---:|---|
| System exists at this index | Yes (portal accepts it) | Galaxy-map generator ported; matches the game's code on 200/200 regions |
| Dominant lifeform, economy, conflict, star colour | Yes | Ported; 196/196 against the save |
| Planet count, biomes, start planet | Yes | Live-verified 16/16 planets |
| Ship pool: types | Yes, over time | Live-verified 42/42 seeds and types on 2 systems |
| Exotic ship parts | Yes | Part walk live-verified on 3 ships |
| Ship colours | Partly | Palette set bit-exact; texture choice ported but not live-verified; not shown in the app |
| Station arrival order or "first wave" | No | Not deterministic |
| Crashed-ship positions | Yes | Every slot-rolled site per planet listed; one pre-predicted site confirmed in game; terrain/water and the override site not modelled |
| Crashed-ship type and class | Yes | Draft rule; 3/3 types and 2/2 classes seen in game |

Raw seeds are shown for cross-checking against saves and memory captures; a
player can't verify them by sight.

## Recognizable ship descriptions

The current browser path stops at:

```text
ship seed + archetype -> procedural scene template
```

The research path now goes further. The baked `*_proc.descriptor.mbin` skeletons
are parsed and the seed-driven descriptor walk is ported. The visible ship
module layer is split across child module descriptors and scene-only module
files; those are cataloged in
`data/ship_descriptors/nms_5_97_ship_scene_catalog.json`.

To produce a verifiable description in the UI, the project must still:

1. recover the scene-node root/order, filters, null choices, and alias rules;
2. pair live `cGcSpaceshipComponent+0x2b0` seeds with selected ID vectors and
   validate seed -> visible-module parity;
3. extract or map decorative scene-node labels such as `_SMALLSIGN*` and
   `_LETTER*`;
4. emit selected descriptor IDs using recognizable part names;
5. trace color-palette and procedural-texture selection;
6. summarize the result, for example:
   `red needle-nose fighter, box cockpit, dorsal fin, barrel engines`;
7. optionally render simple schematic thumbnails from curated part icons.

A full 3D renderer is unnecessary. Selected descriptor IDs plus palette colors
are enough for a useful visual comparison.

The remaining blocker is no longer "find the data." It is the exact scene-node
selection walk plus validation against paired live seed/selection fixtures.

## Crashed ships

A galactic address alone cannot identify one crashed ship because a planet may
have several distress sites. The full chain is:

```text
system address
  -> planet seed
  -> region/building generator
  -> distress-site positions and site seeds
  -> crash-site ship seed/archetype/model
  -> inventory class, slots, damage, and value
```

Current useful version:

1. uses captured NMS 5.97 planet attributes to reproduce generated building-row
   counts exactly for the fixture system;
2. loads an offline placed-site catalog captured from `cGcBuilding` rows;
3. resolves each captured site's ship seed to base model/class where available;
4. filters known crash/distress rows by base model such as `FIGHTER`,
   `SCIENTIFIC`, `DROPSHIP`, `SHUTTLE`, or `ROYAL`;
5. reports coordinates only for catalog rows whose position was captured.

Still pending:

1. synthesize every crash coordinate from terrain generation without a catalog;
2. expand the catalog across arbitrary systems;
3. port inventory class, slots, damage, and repair-cost generation;
4. validate seed-specific appearance once Track A raw visible-module parity lands.

## “First wave” ships

The system ship pool does not determine arrival order. A first wave is the first
set selected and scheduled at a particular station or trading post after a
specific reset.

```text
system ship pool
  -> local spawn context
  -> AI traffic/spawn scheduler
  -> approach and docking slots
  -> arrival order and timing
```

Known after live 2026-06-27 tests:

- `manager+0x68 = FMix02(packed UniverseAddress)` across five systems.
- `manager+0x5c92c` stayed fixed across those systems and is not the system
  relation candidate.
- The scheduler float block near `manager+0x5c998` repopulated with different
  values across reloads, so order/timing is not address-only.

Required work:

1. define the reset condition: station reload, warp arrival, pulse arrival, or
   trading-post save/reload;
2. trace the ambient AI ship scheduler's use of `+0x68`, `+0x5c92c`, and the
   `+0x5c998` float/spread-point block;
3. identify player, save, and session state that changes the sequence;
4. port spawn multipliers, delays, role selection, and docking assignment;
5. test multiplayer, freighters, combat, and nearby-NPC interference;
6. capture runtime arrival events over repeated reloads.

First-wave order is currently context-dependent rather than a pure function of
the galactic address. The predictor must request/capture that context instead of
claiming one universal sequence.

## Recommended Next Milestone

Prioritize Track A raw visible-module parity:

```text
system address -> civilian roster -> ship seed -> raw visible module IDs
```

Once raw IDs match live captures, friendly part names and crash-site ship
appearance both become much easier. See [Finish Plan](finish_plan.md) for the
canonical remaining-work checklist.
