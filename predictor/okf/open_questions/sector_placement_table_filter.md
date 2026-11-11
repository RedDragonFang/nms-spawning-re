---
type: Open Question
title: Filter enumerated sectors to the ones that actually spawn a building
description: Live capture 2026-07-03 closed the mechanism — slot = int(f1*999.0) into the planet-wide 1000-entry table at cGcPlanet+0x32C8, plus an override list at +0x32D8; 13/13 live crash sites in a fresh system explained. Remaining is deriving the table inputs and the override list offline.
tags: [track-b, live-verified, port-pending]
timestamp: 2026-07-03T00:00:00Z
status: MECHANISM CLOSED (live, 13/13); table builder ported (5/6 planets exact through the selector row, 2 documented residuals); selector-site chooser CLOSED 2026-07-04 (it's the override list's own cell-20 entry, no live streaming involved); override-list position/sector_id derivation now depends on porting terrain acceptance, not only planet_seed+RNG; cheap "skip elevation, snap to nearest enumerated cell" escape hatch FAILED 2026-07-04; objective 1 terrain-height port is promoted to 4_seed_engine/terrain_elevation.py and parity-gated against the 60-sample live fixture (mean diff -0.00027, MAE 0.00114, max abs 0.00643); FUN_1414d6680 slope/water/height-band gate is now ported and validator-gated as a pure predicate; next objectives are sentinel-mode FUN_141183140 and surrounding FUN_1414d58a0/FUN_1414da2f0; radius/biome-from-seed also remains

---

# Update 2026-07-04 (Codex continuation): FUN_1414d6680 pure acceptance gate ported

Continued milestone 1 after the terrain-height promotion. Added
`TerrainAcceptanceSpawnRow` and `terrain_acceptance_gate_1414d6680` to
`4_seed_engine/crash_sites.py`, plus
`validate_crash_sites.validate_terrain_acceptance_gate`.

What is now banked:

1. `FUN_1414d6680`'s ABI remains the objdump-pinned five-argument gate:
   `xmm0` slope/normal-derived value from `FUN_14115c4d0`, `xmm1` terrain
   height, `xmm2` planet water level, `r9` spawn-data holder, stack arg
   `[rsp+0x28]` spawn row.
2. Its `.rdata` thresholds are pinned from the real NMS 5.97 binary:
   `DAT_144869c88 = 5.0`, `DAT_144869d98 = 35.0`,
   `DAT_144869dd8 = 60.0`.
3. The pure predicate is now ported: final acceptance requires the height
   to be inside row `+0xbc <= height <= +0xb4`, the slope value to be inside
   `[0.0, 1.0]`, and the water/placement-mode sub-gate to pass. Ordinary
   rows reject the shallow-water window, modes `1`/`2` allow it unless below
   `water-60`, mode `3` accepts only when water exists and the point is at
   least `35` below water, and holder byte `+0x4e` forces the water-mode
   sub-gate true but does not bypass height/slope bounds.

This closes only the pure callee predicate, not the full acceptance wrapper.
Next work should target sentinel-mode `FUN_141183140` inside
`FUN_1414d58a0`, then connect height + slope + gate + candidate projection
inside `FUN_1414da2f0`. A stronger native-row parity validator would need a
fixture that captures actual `cGcBuildingSpawnData` row `+0x9c/+0xb4/+0xbc`
values for override rows.

# Update 2026-07-04 (Codex continuation): objective 1 terrain-height port promoted and parity-gated

Continued objective 1 against
`data/crash_sites/fixtures/terrain_elevation_live_20260704.json`. The WIP in
`docs/track_b_terrain_elevation_port_wip.py` is preserved as a reference, and
the cleaned port now lives in `4_seed_engine/terrain_elevation.py` with
`validate_crash_sites.validate_terrain_elevation_live_samples` gating all 60
captured heights to rounding-level error: mean diff `-0.00027`, MAE
`0.00114`, max absolute diff `0.00643`.

Confirmed fixes to bank:

1. The six extra stack arguments to `FUN_14181f840` are not dead. Objdump of
   the callee tail shows they remap `local_f8` after the octave loop:
   optional `(v+1)*0.5` when `roundf(layer+0x30)==0`, then input/output range
   remap and two bias curves (`layer+0x20/+0x1c/+0x28/+0x24/+0x3c/+0x34`).
2. `FUN_14297c330`'s ridge/terrace path is required. `FUN_142b287c0` uses C
   signed 13/17 remainders for coordinate offsets, `FUN_141821540`/
   `FUN_14181e8f0` for the simpler thresholded noise, ridge threshold index
   `DAT_144cece8c == 3`, and terrace jitter threshold index `1`.
3. The final `bc8` overshoot was a radius-aliasing bug in the WIP. The main
   remap radius is the caller-supplied `sqrt(max(0.5, layer+0x60))`, but the
   ridge-jitter branch inside `FUN_14297c330` uses `sqrt(layer+0x60)` without
   the `0.5` floor. Using one local for both made ridge-shaped max-chain
   winners too high; splitting them removed the residuals.

Objective 1 is closed for captured terrain contexts and trustworthy enough
for accept/reject terrain gating. Do not start by re-opening the old dd8 sign
or bc8 blend suspicions. Next resume objectives 2/3: `FUN_1414d6680`
slope/water gate and sentinel-mode `FUN_141183140`.

# Update 2026-07-04 (Codex continuation): acceptance-chain call wiring objdump-pinned

After promoting the height port, resumed objective 2/3 inventory. Two Ghidra
call sites dropped arguments and were checked with `objdump -d -Mintel`
against the real `NMS.exe` per `AGENTS.md` rule 7:

1. `FUN_1414d6680`'s ABI is the five-argument slope/water/building-row gate:
   `xmm0` = slope/normal-derived value from `FUN_14115c4d0`, `xmm1` =
   terrain height, `xmm2` = planet water level (`planet+0x3098`), `r9` =
   `planet+0x3258` spawn-data holder, and the spawn row is the stack arg at
   `[rsp+0x28]`. The callee reads `spawn[row]+0x9c`, `+0xb4`, `+0xbc`, and
   holder byte `+0x4e`, then returns true only if height is inside the row's
   min/max band and the first value is in `[0, DAT_144869904]`.
2. `FUN_1414da2f0` calls `FUN_1414d58a0` with six real args despite Ghidra
   showing only three in both places. First probe at `0x1414da885`:
   `rcx=&candidate_vec`, `rdx=planet`, `r8=planet+0x60`, stack arg4 =
   `&local_2d8`/sector output, arg5 = `&local_2e8`/position output, arg6 =
   `0`. Per-override retry at `0x1414dae1b`: `rcx=&candidate_vec`,
   `rdx=planet`, `r8=planet+0x60`, stack arg4 = `&local_758`/position
   output, arg5 = `&local_738`/sector output, arg6 =
   `override_list_entry.spawn_row` (read from `planet+0x32d8 + entry*0x30
   + 0x20`).

This does not close the acceptance chain, but it removes a rule-7 ambiguity
before porting `FUN_1414d58a0`/sentinel-mode `FUN_141183140` around
`FUN_1414da2f0`.

# Update 2026-07-04 (Codex continuation): three WIP transcription bugs fixed, but terrain elevation still underpredicts live heights

Continued objective 1 against the 60-sample
`terrain_elevation_live_20260704.json` fixture, working only in
`docs/track_b_terrain_elevation_port_wip.py` (no `4_seed_engine/` promotion).
Baseline reproduced the prior failure: 60 samples, mean diff about `-101.63`,
with the script's old "exact-base-height" summary counter discovered to be
bogus (it counted every sample unconditionally).

