# Claude Handoff — Remaining NMS Prediction Models

Project: `/var/home/admin/Documents/nms-spawn-predictor`  
Game: `/var/home/admin/Documents/No Man's Sky`  
Target build: No Man's Sky 5.97, telemetry build 170671  
Date: 2026-06-24

## Mission

Continue from the validated address/system/planet/civilian-pool work and make
the remaining predictions human-verifiable.

Priority order:

1. ship seed → visible parts and colors;
2. crashed-ship site → ship appearance/inventory;
3. station/trading-post arrival order (“first wave”).

Do not treat a ship seed, pool index, generic archetype, or scene path as a
visually verified ship. The user needs output comparable to what is visible in
game: recognizable parts, colors, crash coordinates, or arrival order.

Read first:

- `docs/prediction_scope.md`
- `docs/research_log.md`, especially the late Phase 5 and Phase 7 entries
- `docs/ghidra_findings.md`, civilian ship sections
- `docs/in_game_validation_plan.md`

## Current confirmed state

### Address and planet cascade

- Packed UniverseAddress:
  `X[0:12]s | Z[12:24]s | Y[24:32]s | Reality[32:40] | SSI[40:52] | Planet[52:56]`
- `galaxy.system_seed()` matches 166/166 SolarSystem discovery seeds.
- `galaxy.planet_seed()` matches 112/112 exact saved planet slots.
- Threefry key-attribute path and PersonalRNG are ported.
- Empty, abandoned, pirate, race, economy, conflict, star type, body count,
  body type, parent relation, and planet seeds are address-derived.

### Civilian ship pool

The following path is ported:

```text
address
  -> system seed/key attributes
  -> body centers and collision spheres
  -> locator scatter RNG consumption
  -> exact pool-start RNG
  -> NMS 5.97 AlienRace weighting row
  -> generated ship seeds/classes
  -> special class-8 override
  -> AI model ID and procedural scene resource
```

Relevant code:

- `4_seed_engine/galaxy.py`
- `4_seed_engine/prng.py`
- `4_seed_engine/ships.py`
- `4_seed_engine/predictor.py`
- `data/game_globals/nms_5_97_solar.json`
- `data/game_globals/nms_5_97_ship_models.json`

Useful entry point:

```python
predictor.predict_ship_roster({"universe_address": packed_ua})
```

API:

```text
POST /api/ships/roster
```

### Runtime tables recovered

- `GcSolarGenerationGlobals` scalar arrays and ship weighting rows.
- Six AI ship-type model-ID lists.
- Thirty `cGcAISpaceshipModelData` records with ID, scene resource, role,
  ship class, and frigate class.

Runtime dump helpers:

- `tools/dump_runtime_globals.py`
- `tools/dump_runtime_ship_models.py`

### Human-facing labels

The API/UI now distinguishes internal enums from game-facing names:

- Traders → Gek
- Warriors → Vy'keen
- Explorers → Korvax

Ship classes display as Hauler, Fighter, Explorer, Shuttle, Exotic, Living,
Solar, Sentinel Interceptor, etc. Raw seeds and paths are diagnostics.

## Non-negotiable regression gates

Run after meaningful changes:

```bash
cd /var/home/admin/Documents/nms-spawn-predictor
python -B 5_validation/validate_galaxy.py
python -B 5_validation/validate_ships.py
git diff --check
```

Expected:

```text
system seeds reproduced from address: 166/166
address-only planet seeds at exact P slots: 112/112
FULL GALAXY VALIDATION PASS
...
address-derived civilian ship roster: PASS
```

Ground truth:

- `data/known_spawns/validation_set.json`
- `data/known_spawns/save_deobf.json`

Preserve existing dirty-worktree changes. Do not reset or discard unrelated
files.

## Track A — Ship seed to visible parts and colors

This is the highest-value next milestone.

### Static assets already located

`NMSARC.Precache.pak` contains the descriptor trees:

```text
models/common/spacecraft/dropships/dropship_proc.descriptor.mbin
models/common/spacecraft/fighters/fighter_proc.descriptor.mbin
models/common/spacecraft/scientific/scientific_proc.descriptor.mbin
models/common/spacecraft/shuttle/shuttle_proc.descriptor.mbin
models/common/spacecraft/s-class/s-class_proc.descriptor.mbin
models/common/spacecraft/s-class/bioparts/bioship_proc.descriptor.mbin
models/common/spacecraft/sailship/sailship_proc.descriptor.mbin
models/common/spacecraft/sentinelship/sentinelship_proc.descriptor.mbin
```

`NMSARC.EntitySceneMBIN.pak` contains the matching scene MBINs.

