# Continuation prompt: finish the terrain-elevation port (three objectives)

Paste everything below into a fresh session.

---

Read `AGENTS.md` in full before doing anything else — **especially rule 7**
(a new, high-value technique found this session: when Ghidra's pseudocode
drops or miscounts a call's arguments, `objdump -d -Mintel
--start-address=<va> --stop-address=<va>` against the real `NMS.exe` on
disk resolves the exact Win64 register/stack wiring; Ghidra VAs are usable
directly since the binary's real `ImageBase` matches Ghidra's convention).
Then read `okf/index.md`, then `okf/open_questions/sector_placement_table_filter.md`
in full — especially its **newest update at the top, "2026-07-04 (live
capture + first port attempt)"** — and `okf/tracks/track_b_crashed_ships.md`
item 1's latest sub-update. Do not re-derive anything already established
there. Run the six validation gates before and after any change to
`4_seed_engine/`:

```
python -B 5_validation/validate_galaxy.py
python -B 5_validation/validate_ships.py
python -B 5_validation/validate_crash_sites.py
python -B 5_validation/validate_ship_appearance.py
python -B 5_validation/validate_first_wave.py
python -B 5_validation/validate_expert_boundaries.py
```

## Why this prompt exists, and what's actually being built

The deliverable the user actually wants is: **given a portal address
(glyphs), predict every planet's guaranteed crash-site type and
coordinates** — a tool for the community to find exotic crashed ships
without exploring. This turned out to depend on more than it first
appeared: the guaranteed "selector" crash site is not a separate simple
mechanism — per
[selector_site_is_override_list_cell20](../okf/findings/selector_site_is_override_list_cell20.md),
it **is** the planet's override list's own cell-20 entry. So its actual
world position (and therefore which of the planet's enumerable
sector_ids/mSeeds it is, and therefore the crashed ship's type/rarity via
the already-validated `ships.select_civilian_model`) depends on the
override-list's position generator — a Poisson-disc dart-throw sampler
(`FUN_1414da2f0`) whose acceptance test is gated on real terrain elevation.

**This is a discrete, chaotic dependency, not a fuzzy one.** The sampler
draws a candidate, tests it against a hard elevation/slope threshold, and
either keeps it or draws again from the *next* RNG state. A slightly wrong
elevation value doesn't give a slightly wrong final answer — it flips an
accept/reject decision, which desyncs the RNG stream from that point on and
produces a completely unrelated candidate. This was already demonstrated
empirically earlier the same day: an "ignore elevation, auto-accept the
first candidate" escape hatch scored 0/6 planets across 480+ variant
hypotheses (see the "escape-hatch experiment" update in the open-question
doc) — no partial credit for being close. So the bar for this port is
essentially bit-exact reproduction of the real game's float32 arithmetic
through every step that feeds a threshold comparison, not an approximation.

## The three objectives for this session

1. **Fix the terrain-elevation port (`FUN_14115b1a0`) so it reproduces real
   captured heights.** Start here — it has the fastest feedback loop, since
   real ground truth already exists.
2. **Port the slope/water-level acceptance gate (`FUN_1414d6680`)** — not
   read at all yet. This is what actually turns a height value into
   accept/reject for the dart-throw sampler; per the open-question doc's
   "REFRAMED" update, it's called as
   `FUN_1414d6680(height, ..., ctx+0x3098, ctx+0x3258, index)` from
   `FUN_1414d58a0`, immediately after the `FUN_14115b1a0` height call.
3. **Port the spatial "is this position already taken" check** —
   `FUN_141183140` called in "sentinel" mode (with the sentinel constant
   `_DAT_144871ef0` as its first argument) from within `FUN_1414d58a0`,
   before the height/slope check. Not traced this session; `FUN_141183140`
   itself was already read once for a *different* purpose (the
   override-list-lookup mode, see the "REFRAMED" open-question update) —
   re-read it specifically for the sentinel-mode branch this time.

Objective 1 is the one with real, worked progress already — do that first.
Objectives 2 and 3 are unstarted; their job is to complete
`FUN_1414d58a0` (the full acceptance test) once objective 1's height
function is trustworthy, so the dart-throw sampler can finally be validated
end-to-end against the override-list sector_id fixtures
(`override_row_cell_map_20260703.json`, 6 planets' cell-20 sector_ids
already known).

## Objective 1: what's already done, and the concrete bug to find

**Ground truth exists.** `tools/gdb_capture_terrain_elevation.py` (modeled
on the existing `gdb_capture_sector_transform` pattern) was run live this
session and captured 60 real `(position, ctx raw bytes, height)` samples
across two planets, banked at
`data/crash_sites/fixtures/terrain_elevation_live_20260704.json`. That
fixture also carries the two noise data tables
(`noise_perm_table_hex`/`noise_gradient_table_hex`, live-extracted from
process memory at their fixed VAs `0x144781300`/`0x144781200` — see the
open-question doc for how, if you ever need to re-extract them or verify
against a different game build). One of the two captured planets
(`ctx=0x9a38e740`, 6 samples) is the SAME planet as the k=3 fixture planet
in `placement_table_live_20260703.json` (seed64 match confirmed exactly),
so its cell-20 override sector_id is already known for later end-to-end
validation; the other (`ctx=0x9a1035f0`, 54 samples, seed
`17701014095781778218`) has no other fixture to cross-check but gives a lot
more height-function-only debugging signal.

**The algorithm is identified and the wiring is disassembly-verified — do
not re-derive this.** All 5 active layers on both captured planets use
noise type 3 (of 4 possible types dispatched by `FUN_142b28870`), which
resolves to `FUN_14181f840` (the scalar path; `FUN_1418202d0` is its 4-wide
SIMD twin, irrelevant for single-point queries). This is a real, public,
well-documented technique: analytic-derivative simplex-noise fBm with
erosion-style domain warping (the "warped fBm terrain erosion" style
associated with Inigo Quilez's terrain articles). The exact
`param_1..param_10` → layer-struct-offset argument mapping was verified via
`objdump` cross-checking the call site (inside `FUN_142b28870`) against the
callee's own prologue — see the open-question doc's newest update for the
full mapping table; it is NOT ambiguous, trust it.

**A first full port exists and does NOT yet reproduce real heights.** See
`docs/track_b_terrain_elevation_port_wip.py` (run it directly:
`python3 docs/track_b_terrain_elevation_port_wip.py` from repo root — it
loads the fixture itself). Result against all 60 real samples: mean error
about -102, and **every single sample where the max-chain layers
(`ac0`/`b44`/`bc8`/`c4c`) are all weaker than the flat `base_height` field
predicts EXACTLY `base_height`** (60/60 samples in the latest run pin at or
very near the flat base value or a small perturbation, never tracking the
real height's variation the way 32-285 real values demand). This is a
strong, specific signal, not vague noise:

1. **Most likely bug, start here**: the additively-combined `dd8` layer
   (`local34` in `FUN_14115b1a0`'s own pseudocode, added at the very end:
   `return fVar6 + local34;`, NOT part of the max-chain) is evaluating
   *negative* (then clipped to 0 by the function's own
   `local34 = max(0.0, local34)`) in nearly every sample. Given `dd8` has
   amplitude/quantization scale 300 (by far the largest of the 5 active
   layers — see the decoded layer fields in the open-question doc's
   update) and real heights vary 32-285, `dd8` is almost certainly meant to
   be the DOMINANT positive contributor most of the time, not usually
   zero. Suspect the `FUN_14297c330` remap formula
   (`(fVar2-(1.0-radius))*(1.0/radius)*fVar3`) was transcribed with a
   sign/operand-order bug, or the `radius` field (`layer+0x60`, via
   `sqrt(max(0.5, layer+0x60))`) is the wrong field for what's actually a
   scale/threshold parameter, or the raw `FUN_14181f840` fBm output isn't
   centered/scaled the way the `clamp(raw,0,1)` step assumes. Re-derive
   `FUN_14297c330` line-by-line against the pseudocode (already exported,
   read carefully in the session that identified it) rather than trusting
   the WIP script's transcription.
2. **The ridge-reshape sub-hash is a known, separate gap**, not yet
   ported: `FUN_14297c330`'s `powf`-based "ridge" branch (gated on
   `layer+0x64 > 1.0 && 0 < layer+0x60 < 1.0`) is active for 3 of the 5
   layers (`b44`,`bc8`,`c4c` — confirmed from the decoded struct fields)
   and needs a per-cell jitter from `FUN_142b287c0`, which itself calls a
   yet-unread `FUN_141821540` (apparently a second, simpler noise
   primitive — not the same fBm). The WIP script stubs this as disabled
   (`fVar3=1.0`), which is known-wrong for those 3 layers. Fix suspect #1
   first and re-measure before spending time here — #1 looks like the
   dominant error given it affects `dd8` (ridge-disabled on this planet)
   just as badly as the ridge-affected layers.
3. Only after 1 and 2: re-verify the outer max-chain sign semantics in
   `FUN_14115b1a0` (`+0xb41`/`+0xbc5`/`+0xc49`/`+0xccd`, all `0` in the
   captured fixture) are being read the right way around (`0` → `max`,
   nonzero → `current - val` clamp) — this was assumed, not disassembly-
   verified, though it's a much smaller suspect than #1.

**Debugging approach**: instrument `docs/track_b_terrain_elevation_port_wip.py`
to print the RAW `fbm_14181f840` output and the post-remap value for `dd8`
specifically across the 60 samples (before the final `max(0.0, ...)` and
`base_height` blend), and sanity-check the sign/magnitude distribution
against what a sane "large-scale terrain layer" should look like (roughly
symmetric around some baseline, dominant contributor most of the time, not
almost-always negative). If it's the remap formula, fixing it should be a
small, surgical change to `evaluate_layer()`'s remap section, not a rewrite
of the fBm itself (which is disassembly-verified and much more likely
correct as-is).

## Ground rules

- **The precision bar is real, not approximate.** Per the discussion this
  session: because this feeds a discrete rejection-sampling accept/reject
  test, "close" is not partial credit. Don't declare victory on visual
  similarity to real heights — the actual test is whether the FULL pipeline
  (elevation + slope/water gate + spatial check, once all three objectives
  are done) reproduces the exact accepted candidate for the 6 known
  cell-20 override sector_ids in `override_row_cell_map_20260703.json`.
- Don't touch `4_seed_engine/` until the port is actually validated end to
  end — keep working in `docs/track_b_terrain_elevation_port_wip.py` (or
  its successor) until it passes, THEN promote to `crash_sites.py` with a
  proper validator in `5_validation/validate_crash_sites.py`, following
  existing patterns (e.g. `validate_planet_placement_table`).
- If you need more/different live capture data (e.g. a flatter area to
  isolate `dd8`'s behavior, or a planet with `layer+0x64<=1.0` everywhere
  so the ridge stub can't be the confound while debugging suspect #1), the
  tool is `tools/gdb_capture_terrain_elevation.py` — same usage pattern as
  documented in `okf/tools/gdb_capture_terrain_elevation.md`
  (`pgrep -fa "NMS.exe$"` then `gdb -p <pid> -batch -x
  tools/gdb_capture_terrain_elevation.py`). `ELEV_MAX_CAPTURES`/
  `ELEV_MIN_SPREAD` env vars tune it.
- Update `okf/open_questions/sector_placement_table_filter.md` (new dated
  update, don't rewrite history) and `okf/tracks/track_b_crashed_ships.md`
  for anything confirmed or ruled out, and run
  `python -B tools/validate_okf_bundle.py` after editing.
- If you find and fix the bug in objective 1, don't stop there — objectives
  2 and 3 are required before the dart-throw sampler as a whole can be
  validated against the known override sector_ids. A correct height
  function alone doesn't complete the acceptance test.
- Time-box per the project's bounded-RE-first rule, but note this specific
  chain (elevation → slope/water gate → sentinel check → full dart-throw
  validation) is now understood to be load-bearing for the actual
  deliverable (address-only crash-type+coordinate prediction), not a
  nice-to-have — see the "Why this prompt exists" section above. Don't
  deprioritize it the way earlier sessions treated it as optional scope.

## Related reading (don't re-derive, already established)

* [selector_site_is_override_list_cell20 finding](../okf/findings/selector_site_is_override_list_cell20.md)
* [Open question: sector placement-table filter](../okf/open_questions/sector_placement_table_filter.md) — full trace of everything in this prompt, in much more detail
* [Track B — Crashed Ships](../okf/tracks/track_b_crashed_ships.md)
* [gdb_capture_terrain_elevation tool doc](../okf/tools/gdb_capture_terrain_elevation.md)
* `AGENTS.md` rule 7 — the objdump technique
* `data/crash_sites/fixtures/terrain_elevation_live_20260704.json` — the live capture ground truth
* `docs/track_b_terrain_elevation_port_wip.py` — the first port attempt, not yet correct
