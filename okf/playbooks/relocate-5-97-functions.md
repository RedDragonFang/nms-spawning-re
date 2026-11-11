---
type: Playbook
title: Re-locate 5.97 functions in the current binary
description: How to map each FUN_ address from the recovered 5.97 notes onto the updated NMS.exe using constants, strings, RTTI and call structure.
tags: [ghidra, relocation, recovered-5.97]
status: draft
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
---

Every address in recovered notes is from 5.97. Find each function again with the cheapest reliable anchor, then record the new address and evidence in the relevant concept.

# Anchors, best first

1. **Magic constants** (immediate operands survive recompiles):
   - `0x5A76F899`: cTkPersonalRNG multiplier ([personal-rng](/algorithms/personal-rng.md)).
   - `0x64DD81482CBD31D7` and `0xE36AA5C613612997` (Ghidra shows `-0x1c955a39ec9ed669`): the Stafford Mix02 finalizer.
   - `0x9DDFEA08EB382D69` (Ghidra shows `-0x622015f714c7d297`): CityHash `kMul`, used in the Voronoi cell hash and building mixing.
   - `0x1B873593` with the multiplier `9`: Voronoi jitter scalar hash.
   - Float `999.0`: the placement slot roll.
2. **RTTI class names**: for example `cGcAISpaceshipComponent`, `cGcInteractionComponent`, `cGcPlanet`, `cTkPersonalRNG` and `GcBuildingDefinitionTable`. Walk vtable → CompleteObjectLocator → TypeDescriptor.
3. **Strings**: MBIN field names (`VoronoiSectorSeed`, `BuildingPlacement`) and scene paths reference their deserializers.
4. **Call-graph shape**: once one function in a cluster is found, follow callers and callees using the recovered call chains (for example `cGcPlanet::Generate → … → building placement`).
5. **BSim or byte-pattern matching**: only if the above fail (Ghidra ships BSim; it needs a 5.97 binary, which we no longer have).

# Recording

For each re-located function, add a row to the relevant algorithm or track concept: `5.97 address | current address | anchor used | confidence`. Leave the concept `draft` until a validator or live capture confirms behaviour, not just location.

# Priority list

Start with the anchors that unlock the most: [personal-rng](/algorithms/personal-rng.md) (used by everything), then the solar-system generator (5.97 `FUN_1412174f0`), then the Voronoi sector transform (5.97 `FUN_1418215f0`) and building placement (5.97 `FUN_141183140`, `FUN_1414d5d10`).