The descriptor strings visibly include groups/options for cockpit, nose, wings,
sub-wings, engines, containers, accessories, fins, decals, and rare variants.

### First task: extract and decode descriptor trees

Use `1_extraction/hgpak.py`; do not decompress every pak unnecessarily.

Create a targeted extractor rather than relying on temporary `/tmp` files.
Suggested output:

```text
data/ship_descriptors/raw/<family>.descriptor.mbin
data/ship_descriptors/nms_5_97_<family>.json
```

First try libMBIN because `TkModelDescriptorList` may be less drifted than the
global classes:

```bash
export DOTNET_ROOT=/home/linuxbrew/.linuxbrew/opt/dotnet@8/libexec
/home/linuxbrew/.linuxbrew/opt/dotnet@8/libexec/dotnet run \
  --project tools/mbinx -- \
  decompile RAW_FILE OUT.mxml ORIGINAL_DESCRIPTOR_PATH
```

Inspect schema:

```bash
/home/linuxbrew/.linuxbrew/opt/dotnet@8/libexec/dotnet run \
  --project tools/mbinx -- fields TkModelDescriptorList
```

If current libMBIN fails, recover the compact descriptor layout from:

- reflection field order;
- raw descriptor strings/offsets;
- executable deserializer/hash functions;
- a read-only runtime descriptor dump.

Do not guess list boundaries from strings alone.

### Second task: isolate descriptor selection

Known construction path:

```text
FUN_1415d8d80  cGcAISpaceshipManager::CacheShips
  -> FUN_1415d99a0  model ID/resource resolver (already ported)
  -> FUN_1406047e0  resource-manager request creation
  -> FUN_140604220  deeper request/descriptor setup
```

Start by decompiling `FUN_140604220` and its immediate descriptor-related
callees. Search for:

- `cTkResourceDescriptor`
- `TkModelDescriptorList`
- `.DESCRIPTOR.`
- `maDescriptors`
- PersonalRNG constants `0x5A76F899`, `0x64DD81482CBD31D7`
- loops over descriptor groups/options

Targeted decompile:

```bash
systemd-run --user --wait --pipe \
  -p MemoryMax=8G -p MemorySwapMax=2G \
  3_exe_analysis/run_decompile_addresses.sh 140604220 ADDRESS...
```

All Ghidra work must remain inside the memory-capped systemd unit.

Determine:

1. whether the ship seed is used directly or transformed;
2. descriptor-group iteration order;
3. weighted versus uniform option selection;
4. rules for `_NULL`, `XRARE`, symmetry, and dependent child groups;
5. whether a secondary seed is used;
6. the exact list of selected descriptor IDs.

### Third task: color selection

Trace the resource/ship creation path for:

- `cGcPlanetColourData`
- `cGcColourPalette`
- procedural texture descriptors;
- `FreightersSamePalette`;
- palette/texture seed transformations.

Output should be observable, for example:

```json
{
  "archetype": "Fighter",
  "parts": {
    "cockpit": "box cockpit",
    "nose": "needle nose",
    "wings": "single dorsal fin",
    "engine": "barrel engines"
  },
  "colors": {
    "primary": "#c9332f",
    "secondary": "#e3d9b8",
    "accent": "#232a38"
  }
}
```

Preserve raw descriptor IDs alongside friendly names. Friendly names are a UI
mapping and must not replace exact IDs in validation data.

### Track A exit gate

For at least ten observed ships across multiple archetypes:

- predicted major part groups match screenshots/manual observations;
- predicted primary/secondary color families match;
- the same seed always emits the same descriptor result;
- changing only the seed changes descriptors according to the ported algorithm;
- API labels confidence per field.

Only after this gate should the UI say that an exact ship appearance is
predicted. A schematic thumbnail is optional and should be generated from
verified descriptors, not from seed hashing or aesthetic guesses.

## Track B — Crashed ships

Start after Track A can identify a ship visually.

### Known anchors

- `metadata/simulation/environment/planetbuildingtable.mbin`
- strings/definitions `DISTRESS`, `DISTRESS_NPC`, `SIGNAL_DISTRESSSIGNAL`
- `cGcPlanetBuildingGenerator`
- `FUN_1414dc770`:
  `cGcPlanetBuildingGenerator::SetupBuildingFilenames`
- `FUN_1414f5940`, related building-generation helper
- `CRASHSITE_SENTINEL` handling in `FUN_1415d8d80`
- crashed-ship inventory scalars in `GcAISpaceshipGlobals`:
  broken slot/tech chance, minimum non-broken slots, discounts, repair scaling

### Required chain

```text
planet seed
  -> region coordinates
  -> building placement/type
  -> distress/crash-site site seed
  -> crash-site ship preload record
  -> ship descriptors/colors
  -> inventory class/slots/damage/value
```