Used `objdump` per `AGENTS.md` rule 7 rather than trusting dropped Ghidra
arguments. Three concrete WIP bugs were fixed:

1. **Gradient component order in `FUN_14181f840` was wrong.** The decompile's
   scalar fBm dot products read gradient offsets `+4/+8/+0xc` as X/Y/Z from
   the 16-byte gradient entries; the WIP had X/Y swapped in the dot products
   and derivative terms. Fixing this alone improved the fixture mean diff to
   about `-80.41` and reduced real exact-base collapses to 6.
2. **The hidden `roundf()` argument is `layer+0x30`, not `layer+0x0c`.**
   Disassembly of `FUN_14181f840` shows `movaps xmm0,xmm3` immediately before
   the `roundf` call; the scalar call site loads `xmm3` from `layer+0x30`.
   The WIP now uses that field and a C-style `roundf` helper instead of
   Python's banker `round()`.
3. **The 13/17 decorrelation offsets need C signed remainder semantics.**
   Python `%` shifted the phase for the negative-hash k=3 fixture planet
   (`iVar4=-969243504`; C remainders are `-8/-13`, Python gave `5/4`).
   The WIP now uses a `c_rem()` helper for those offsets.

Current result after all three fixes: 60 samples, mean diff about `-74.65`,
still underpredicting and **not validated**. Added `--debug-layers` to the
WIP so raw/clamped/remapped/quantized per-layer values can be inspected
without throwaway one-liners. That debug output also corrected an earlier
overgeneralization: the second captured context (`0x9a1035f0`) has `e5c`
enabled (`edc=1`, `e9c=90.0`) and blends the dd8 additive layer through
`local34 = (e5c/e9c)*dd8 + e5c`; the k=3 context (`0x9a38e740`) has `e5c`
disabled. Do not assume both contexts share the same active-layer layout.

Interpretation: the original dd8-remap sign suspicion was partly stale. dd8
is no longer "almost always negative" after the fixes; the remaining failure
looks like a broader fBm/value-scale or still-miswired parameter issue. The
ridge-jitter stub remains unported, but it can only attenuate the active
ridge layers in `FUN_14297c330`'s current formula and does not explain dd8
underprediction by itself. Objective 1 remains open; objectives 2/3 should
still wait until height reproduction is trustworthy.

# Update 2026-07-04 (live capture + first port attempt): real elevation samples captured, noise algorithm identified and disassembly-verified, first Python port built -- does NOT yet reproduce real heights

Ran `gdb_capture_terrain_elevation` live (see the tool doc). 4 samples
captured, all on the SAME planet as the k=3 fixture planet in
`placement_table_live_20260703.json` (confirmed: captured
`seed64@ctx+0xab0` == `11536484891951099506`, an exact match) -- convenient,
since `planet_seed`/radius/voronoi params/override sector_ids for this
planet are already on record. Banked as
`data/crash_sites/fixtures/terrain_elevation_live_20260704.json`.

**Decoded the raw ctx dump against the struct offsets `FUN_14115b1a0` reads**:
all 5 active layers (of 6; `+0xe5c` is disabled, `+0xedc` flag byte = 0)
show `type=3` at layer-struct offset `+0x08` — meaning ONLY the type-3
noise-dispatch branch of `FUN_142b28870` is exercised on this planet, not
the other 3 (constant/`FUN_142b28080`/cosine-blend). The decoded
frequency/octave/amplitude values per layer are exactly what a sane terrain
generator would use (freq 50-4000, octaves 2-10, amplitude/quantization
scale 8-300) — strong indirect confirmation the offset mapping is right.

