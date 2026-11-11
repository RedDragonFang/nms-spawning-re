# Finish Plan

NMS 5.97. This project is already useful for system and civilian ship-pool
prediction. "Finished" means the local predictor can make human-verifiable
claims from a portal address or known in-game context, with fixtures and green
validation gates for every claimed output.

## Done Enough To Keep

- Address -> system seed, system attributes, ordered planets/moons, and planet
  seeds are validated.
- NMS 5.97 solar globals and AI ship model tables are captured and checked.
- Civilian ship pool generation is ported through ship seed, archetype/class,
  model ID, and procedural scene resource.
- Baked `TkModelDescriptorList` parsing and selection are ported for the
  standard procedural ship descriptor skeletons.
- Ship visible-module source data is located: child module descriptors plus
  scene-only modules are cataloged in
  `data/ship_descriptors/nms_5_97_ship_scene_catalog.json`.
- Crash-site seed formulas and the small placement predicates are partly
  recovered: building instance seed, VEHICLECRASH content seed, region count
  draws, FUN_14150deb0 restrictions, FUN_1414fae20 emission checks, and the
  110-entry VEHICLECRASH table scan are ported. Full region placement is not.

## Finish Criteria

The project should not call a feature complete until it has:

1. a deterministic implementation in `4_seed_engine/`;
2. fixtures under `data/` that can be rerun without the game;
3. a validation script under `5_validation/`;
4. UI/API output that is labelled only as strongly as the evidence supports;
5. docs that identify the exact NMS build and remaining uncertainty.

## Track A: Ship Appearance

Goal: turn each predicted procedural ship seed into selected visible module IDs,
decorative node IDs where practical, and eventually colors.

Remaining work:

1. Recover the scene-node descriptor walk: root/order, null choices, aliases,
   filters, and any exclusion rules for cockpit/canopy/cacc, wings/subwings/
   thrusters/engines, and container/cargo selections.
2. Pair a live `cGcSpaceshipComponent+0x2b0` appearance seed with the selected
   ID vectors in the inline `cTkModelResource+0x368` resource, then validate the
   scene-module walk against captured ships.
3. Add a scene-node name pass for decorative mesh IDs seen live, such as
   `_SMALLSIGN*`, `_LETTER*`, `_ACCCANOPY*`, and `_WRIGHTT*`.
4. Map selected raw IDs to readable part labels. This can start as a curated
   table backed by scene paths and screenshots; a full renderer is optional.
5. Port color, decal, and procedural texture selection, or explicitly leave
   colors out of the first completed appearance milestone.
6. Add `validate_ship_appearance.py` with seed/selection fixtures for at least
   fighter, dropship/hauler, scientific/explorer, shuttle, and exotic where
   applicable.

Minimum shippable milestone:

```text
system address -> civilian roster -> ship seed -> raw visible module IDs
```

with live-seed fixtures proving the IDs match the game. Friendly names and
colors can follow once raw parity is proven.

## Track B: Crashed Ships

Goal: predict crash-site positions and the crashed ship generated at each site.
Current shippable boundary: captured fixture systems are countable offline, and
their offline placed-site catalog is findable/filterable by base ship model.

Remaining work:

1. Expand the placed-site catalog beyond the captured fixture system.
2. Finish terrain-sector enumeration so coordinates can be generated without a
   catalog.
3. Port grouped-building spatial offsets for multi-building clusters.
4. Port inventory/class/slot/damage/reward scalars from `GcAISpaceshipGlobals`.
5. Connect Track A visible-module parity to each crash site's ship seed.
6. Build more fixtures from observed ambient crash sites, including build number,
   system address, planet, coordinates or region cell, observed ship, class,
   inventory, and predicted seeds.

Minimum shippable milestone:

```text
captured system -> validated per-planet counts -> known crash/distress rows
filterable by base ship model
```

Then expand outward to full planet enumeration after placement parity is proven.

## Track C: Station And Trading-Post Arrival Order

Goal: predict "first wave" only if it is stable for a clearly defined reset
context.

Remaining work:

1. Keep supported contexts explicit: station reload, warp arrival, pulse arrival,
   or trading-post save/reload. Do not mix them.
2. Port `manager+0x68 = FMix02(packed UniverseAddress)` into the first-wave
   diagnostic path and keep fixture checks for the five live systems captured on
   2026-06-27.
3. Trace the ambient AI ship scheduler's use of `manager+0x68`, `+0x5c92c`,
   `FUN_1415d6050`, and the float/spread-point block near `+0x5c998`.
4. Capture repeated reload fixtures that include the scheduler float block and
   observed arrival events, not only the manager seeds.
5. Decide whether first-wave order is a pure prediction or a context-sensitive
   runtime phenomenon. If context-sensitive, require those inputs in the UI/API.

Minimum shippable milestone:

```text
address + explicit reset context + scheduler state -> first spawned archetype/model sequence
```

with repeated-run evidence. Address alone is not enough for order/timing today.

## Track D: UI/API Productization

Goal: expose only validated predictions in the local app and keep expert data
available without overstating it.

Remaining work:

1. Add appearance fields once Track A raw-ID parity passes.
2. Add crash-site endpoints only after Track B has at least known-site fixtures.
3. Keep raw seeds and descriptors in diagnostic sections; put human-readable
   claims first.
4. Add version badges for game build, data bundle, and validation date.
5. Add exportable JSON fixtures from UI/API predictions to simplify bug reports.

## Track E: Maintenance And Release Hygiene

Goal: make the project reproducible and easy to hand off.

Remaining work:

1. Keep validation gates green:
   `python -B 5_validation/validate_galaxy.py` and
   `python -B 5_validation/validate_ships.py`.
2. Add new validators beside new features instead of folding them into ad hoc
   notebooks or live-only scripts.
3. Split heavy reverse-engineering artifacts from a lightweight runtime bundle.
4. Document exactly how to refresh data for a later NMS build.
5. Tag a 5.97 snapshot once Track A raw visible IDs and Track B known-site crash
   seed prediction are validated.

## Recommended Order

1. Finish Track B known-site crash-seed and placement-table milestones.
2. Finish Track C first-wave boundaries and fixtures.
3. Finish Track A raw visible module parity. It directly improves normal ship
   rosters and crashed ships once seed pairing is available.
4. Add readable part labels for the Track A raw IDs.
5. Port full crash-site region placement.