### Recommended first deliverable

Do not begin by enumerating every crash site on an entire planet. Implement:

```text
planet address + known site coordinates/site seed
  -> predicted crashed ship
```

Then move outward to site enumeration.

### Track B validation data needed

Create an append-only fixture with:

- NMS build;
- system and planet UA;
- latitude/longitude or region coordinates;
- crash/distress-site type;
- observed ship archetype and screenshot descriptors;
- observed class, inventory dimensions, damaged slots;
- predicted site seed and ship seed.

### Track B exit gate

- Same known crash coordinates reproduce the same ship across reloads.
- Multiple sites on one planet do not collapse to one seed.
- Ship appearance passes Track A's descriptor comparison.
- Inventory class/slots/damage are reported separately with their own
  confidence.

## Track C — Station/trading-post “first wave”

Treat this as a spawn-scheduler problem, not a property of the system pool.

### Define the experiment first

“First wave” is ambiguous. Record the exact scenario:

- space-station save/reload;
- trading-post save/reload;
- warp arrival;
- pulse arrival;
- multiplayer disabled/enabled;
- freighter/combat state;
- elapsed time and docking availability.

Do not claim a universal sequence until experiments show those contexts share
one RNG reset.

### Static/runtime targets

Trace `cGcAISpaceshipManager` ambient traffic and spawn-event code around:

- the manager at application offset `+0x6A30E0`;
- spawn event vectors in `GcAISpaceshipManager.h`;
- `GcAISpaceshipGlobals` arrival/spawn timing fields;
- `SpaceshipSpawnFreqMultipliers = [0.5, 2.0, 5.0, 2.0]`;
- `ArrivalStaggerOffset`;
- station/trading-post docking and landing selectors;
- functions calling `FUN_1415d9c40` at runtime.

Potentially useful caller files:

- `FUN_1415d3e60__1415d3e60.c`
- `FUN_14139e820__14139e820.c`
- `FUN_140507e50__140507e50.c`
- `FUN_141501330__141501330.c`
- `FUN_14137a5c0__14137a5c0.c`

### Runtime capture likely required

Add a read-only observer or semantic runtime hook that records:

- scheduler RNG state/reset;
- selected pool entry/ship seed;
- spawn time;
- destination type and docking slot;
- cancellations/retries;
- local player/session context.

Memory scanning alone is fragile. Prefer a narrowly scoped runtime hook once the
semantic call site is known. Disable it on build mismatch.

### Track C exit gate

- Repeated identical resets produce the predicted first arrivals.
- Context variables that change order are explicit API inputs.
- “First wave” output includes scenario and reset semantics.
- Multiplayer/interference cases are either modeled or explicitly unsupported.

## UI/API rules for all future work

- Lead with observable labels.
- Keep internal seeds, enum IDs, and scene paths under diagnostics.
- Every field carries one of:
  - validated;
  - algorithm-ported, validation pending;
  - inferred;
  - unavailable.
- Never generate a decorative thumbnail from an unverified hash and present it
  as the ship.
- Keep NMS build/version in fixtures and API responses.
- Preserve explicit caller overrides for cross-version experiments.

Suggested future endpoints:

```text
POST /api/ships/appearance
POST /api/crash-sites/ship
POST /api/traffic/first-wave
```

## Environment and safety

- OS: Bazzite 44, immutable/atomic.
- Home is `/var/home/admin`.
- Python 3.14 provides `compression.zstd`, used by `HGPAK`.
- PyGhidra uses `tools/pyghidra-venv` with Python 3.13.
- Java: `/home/linuxbrew/.linuxbrew/opt/openjdk@21`.
- .NET 8:
  `/home/linuxbrew/.linuxbrew/opt/dotnet@8/libexec`.
- Never run uncapped Ghidra; it previously froze the machine.
- Runtime dump helpers must remain read-only.
- Never write to or lock live NMS saves.

Normal UI:

```bash
./run_local.sh
```

## Immediate recommended first session

1. Add a targeted descriptor extractor using `HGPAK`.
2. Attempt `TkModelDescriptorList` decode with `tools/mbinx`.
3. If successful, convert Fighter descriptor groups/options to stable JSON.
4. Decompile `FUN_140604220` and identify the RNG-driven group selection.
5. Implement Fighter-only `seed -> raw descriptor IDs`.
6. Add a manual fixture for 3–5 observed fighter seeds/screenshots.
7. Expand to Hauler, Explorer, Shuttle, Exotic, Living, Solar, Sentinel.
8. Trace colors only after raw part IDs are deterministic.

The first meaningful success is not a thumbnail. It is:

```text
ship seed -> exact raw descriptor IDs -> recognizable part description
```