**Identified the actual algorithm**: type-3 routes to `FUN_14181f840`
(scalar; `FUN_1418202d0` is its 4-wide SIMD twin, not needed for
single-point queries). This is a full analytic-derivative simplex-noise fBm
with erosion-style domain warping — the well-documented public technique
(cf. Inigo Quilez's "terrain erosion via warped fBm" articles), using a
256-byte permutation table and a 16-entry (16 bytes each) gradient table as
opaque data constants at fixed VAs `0x144781300`/`0x144781200`.

**Methodological unlock (recorded in `AGENTS.md` rule 7 and
`okf/index.md`)**: `FUN_14181f840`'s call site passes 16 arguments but
Ghidra's declared signature only has 10 params — the same class of dropped-
argument problem hit earlier this session with the `sin`/`cos` calls in the
dart-throw sampler (which was left unresolved). This time, resolved it with
`objdump -d -Mintel` directly against the real `NMS.exe` on disk (present
at the expected Steam/Proton path) — Ghidra VAs are directly usable as
`--start-address`/`--stop-address` since the binary's real `ImageBase`
(`0x140000000`, confirmed via `objdump -h`) matches Ghidra's convention.
Disassembling both the call site (`FUN_142b28870` at the `call
0x14181f840` instruction) and the callee's own prologue independently, then
cross-checking them against each other, gave a complete, verified argument
mapping: `param_1`=position (packed x,y,z triple), `param_2`=layer+0x14
(octaves), `param_3`=layer+0x18, `param_4`=layer+0x30 (unused, dead),
`param_5`=layer+0x04, `param_6`=layer+0x00, `param_7`=layer+0x2c,
`param_8`=layer+0x38, `param_9`=layer+0x10, `param_10`=layer+0x0c. The
extra 6 call-site arguments beyond `param_10` are genuinely unread by the
scalar function (confirmed by tracing every stack offset the callee's body
touches) — not a missed mapping, just dead arguments at the call site
(plausibly only consumed by the SIMD twin). **This resolves the
argument-dropping problem in general for this project, not just this
function** — any future case where Ghidra's declared param count doesn't
match a call site's argument count should use this technique, not guesswork.

Also live-extracted the two noise data tables directly from the running
process via `/proc/pid/mem` (reusing `tools/dump_runtime_globals.py`'s
`find_image_base`/`ProcessMemory` helpers — no new tool needed, these are
static read-only constants, not per-invocation state) and banked them in
the same fixture file as hex strings.

**Built a first full Python port** (`FUN_14115b1a0` blend logic + batch-of-1
`FUN_142982010` simplification + `FUN_142b28870` type-3 coordinate
transform + the `FUN_14181f840` fBm, using the disassembly-verified wiring
above) and tested it against the 4 real captures. **It does not yet
reproduce the real heights** (off by 80-220, in both directions, not a
consistent bias) -- recorded honestly rather than claimed working. Prime
suspects, not yet checked:

1. **The ridge-reshape sub-hash is stubbed as disabled.** `FUN_14297c330`'s
   remap curve has a `powf`-based "ridge" branch gated on
   `layer+0x64 > 1.0 && 0 < layer+0x60 < 1.0`, which IS active for 3 of the
   5 layers in this capture (`b44`,`bc8`,`c4c` — confirmed from the decoded
   struct fields) and needs a per-cell jitter from `FUN_142b287c0` (which
   itself calls a yet-unread `FUN_141821540`, apparently a second, simpler
   noise primitive). Not ported this session (time-boxed) — stubbed as
   `1.0` (as if disabled) instead, which is known-wrong for those 3 layers.
2. **Sign/blend semantics in `FUN_14115b1a0`'s outer max-chain may be
   backwards.** With the stub in place, every one of the 4 chained layers
   (`ac0`,`b44`,`bc8`,`c4c`) evaluated below the flat `base_height=20.0`
   field at every captured position, so the `max()`-based blend left the
   final height pinned near the flat base value regardless of position —
   inconsistent with real captured heights varying 70-256 at closely-spaced
   positions. Either the sign-byte semantics (`+0xb41`/`+0xbc5`/`+0xc49`/
   `+0xccd`, all `0` in this capture) are inverted from what was assumed
   (max vs. subtract-and-clamp), or the ridge stub above is suppressing
   real signal that would otherwise push these layers well above 20, or
   there's a units/scale mismatch in the `FUN_14297c330` remap translation
   (untested: whether the `(fVar2-(1-radius))/radius` formula was
   transcribed with the right operand order).
3. Possible smaller arithmetic-translation bugs in the `FUN_14181f840` fBm
   port itself (it's a long, dense function; only cross-checked structurally
   against the disassembled argument wiring, not verified instruction-by-
   instruction against the fBm math itself).

**Not resolved this session** (time-boxed, real progress banked rather than
grinding further blind): the port is a solid, disassembly-verified
foundation but not yet passing. Next step for whoever picks this up:
instrument the Python port to print intermediate values (raw fBm output
before remap, remap output before quantization) for one capture and compare
against the SIGN/magnitude of what a "real" terrain profile would need —
or, cheaper, capture a few more samples deliberately spanning a known
flat-vs-hilly transition on the same planet (the current 4 samples are all
in one small hilly cluster) to get a cleaner signal for debugging the
blend/sign semantics specifically.

# Update 2026-07-04 (scope decision): terrain-elevation port brought IN SCOPE; call chain traced further; live capture tool written, capture not yet run

User decision: since the escape hatch above failed, the terrain-elevation
subsystem (`FUN_14115b1a0` and what feeds it) is now explicitly in scope,
overriding the earlier "don't attempt to port this" guidance from the
REFRAMED update. This update records what a fresh trace found and sets up
the next concrete step (a live capture), rather than continuing to guess
from decompile alone -- per this repo's "live-verify before claiming an RE
fact is true" rule, which applies doubly hard to a subsystem this size.

**Traced one level deeper than the REFRAMED update below**: `FUN_14115b1a0`
calls `FUN_142982010` (per-layer batch evaluator, up to 6 times per
elevation query -- layer descriptors at ctx `+0xe5c,+0xdd8,+0xac0,+0xb44,
+0xbc8,+0xc4c`, each a 0x84-byte struct). Read `FUN_142982010` in full: it
is a generic BATCH noise evaluator (dedups identical query points in a
batch, evaluates each unique point once, scatters results back) -- but
every call site in `FUN_14115b1a0` passes batch size 1 (a single index
array `{0}`), so the batching/dedup machinery (~80 of its ~180 lines) is
provably dead weight for this project's use case and can be skipped in a
port aimed only at single-point elevation queries. For a batch of 1, it
reduces to: if the layer's enable flag (`layer_ptr+0x80`) is zero, the
layer contributes 0; otherwise it calls `FUN_142b28870` (the actual
per-point noise value) then `FUN_14297c330` (a ridge/terrace remap +
1024-level quantization) exactly once, and returns that single value.

Read both of those in full:

- **`FUN_14297c330`**: NOT itself a noise source -- it's a post-processing
  remap curve applied to a value already produced by `FUN_142b28870`.
  Reads layer-struct fields `+0x40,+0x50,+0x54,+0x58,+0x5c,+0x60,+0x64` to
  optionally apply a `powf`-based "ridge" reshape (gated on `+0x64 > 1.0`
  and `0 < +0x60 < 1.0`) and a `floorf`-based "banding/terracing" pass
  (gated on `+0x58 != 0.0`), each pulling additional jitter from
  `FUN_142b287c0(param_3)` (a per-cell hash, not yet read) -- then quantizes
  the final result to 1/1024 steps (`*1024+0.5, truncate, *0.0009765625`).
  This function never touches the query position directly; it only reshapes
  whatever `FUN_142b28870` already computed for that cell.
- **`FUN_142b28870`**: the actual per-point value generator, and it is NOT
  a single algorithm -- it dispatches on a per-layer type field
  (`param_5[2]`, read from a different part of the layer struct than the
  fields `FUN_14297c330` uses) into at least FOUR distinct code paths: type
  0 = constant 1.0 (layer contributes nothing but its remap curve), type 1
  = calls `FUN_142b28080` (not yet read) directly on interpolated
  fractional coordinates, type 2 = an inline cosine-domain-warp blend
  (`FUN_1401fc920`-based, fully readable in place, no further exports
  needed for this branch specifically), type 3 = routes through a
  DIFFERENT, vectorized 0x30-stride noise kernel
  (`FUN_1418202d0`/`FUN_14181f840`, not yet read, and structurally
  unrelated to the already-ported `terrain_noise3`/`FUN_14181e8f0` sector-
  jitter noise despite the similar address). Coordinates are pre-scaled by
  a per-layer inverse-frequency (`param_4` = `1/frequency`) and offset by
  two decorrelation constants derived from `param_6 % 13` and
  `param_6 % 17` (`param_6` is the jenkins-hash-derived `iVar4` mixed with
  a per-layer index offset, already visible in `FUN_14115b1a0`).

**This confirms, with fresh eyes, the same conclusion the 2026-06-27
`codex_handoff_track_b_offline.md` scope-correction already reached**: this
is a genuinely multi-algorithm, research-grade noise subsystem (at least 4
value-noise variants selectable per layer, a separate ridge/terrace remap,
6 layers per elevation query, plus the entirely separate
`FUN_1418b5110`/`FUN_1418b5b90`-rooted parameter-generation tree upstream
that decides each layer's frequency/amplitude/type from `planet_seed` --
itself independently confirmed this session to be a real recursive
seed-tree walk over dozens of struct fields, not a bounded formula). Not
something to finish blind in one sitting, and further blind reading is
low-value right now: we don't yet know which of the 4 per-layer noise types
actually occur for the layers relevant to override-candidate elevation
gating, so continuing to read `FUN_142b28080`/`FUN_1418202d0`/
`FUN_14181f840` risks porting branches that never fire in practice, or
missing which ones do.

**Concrete next step, unblocking the rest**: a live capture. Wrote
[gdb_capture_terrain_elevation](../tools/gdb_capture_terrain_elevation.md)
(`tools/gdb_capture_terrain_elevation.py`), modeled directly on the
existing `gdb_capture_sector_transform` pattern -- it breakpoints
`FUN_14115b1a0`'s entry/return during ordinary terrain streaming (no
crash-site logistics needed, just being near a planet's surface) and
records `(position, ctx pointer, height output)` plus a generous raw dump
of `ctx+0xa80..ctx+0x1150` (covers all 6 layer structs and every flag/field
`FUN_14115b1a0` itself reads) for offline replay once the noise math is
understood. **Not yet run** -- needs a live session. Once captured, the
dump directly answers "which noise type does each active layer use"
(`layer_ptr+0x7c`-ish region, exact per-layer type-field offset still to be
pinned from the raw bytes against this trace) without guessing, and gives
a real height to check any port against, including a partial one that only
implements whichever noise types the capture shows are actually enabled.

# Update 2026-07-04 (escape-hatch experiment): "skip elevation, snap raw dart-throw candidate to nearest enumerated cell" tried and FAILED -- no signal

Tried the cheap offline experiment proposed as an alternative to porting
`FUN_14115b1a0` (the terrain-elevation subsystem, see the REFRAMED update
below): draw the dart-throw sampler's raw RNG-driven candidate direction(s)
for the cell-20 (DISTRESSSIGNAL) override row, using the already-closed-form
seed (`lo32 = planet_seed & 0xffffffff` (or 1 if zero), `hi32 = rotl16(lo32)
^ (planet_seed>>32) ^ lo32`, state packed as this project's standard
`s0=lo32, s1=hi32` two-word scramble -- the SAME pattern already used
elsewhere in `prng.py`/`descriptors.py`/`ships.py`, not a fresh guess),
*skip* `FUN_1414d58a0`'s real elevation-gated acceptance test entirely
(treat the draw as auto-accepted), and snap the resulting direction to the
nearest cell in the already-validated offline
`crash_sites.enumerate_building_sector_ids` lattice. Cell 20 is always
override-list array-index 2 (`cells_in_entry_order`), and re-reading
`FUN_1414da2f0`'s per-entry loop (lines ~506-556 of the exported pseudocode)
shows cell 20's type byte (`0x14`) always takes the "pop the FRONT of the
already-generated candidate queue" path when the queue is non-empty -- so,
*given* the auto-accept assumption, cell 20's position should be phase-1's
FIRST accepted candidate (RNG draws 0-1 from the row seed), provided
earlier array entries (cells 2, 16) don't also consume the queue front --
traced their type bytes too: neither `0x02` (the only "reuse buffered
point" trigger, this planet's `planet_type` isn't the `0xe`-special case
either) so both take the unrelated "fresh 5000-try draw" branch, never
touching the phase-1 queue. This chain of reasoning independently arrives
at the same "just take the first draw" experiment the continuation prompt
proposed, which is a mild point in its favor -- but it did not pan out
empirically:

**Method**: for all 6 fixture planets in `placement_table_live_20260703.json`
(`k=0..5`) with a known cell-20 sector_id from
`override_row_cell_map_20260703.json`, computed the raw direction from RNG
draws `(u_a, u_b)` as `z = 1-2*u_a`, `r = sqrt(max(0,1-z^2))`,
`angle = 2*pi*u_b`, `(x,y,z_coord) = (cos(angle)*r, z, sin(angle)*r)`
(`FUN_1401fc920`/`FUN_1401fc840` were independently confirmed this session,
by re-reading their exported pseudocode fresh, to be plain range-reduced
`sinf`/`cosf` polynomials taking one radian argument each -- but Ghidra
drops the actual argument expression at both call sites in both the curated
export and the full master decompile, so which value feeds them could not
be recovered from decompile alone; the `2*pi*u_b` mapping is the standard
uniform-sphere-point formula, not a confirmed read). Then swept: which of
the two draws feeds the angle (`u_a` or `u_b`), all 6 axis permutations and
8 sign combinations mapping `(x,y,z_coord)` to world `(X,Y,Z)`, and which
draw-pair index `N` (1 through 40, i.e. also trying later candidates as a
crude proxy for "how many draws would real elevation-rejection burn before
landing on the true accepted point"). **480+ variants x 6 planets, zero
converged**: best result across the entire sweep was 1/6 planets matching
at `N=1` for exactly one axis/sign combination, with 0/6 at every other `N`
from 2 to 40 for that same combination -- indistinguishable from chance
given the lattice has on the order of 10^6 cells per planet (a single
1-in-6 hit under an exhaustive fishing search of this size is not a real
signal; every candidate direction, matching or not, also snapped to *some*
enumerated cell at a small distance, since the lattice is dense enough that
any random direction lands near something -- closeness alone is not
evidence of correctness).

**Conclusion: the escape hatch does not work, at least not in the form
tried.** Two live possibilities for why, neither pursued further
(time-boxed): (a) the auto-accept assumption breaks down earlier than
expected -- if the real elevation gate has a high rejection rate even
during PHASE 1 (the queue-filling pass, not just the per-entry fresh-draw
branches), the true front-of-queue point could correspond to RNG draws far
past index 0-1, and no small fixed `N` would find it without modeling
which candidates the real gate accepts; or (b) the direction formula itself
is wrong in a way no axis/sign permutation can fix (e.g. the angle argument
to `FUN_1401fc920`/`FUN_1401fc840` is not `2*pi*u_b` at all -- since Ghidra
dropped it, it might reuse `u_a` transformed differently, or depend on
`local_748` deterministically (a Fibonacci/golden-angle spiral) rather than
being drawn from the RNG a second time; the RNG-update block appears only
ONCE per candidate in the decompile, which is actually more consistent with
a deterministic-angle/random-height scheme than the 2-draw uniform-sphere
formula this experiment assumed). **Recorded as a clean, well-substantiated
negative result per the project's bounded-RE-first rule -- don't re-attempt
this exact experiment (this seed formula x this direction formula x
auto-accept x nearest-cell-snap) without new evidence for a different
direction formula.** The REFRAMED conclusion below (Task 2 needs either a
real terrain-elevation port or continued live-capture-only treatment)
stands.

# Update 2026-07-04 (continuation session): dart-throw sampler's acceptance test depends on an unported terrain-elevation subsystem -- Task 2 REFRAMED as likely NOT fully offline-portable

Picked up the "port the dart-throw sampler" next step from the prior update.
Read `FUN_1414d58a0` (the acceptance test, already exported) and
`FUN_1401fc840`/`FUN_1401fc920` (already exported) in full, and re-read
`FUN_1414da2f0` (the sampler loop) end to end. Conclusion: **this is not
the "moderate-complexity, self-contained port" the prior handoff assumed**
-- the acceptance test is fundamentally coupled to a real terrain-elevation
lookup subsystem that is not modeled anywhere in this project, and porting
that subsystem is a much larger undertaking than the dart-throw geometry
itself. Time-boxed here rather than starting that subsystem blind.

**What's confirmed, cheaply, and safe to reuse:**

1. `FUN_1401fc840`/`FUN_1401fc920` are exactly what they look like: classic
   range-reduced, minimax-polynomial `cosf`/`sinf` implementations (same
   structure, different coefficient tables and quadrant-selection branch).
   Trivial to treat as `math.cos`/`math.sin` in a port (float32 rounding
   differences are negligible next to the blocker below).
2. The custom RNG step in the sampler
   (`state = state*0x5a76f899 + carry; float = uint32(state) * 2^-32`-shaped,
   lines around `FUN_1414da2f0`'s `LAB_1414da6d2`) matches this project's
   already-ported PRNG update pattern -- no new primitive needed if this
   were otherwise portable.
3. **The entry-layout puzzle from the prior update is further confirmed,
   not contradicted, by a live byte-level re-check.** Decoded
   `placement_table_live_20260703.json`'s `overrides.entries[i].raw` (48
   bytes each) directly: bytes `[0,8)` = `sector_id` (matches
   `sector_id_hex` exactly), byte `8` = `valid`, bytes `[0x10,0x14)` =
   `spawn_row` as `int32` (matches `building_index` exactly, all 6
   planets/48 rows checked). This is the FINAL, POST-conversion state (the
   live capture happens after generation), so `sector_id`/`valid`/
   `spawn_row` are already correct here -- as expected, since the
   still-unlocated conversion step must run before any live scan can see
   them. **Correction for whoever reads the prior update's suggestion to
   "cross-check raw +0x32d8 dumps" against this fixture**: the trailing 16
   bytes of each 48-byte `raw` block (offset `[0x20,0x30)`) are NOT a
   leftover/pre-conversion position for that entry -- by the same
   offset arithmetic the prior update already worked out (`direction` at
   `[ptr+i*0x30, ptr+0x10+i*0x30)`, stride `0x30`), that range is exactly
   the *next* entry's `direction` field. Confirmed by checking magnitudes:
   these floats are on the order of 1e5-1e6, consistent with being *later
   overwritten* raw generation-time values rather than a small unit-length
   direction -- i.e. this fixture captures **no genuine pre-conversion
   position data at all**. There is nothing in either
   `placement_table_live_20260703.json` or
   `override_row_cell_map_20260703.json` to validate a ported sampler's raw
   output against; a fresh live capture (a watchpoint/read on `+0x32d8`
   mid-generation, before the conversion step runs) would be required to
   get one, and that capture would need to happen at exactly the right
   moment in generation -- itself a nontrivial live-RE task, not attempted
   here.

**The actual blocker: `FUN_1414d58a0`'s acceptance test cannot pass without
a real terrain-elevation query.** Tracing its body:

1. It calls `FUN_141183140` (a per-candidate placement-checking function,
   already partly characterized in the "REFRAMED" update above as
   reading-but-not-writing the override list) with the sentinel constant
   `_DAT_144871ef0` as its first argument -- i.e. no specific `sector_id`,
   a "find whatever's near this position" query, not the override-list
   lookup mode used elsewhere.
2. If that returns a candidate, it calls `FUN_14115b1a0(&position,
   ctx+0x1f50)` for a height/elevation value, then gates on
   `FUN_1414d6680(height, ..., ctx+0x3098, ctx+0x3258, index)` (a
   slope/water-level-style validity check) before accepting.
3. **`FUN_14115b1a0` (exported and read fresh this session, at master
   decompile line 2370390) is a real per-region elevation-blend lookup**,
   not a simple noise function: it jenkins-hashes a per-planet region seed
   at `ctx+0xab0` into a table index, then calls `FUN_142982010` five-plus
   times against distinct per-region-type tables (`ctx+0xe5c`, `+0xdd8`,
   `+0xac0`, `+0xb44`, `+0xbc8`, ...) and blends the results. This is
   consistent with NMS's real procedural terrain being a
   region/biome-blended heightfield, not a pure hash-of-position function --
   i.e. it depends on whatever per-region generation state populates those
   tables, which is a substantial, entirely separate subsystem this project
   has never ported (the existing `terrain_noise3`/
   `terrain_noise_jitter_position` port in `crash_sites.py` is a much
   smaller 3D simplex *jitter* used only in the sector-id hash chain -- a
   different, already-solved problem -- not this elevation system).

**Conclusion: Task 2 (deriving override-list positions/sector_ids from
`planet_seed` alone, fully offline) is likely not achievable without first
porting a real terrain-elevation subsystem** -- a project on the order of
"port NMS's procedural heightfield generator," not "port a rejection
sampler." That is far outside what a single session (or arguably this
project's current scope) should take on speculatively. This is being
recorded as the concrete, well-substantiated blocker rather than continuing
to guess from decompile alone, per the project's bounded-RE-first rule.

**Recommendation for whoever picks this up next**: don't resume Task 2
by reading more decompile. Either (a) accept the override-list
position/sector_id derivation as scoped OUT of "address-only, fully
offline" prediction and mark it as needing a live capture per-system (the
override list is already captured live today via
`tools/capture_placement_table.py`, so this isn't a capability regression,
just not a *predictive* one), or (b) if full elevation-independent
prediction is still wanted, time-box a live-capture-driven approach instead
(e.g. capture `FUN_14115b1a0`'s output for several known positions per
planet and see if a much cheaper approximation -- ignoring the
generation-scale region-table richness -- reproduces enough of it to be
useful for override placements specifically, which are already known to
cluster tightly around a few enumerated cells per the existing
`override_row_cell_map` fixture). Neither was attempted this session
(time-boxed).

# Update 2026-07-04 (later session): selector-site chooser CLOSED; override-position RNG seed derived; dart-throw sampler read but not ported

Continuing from the "REFRAMED" update below, this session used the full
249MB/7.6M-line master Ghidra decompile at `/home/admin/Documents/nms/NMS.exe.c`
(outside the repo; grep-able, not limited to the curated
`data/ghidra_exports/pseudocode/` subset) to export and read two
not-previously-exported functions in full: `FUN_1414da2f0` (override
position generator, called from `FUN_1414d96e0`) and `FUN_1414db420`
(selector-site chooser).

**Task 3 (selector-site chooser): CLOSED.** See new finding
[selector_site_is_override_list_cell20](../findings/selector_site_is_override_list_cell20.md)
for the full writeup. Short version: `FUN_1414db420` scans a list, in fixed
index order, for the first entry whose building type byte is
`0x14`/`0x20` (DISTRESSSIGNAL/its waterworld variant) — and offset
arithmetic proves that scanned list IS `cGcPlanet+0x32d8`, the
already-validated override list, reached via the system's per-planet array
(`manager + planet_index*0xd9070 + 0x5908/0x5910/0x58e8`, which is exactly
`cGcPlanet`'s own `+0x32d8/+0x32e0/+0x32b8` once you add the `0x2630`
planet-in-slot base confirmed at `cGcPlanet::Generate`'s own call site).
Since cell 20 is uniquely DISTRESSSIGNAL and is always array-index 2 in
`override_row_cell_map_20260703.json`'s live-verified
`cells_in_entry_order = [2, 16, 20, 22, 28, 28, 28, 28]` (6/6 planets), this
scan always and only lands on the cell-20 override row — fully explaining
"exactly one persisted selector site per planet, even unvisited" with **no
live-streaming/proximity mechanism at all**. No fresh live capture was
needed; this follows from an unambiguous decompile read plus the existing
fixture. `crash_sites.py` needs no code change (it already treats "selector
== cell 20" as ground truth) — this just explains *why* that's always true.

**Task 2 (override-position generator): RNG seed now closed-form; struct
layout puzzle resolved; sampler itself still not ported.**

1. **Seed formula derived and fixture-backed, no new live capture needed.**
   `FUN_1414d96e0` (`FUN_1414da2f0`'s caller) builds the RNG state as:
   ```
   lo32 = planet_seed & 0xffffffff              # already-known +0x3a80
   if lo32 == 0: lo32 = 1
   if *(byte*)(planet+0x3a88) == 0:              # already-known "valid" flag,
       state = 1                                 # always 1 in practice (see below)
   else:
       hi32 = (rotl16(lo32) ^ (planet_seed >> 32) ^ lo32) & 0xffffffff
       state = (hi32 << 32) | lo32
   ```
   The "unidentified companion field" `+0x3a84` flagged in the prior
   session's handoff prompt is **not a new field** — `cGcPlanet::Generate`
   copies `+0x3a80..+0x3a88` as a single 8-byte write
   (`FUN_14153c570`, already known), and the existing
   `generator_seed_anchor_live_20260630.json` fixture already captured that
   full 8-byte value bit-exact to the full 64-bit `planet_seed` for all 6
   planets — so `+0x3a84` is simply `planet_seed >> 32`. See the addendum on
   [generator_seed_anchor](../findings/generator_seed_anchor.md). The valid
   flag `+0x3a88` is confirmed always `1` in the same fixture, so the
   `state = 1` fallback branch is dead in practice — the formula above is
   fully closed-form from `planet_seed` alone, no live read required.
2. **The float-write-offset puzzle (raised in the prior handoff prompt) is
   resolved.** Reading `FUN_1414da2f0`'s two write statements
   (`*(float*)(ptr + 0x10 + i*0x30) = position...` and
   `*(float*)(ptr + i*0x30) = direction...`, both relative to the same loop
   index `i`) against the already-known/validated entry layout
   (`ptr+0x10+i*0x30 = {sector_id@0, valid@8, spawn_row@0x10}`, i.e.
   absolute `spawn_row` at `ptr+0x20+i*0x30`) shows: the 4-float **position**
   write lands exactly on `[ptr+0x10+i*0x30, ptr+0x20+i*0x30)` — i.e. it
   temporarily **overwrites the same 16 bytes that later hold
   `sector_id`+`valid`+padding**, without touching `spawn_row` (safely
   outside that range, confirmed also written earlier and independently by
   this same function's first loop). The 4-float **direction** write lands
   on `[ptr+i*0x30, ptr+0x10+i*0x30)`, i.e. the *previous* entry's trailing
   12 unused/padding bytes plus its own leading 4 bytes — never touching
   another entry's `sector_id`/`valid`/`spawn_row`. So: this function
   computes a *position* (a Poisson-disc/"dart throwing" bounded
   rejection-sample, RNG-driven, no terrain streaming involved) and a
   direction/normal, and stores the position **in the same bytes** the
   override entry's `sector_id`/`valid` occupy — meaning some other,
   still-unlocated step must later convert that raw position into a
   `sector_id` via the terrain-sector transform and overwrite these same
   bytes. That conversion step is the actual remaining gap, not the
   position generator itself.
3. **The sampler was read in full but NOT ported.** It's a bounded
   (`0x4e21` = 20001 iteration cap) blue-noise dart-throw against
   previously-accepted points in a shrinking search radius, using a
   circular-buffer/heap-backed neighbor structure
   (`FUN_1429d4640`/`FUN_140a70090`/`FUN_1429d2b30`) and an acceptance test
   `FUN_1414d58a0` — a real, moderate-complexity port (not a trivial
   formula), time-boxed out of this session per the bounded-RE-first rule.
   **Next step for whoever picks this up**: port `FUN_1414d58a0` (the
   acceptance test) and the dart-throw loop itself using the now-confirmed
   seed formula and write offsets above, then validate the resulting raw
   positions against `override_row_cell_map_20260703.json` /
   `placement_table_live_20260703.json` (only 8 positions per planet × 6
   planets needed) before trying to find the position→sector_id conversion
   step.
4. **Addendum (independent cross-check, same day): a concrete lead for the
   still-unlocated position→sector_id conversion step.** A parallel read of
   `FUN_1414da2f0`/`FUN_1414db420` (both exported this pass to
   `data/ghidra_exports/pseudocode/FUN_1414da2f0__1414da2f0.c` /
   `FUN_1414db420__1414db420.c`, matching the naming convention) reached the
   same conclusions as the update above independently. One addition: greping
   the master decompile for other readers/writers of the same
   `+0x5908`/`+0x5910`-style per-planet-slot fields `FUN_1414db420` reads
   turns up a write cluster around master-file lines ~2677400-2678250,
   inside a function starting at master line 2676175 (`FUN_1413328a0`, not
   yet exported or read). Two sibling *readers* of the same fields also
   exist, unread, near master lines ~2459407 and ~2793415. `FUN_1413328a0`
   is an untested but concrete next export target for finding the
   position→sector_id conversion (and possibly the per-planet-slot
   candidate list's own population, tying Task 2 and the now-closed Task 3
   together) — not read this session, flagged here rather than guessed at.

# Update 2026-07-04: table builder ported, offline, gated on the live fixture

`crash_sites.planet_placement_table(defs, ctx, used_in_cluster_cells=...)`
(new function, `5_validation/validate_crash_sites.py::validate_planet_placement_table`)
builds the full 1000-entry planet-wide table and is exact on
`placement_table_live_20260703.json`'s cells 0-26 (which covers the table
index 200 / cell-20 selector row) for 5 of 6 fixture planets, and matches
the total active-slot count for 4 of 6. Changes from the prior (known-wrong)
port:

1. `GUARANTEED_PROBABILITY` changed from `+inf` to `1.0`
   (`DAT_144869904`, live-confirmed) -- every written slot, including
   defaulted/disabled ones, carries probability 1.0 except the single
   boundary slot of a **sub-1.0** density, which carries `frac(density)`.
   The old `frac > 0.0` condition was wrong: once density >= 1.0 the
   boundary slot is ALSO 1.0, not fractional.
2. Each cell's `bi` (`building_index`, the row it writes into
   `cGcPlanet+0x32b8`) is the running cumulative sum of
   `region_building_count`'s existing per-cell counts (override count, plus
   `NumModelsToGenerate` when `building_definition_emits` passes -- including
   its `SCENE_CODE_CELLS` second-pass addition for the SAME cell), taken in
   cell order 0..62. Cells failing `building_cell_allowed` contribute 0 and
   keep the table's default `{0, 1.0, disabled}` cells, matching the live
   capture exactly (this part of the original port was already right).
3. The planet_type -> density_index map used to gate this (`6:0, 2:2, 1:3,
   4:5`) is the existing item-5 finding below, fitted, not yet derived from
   `planet_seed`/the address chain -- still an input the validator hardcodes
   per fixture planet, not a general capability. Deriving the real `biome`
   field (`planet+0x34a8`) from `planet_seed` remains open (folded into item
   4 below, alongside radius).

**Residuals** (both cause a divergence past cell ~26-27, not before):
- ptype 1 (k=2 in the fixture) mis-attributes some of its emit count to a
  neighbouring cell from cell 27 onward -- the row-level `bi` values stop
  matching there, but the PLANET TOTAL (`spawn_count`/active-slot count)
  still comes out exactly right, so whatever's wrong is a cell-to-cell
  shuffle within `used_in_cluster_cells`, not a missing/extra count. Traced
  as far as: `NORMAL_REGION_CLUSTER_CELLS`'s "all cells except {36, 45}"
  rule (fitted against a Korvax/ptype-0 target in an earlier session) is
  probably not the exact live cluster mask for ptype 1 specifically.
- ptype 4 (k=3, density_index 5) additionally drifts in TOTAL count (223
  predicted vs 209 live) starting cell 13 -- this is the same "223 vs 209"
  residual flagged before attempting the port; still unresolved, still
  isolated to this one (planet_type, density_index) combination.

Both are recorded here rather than chased further this session (time-boxed
per the project's bounded-RE-first rule); a fresh live capture with a
per-cell `mabUsedInCluster` dump for a ptype-1 and a ptype-4 planet would
settle them directly instead of more decompile-reading.

# Update 2026-07-04: override-list draw NOT found in the assumed functions

Investigated whether `FUN_1414dc660`/`FUN_1414dc770` (named in the prior
session's continuation prompt as building the override list "inside
`FUN_1414db6d0`, drawing from the entry-3 RNG stream") actually perform that
draw. Reading the exported pseudocode for all three functions shows they do
NOT:

- `FUN_1414db6d0` (the table-builder function this session ported) only
  **allocates** the `+0x32d8` array (`FUN_140213e50(param_5 + 0x32d8,
  iVar25)` where `iVar25` is the same override-count accumulator already
  modelled as `region_building_count`'s override contribution) and then
  fills `cGcBuildingSpawnData` ROWS at `+0x32b8` (including override rows)
  via `FUN_1414dc660`/`FUN_1414dc770` -- but those two functions write
  scene/filename/density-factor FIELDS of an already-indexed spawn-data row
  (density scaling, model-list filenames, particle/shelter flags); neither
  writes a `sector_id`, and neither draws from a `cTkPersonalRNG`/entry-3
  RNG state at all.
- This means the override list's actual per-entry `sector_id` (the thing
  `derive_override_list` would need to reproduce) is populated somewhere
  else -- most plausibly during the terrain-sector sweep itself
  (`FUN_141183140`, the same function the selector-site chooser question
  below is about), which would make the override sector_id a SPATIAL match
  (a real enumerated sector landing in the right building-def cell) rather
  than a seeded draw independent of geometry. That would also explain why
  the override list is uniformly "each cell's `NumOverridesToGenerate` rows,
  first within the cell's row range" (already known) without needing its
  own RNG stream: the rows are pre-allocated by the table builder, and the
  sweep fills in which physical sector each pre-allocated row corresponds
  to.
- **Not derived this session.** Continuing this requires either exporting
  `FUN_141183140`'s pseudocode past what's already captured (see the
  selector-site-chooser item below, same function) with attention to how it
  matches an enumerated sector to an override row index, or a live
  write-trace on `+0x32d8` during planet generation. Time-boxed per the
  project's bounded-RE-first rule rather than guessing further from
  decompile alone.

# Update 2026-07-04 (continued): FUN_141183140/FUN_1414d5d10 read in full, FUN_14115b500 (their caller) traced -- Task 2/3 REFRAMED, not closed

Continued the same day: read `FUN_141183140` (762 lines, in full this time)
and `FUN_1414d5d10` (333 lines, its callee -- already exported, not
previously read end to end) plus their caller `FUN_14115b500` (623 lines,
also already exported). This changes what's known, even though neither
question is closed:

1. **`FUN_141183140` is NOT a sector-sweep/enumeration loop.** It is the
   per-CANDIDATE processing function invoked once per terrain-sector
   sample: given a sector_id (`local_940`), it first checks the override
   list (`param_9[4]`/`param_9[5]`, stride 0x30, exactly the known
   `{sector_id@0, valid@8, spawn_row@0x10}` layout -- struct offsets
   re-confirmed, byte-for-byte) for a VALID entry whose `sector_id` matches;
   if found, it uses that entry's pre-stored `spawn_row` directly (no RNG).
   If NOT found, it calls `FUN_1414d5d10` -- which is the exact RNG-driven
   accept/reject logic already ported as `select_primary_building_for_sector`
   (`lVar8 = int(f1 * 999.0)` at line 75 of that file, i.e. the same
   `slot = int(f1*999.0)` formula, byte-identical). **Neither function
   writes an override entry's `sector_id`/`valid`** -- both only READ the
   override list. So the assumption that `FUN_1414db6d0`/these two
   functions perform the override-list DRAW was wrong on both counts (the
   allocator, confirmed last update; and the consumer, confirmed now) --
   the actual population site is still not found.
2. **`FUN_14115b500` (their direct caller) is a real-time terrain-streaming
   candidate-materialization function, not a generation-time selector.** It
   runs a per-frame/per-streaming-batch loop over `param_5` candidate
   positions near a live query point, calls `FUN_141183140` once per
   candidate to get up to 41 grouped building positions, then picks
   whichever of those 41 is CLOSEST to the query point and -- only when
   `param_9 == 2` (a "commit" mode) and the position passes a frustum/AABB
   test (`FUN_14115e650` + the `divps`/range check at lines 567-580) --
   calls `FUN_141188ac0` to actually spawn/stream it in. This confirms the
   generic finding already on record in
   `docs/track_c_terrain_sector_pipeline_next_session.md` ("the actual
   RNG-seeded assignment... happens at actual terrain-generation/streaming
   time, a different subsystem"): this whole call chain is proximity-driven
   scene streaming, not a one-time deterministic planet-generation pass.
3. **This REFRAMES rather than answers item 3 (selector-site chooser).**
   If materialization genuinely required camera/streaming proximity, a
   never-visited planet could never have exactly one persisted selector
   site -- but the live evidence says it does (item 4 of the original
   closure, "true even on unvisited planets"). So either (a) some other,
   NOT-yet-found generation-time pass (system/galaxy generation, a
   "guaranteed encounter" placement pass, or save-file population logic
   run once at system creation) independently commits ONE candidate
   without streaming, and this whole `FUN_14115b500`/`FUN_141183140`/
   `FUN_1414d5d10` chain is a red herring for THIS question (it's the
   generic POI streaming path, reused by many POI types, not the mechanism
   that decides "this planet's one guaranteed crash site"), or (b) the
   "unvisited" claim from the prior session needs re-checking (was it
   actually never streamed, or just never visited by the player while the
   system itself had been entered, which could still trigger a
   background/low-LOD streaming pass over the whole planet). Not
   resolved -- recorded as the concrete fork for the next session rather
   than guessed past.
4. **Task 2 still open, refined.** Given (1), the write to `+0x32d8` remains
   unlocated in every function read so far (`FUN_1414db6d0`,
   `FUN_1414dc660`, `FUN_1414dc770`, `FUN_141183140`, `FUN_1414d5d10`,
   `FUN_14115b500`). It is plausibly written from `FUN_14115b500`'s own
   caller (not yet exported) when `FUN_141183140` returns an ACCEPTED new
   building (not an override match) whose `building_index` maps to a cell
   with remaining `NumOverridesToGenerate` slots -- but this is an
   unverified hypothesis, not a finding.
5. **Next actionable step (either question): export pseudocode for
   `FUN_14115b500`'s own caller(s)**, or run a live write-trace/watchpoint
   on `cGcPlanet+0x32d8` and on the placed-building persistence flag during
   an actual play session -- both time-boxed attempts at reading further
   decompile without new exports were exhausted this session.

Planet radius/size-class derivation (item 4) was checked against
`4_seed_engine/galaxy.py` and found NOT already modelled there (no
`size_class`/LOD reference exists anywhere in the engine yet) -- confirmed
as a real gap, not just unwired, so it still needs either the `+0x3aa0` ->
`FUN_14153b950` chain traced from `planet_seed` or a fresh live capture of
`+0x3aa0` across a few known planets to fit it. Not attempted further this
session (no new pseudocode surfaced for it while chasing items 1-3 above).

# Closed by live capture (2026-07-03, system 0x00002400fc164930)

`tools/capture_placement_table.py` +
`data/crash_sites/fixtures/placement_table_live_20260703.json` +
`placed_crashed_ships_runtime_20260703_new_system.json`:

1. **Selector**: `slot = int(f1 * 999.0)` (`DAT_144869f64 = 999.0`, live) into
   the planet-wide table at `cGcPlanet+0x32C8` — 1000 12-byte entries
   `{i32 building_base_index, f32 probability, u8 enabled}`, cell `c` at
   indices `c*10..c*10+9`. `f1`/`f2` are the two DecoratorRNG floats from
   `sector_selector_rng_seed(sector_id)`; accept iff `enabled && prob > f2`.
2. **Probability semantics** (settles the old puzzle): `DAT_144869904 = 1.0`
   live. The boundary slot gets `frac(density)` only when `density < 1.0`;
   otherwise every written slot has probability 1.0. The ported
   `region_placement_table`'s `GUARANTEED=inf` / `frac>0` conditions are
   WRONG and must be fixed to match.
3. **Override list**: `cGcPlanet+0x32D8` ptr / `+0x32E0` count; entries at
   `ptr+0x10 + i*0x30` = `{u64 sector_id, u8 valid, i32 spawn_index@+0x10}`.
   All 8 entries per planet are genuine members of the planet's offline
   sector enumeration (8/8 verified). Spatial shape: one ~6-cell grouped
   cluster + 2 standalone cells per planet.
4. **13/13 crash sites explained**: every scanned crashed ship in the fresh
   system is either (a) the planet's single selector-placed site — always
   table index 200 = cell 20 slot 0 (DISTRESSSIGNAL) — or (b) an override
   list member. Zero unexplained.
5. **Density index = biome**: the table builder's density index is the
   generation-input field `planet+0x60+0x3448` (= `planet+0x34a8`), verified
   live 6/6 against the per-planet index fitted from live active-slot
   counts (k=0..5: 0,2,3,5,0,2).
6. **Bonus**: `planet_voronoi_seeds`/`voronoi_point_divisions` re-validated
   6/6 in this second, independent system.

# Closed 2026-07-03 (second pass): override row → cell mapping + POI family

Offline analysis banked in
`data/crash_sites/fixtures/override_row_cell_map_20260703.json` (gated by
`validate_crash_sites.validate_override_row_cell_map`):

1. **Override list structure is uniform**: every planet's 8 entries are each
   building-def cell's `NumOverridesToGenerate` rows — cells
   {2:1, 16:1, 20:1, 22:1, 28:4} in ascending row order (k=5 adds cell 32's
   water-gated override, row 62). Overrides come FIRST within a cell's
   spawn-row range; row == live table base(bi) + override offset for every
   live-enabled cell (14 rows grounded).
2. **Spatial shape decoded (k=3)**: the ~6-cell cluster = the field-verified
   autophage/dissonance debris field — epicenter = cell-20 override (row 33)
   at (+19.15,−136.87), members = cell-2 + cell-28×4 overrides (jettison
   pods). The two standalones are cells 16 and 22 at (−3.50,−64.11) /
   (+41.90,+102.05) — **identified live 2026-07-03 without travel**: reading
   each override row's `mpData+0xD3` type byte and scene path directly
   (`tools/scan_landmark_seed.py`, no landmark/streaming needed for these
   fields) shows cell 16 = **Portal** (type_byte `0x10`, scene
   `.../PORTAL/PORTAL.SCENE.MBIN`) and cell 22 = a **buildable-parts
   DEFAULTROOM** (type_byte `0x16`,
   `.../PARTS/BUILDABLEPARTS/DEFAULTROOM.SCENE.MBIN`). Neither is in
   `DISTRESS_TYPE_BYTES = {0x14,0x20,0x21,0x34}`, so neither can ever spawn a
   crashed-ship landmark — the building-def cell number fixes the building
   TYPE, and only cell 20 is DISTRESS-family. See
   `override_row_cell_map_20260703.json::standalone_poi_identification_live_20260703`.
3. **POI family is NOT row-determined**: the fighter-crash selector site and
   the autophage epicenter both reference spawn row 33 (cell 20, scene
   `DISTRESSSIGNAL/DISTRESSSCENE.SCENE` — live table and scanner
   spawn_data_index agree). Working rule is provenance: selector-placed
   cell-20 → crashed ship (1/1), override-cluster cell-20 → autophage
   epicenter (1/1).
4. **Capture layout correction**: the position vec3 captured at entry+0x20
   belongs to entry i+1 (both k=3 standalone cross-checks land on the next
   entry's enumerated cell, 579 m / 400 m); sector_id/valid/spawn_row offsets
   are confirmed correct by FUN_141183140's reads.
5. **Underwater correction**: k=5 row 62 → cell **32** by live bases (cell 31
   has NumOverrides=0), scene `DISTRESSSCENE_UNDER` — fixing the earlier
   cell-31 attribution that came from the drifting ported cumulative bases.

# Remaining work (all offline-testable against the banked fixtures)

1. ~~Port the corrected table builder~~ **DONE 2026-07-04** — see the update
   above. `crash_sites.planet_placement_table` +
   `validate_planet_placement_table`; 5/6 planets exact through the cell-20
   selector row, 4/6 exact on total active-slot count. Two residuals remain
   open (ptype-1 cell-attribution shuffle past cell ~27; ptype-4/di-5 total
   count drift, 223 vs 209) — see the update above for what's been traced so
   far.
2. **Derive the override list's positions/sector_ids from planet_seed**:
   investigated across three passes now (2026-07-04). Passes 1-2:
   `FUN_1414dc660`/`FUN_1414dc770`/`FUN_141183140`/`FUN_1414d5d10` all
   confirmed to only READ the override list, never write it; their caller
   `FUN_14115b500` is real-time terrain streaming, a red herring for
   generation-time population. Pass 3 (this session, see the newer update
   above): found and fully read the actual generator, `FUN_1414da2f0`
   (called from `FUN_1414d96e0`). Its RNG seed is now closed-form from
   `planet_seed` alone (formula in the update above), and the
   struct-layout puzzle (floats vs. the known `{sector_id,valid,spawn_row}`
   layout) is resolved: the position is written into the same bytes
   `sector_id`/`valid` later occupy, meaning a still-unlocated conversion
   step must turn that raw position into a `sector_id` afterward. The
   dart-throw sampler itself (bounded Poisson-disc rejection sampling) was
   read in full but not ported — a real, moderate-complexity port, not a
   trivial formula. **Next step**: port `FUN_1414d58a0` + the dart-throw
   loop using the confirmed seed/offsets, validate raw positions against
   the fixtures, then find the position→sector_id conversion step.
   **Update 2026-07-04 (continuation session): this "next step" turned out
   to be blocked, not just unfinished** — see the newer update at the top
   of this file. `FUN_1414d58a0` depends on a real, unported
   terrain-elevation subsystem (`FUN_14115b1a0`, a per-region
   elevation-blend lookup), so the dart-throw sampler cannot be validated
   or completed offline without first porting that subsystem — a much
   larger undertaking than this item originally assumed. Also: neither
   fixture named above actually contains raw pre-conversion position data
   to validate against (see the same update for why) — don't re-attempt
   that specific validation approach without a fresh, carefully-timed live
   capture.
3. ~~The selector-site chooser~~ **CLOSED 2026-07-04** — see
   [selector_site_is_override_list_cell20](../findings/selector_site_is_override_list_cell20.md).
   It's not a live-streaming or save-population mechanism at all: the
   "selector" is just the override list's own cell-20 entry, found by
   `FUN_1414db420` via a fixed-index-order first-match scan for a
   DISTRESSSIGNAL-type entry. Since cell 20 is uniquely DISTRESSSIGNAL and
   always array-index 2 in the override list's live-verified entry order,
   this scan always lands there — true on unvisited planets because the
   override list itself is populated at generation time regardless of
   visit (already known), not because of anything visit-dependent in this
   scan.
4. Derive `biome` (+0x34a8) and planet radius/size class from the address
   chain for address-only table construction. Checked 2026-07-04:
   `4_seed_engine/galaxy.py` has no size-class/LOD modelling at all yet, so
   this is a real gap, not just unwired — needs either the `+0x3aa0` ->
   `FUN_14153b950` chain traced from `planet_seed`, or a live capture of
   `+0x3aa0` across a few known planets to fit it.

# Superseded

The 2026-07-03 morning probe
(`data/crash_sites/fixtures/placement_filter_probe_20260703.json`)
disproved the original naive per-building wiring (1/14) and predicted the
999.0 scale from fixture evidence alone — kept for the record; the live
capture above confirms and supersedes its open unknowns.

# Related

* [mseed_equals_building_sector_id finding](../findings/mseed_equals_building_sector_id.md) — mSeed == sector_id, the foundation this builds on.
* [distresssignal_building_def_index finding](../findings/distresssignal_building_def_index.md) — cell 20 = DISTRESSSIGNAL, now re-confirmed by 6 selector sites at index 200 in a second system.
* [voronoi_seed_derivation finding](../findings/voronoi_seed_derivation.md) — supplies enumeration inputs; re-validated here.
* [selector_site_is_override_list_cell20 finding](../findings/selector_site_is_override_list_cell20.md) — closes item 3 above.
* [Track B — Crashed Ships](../tracks/track_b_crashed_ships.md) item 1.
* [Track D — UI/API Productization](../tracks/track_d_ui_api.md) item 2.
