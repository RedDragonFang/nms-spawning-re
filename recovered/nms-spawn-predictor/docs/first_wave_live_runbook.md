# First-wave live run — step-by-step (read-only)

NMS 5.97, build 170671. Goal of this run: capture the **wave batch seed**
(`record+0x20`) across two reloads of the same station and let the probe decide
whether the first wave is deterministic. Phase 15 (docs/first_wave_research.md)
proved that seed is the only session-variable input to the whole wave.

Everything here is read-only: the probe opens `/proc/<pid>/mem` `O_RDONLY` and
never writes game memory or saves. Do **not** edit live saves.

## 0. Prereqs
- NMS running and you are **at / docking at a space station** (so the AI ship
  manager is resolvable and a first wave is spawning).
- A terminal in the project root:
  `cd ~/Documents/nms-spawn-predictor`
- (Optional) the packed UniverseAddress / glyphs of the current system, to also
  re-confirm `manager+0x68 == FMix02(packed UA)`.

> **Why timing is the whole game (lesson from the 2026-06-26 GPT captures):**
> 187 manager dumps sampled at 2 s intervals had the spawn-event queue
> (`manager+0xe0`/`+0xf0`) **empty in every single one** — the batch seed was
> never captured. The records live for only the few seconds the spread
> `START_TIME`s take to elapse, and a fixed-interval sampler misses them. Use the
> `--watch` mode below, which polls fast and auto-captures the instant the queue
> populates. (Also: those dumps were of the manager struct only; the record array
> is a separate heap allocation, so it can never be recovered from a manager dump
> — you must read it live, which `--watch` does.)

## 1. Start the watcher, THEN reload
The watcher resolves the manager once and polls the queue every 0.25 s, saving a
full snapshot the moment a wave appears. Start it first, then trigger the wave:

```bash
# start watching (60 s window); add --ua to self-verify +0x68
python -B tools/probe_first_wave.py --watch 60 --label reloadA
# (optionally:  --watch 60 --label reloadA --ua 0x00003200026072cb)
```

Then, in-game, **reload the station** (standard first-wave reset — keep the
**same context** each run; we are testing `space_station_reload`). The watcher
prints `[hit N] queue populated — … seeds=[…]` and saves each hit to
`data/first_wave_captures/`. If it ends with `0 populated-queue capture(s)`, see
the pivot note in §4.

## 2. Second run (same station, same context)
Repeat with a different label so the two are easy to diff:

```bash
python -B tools/probe_first_wave.py --watch 60 --label reloadB
```
then reload the same station again.

## 3. (Optional) manual single-shot
If you prefer manual timing, capture within ~10 s of arrival instead:
```bash
python -B tools/probe_first_wave.py --label reloadA   # one snapshot now
```

## 4. Verdict
Diff a populated snapshot from each run (use the actual filenames printed):

```bash
python -B tools/probe_first_wave.py --diff \
  data/first_wave_captures/fw-reloadA-<ts>.json \
  data/first_wave_captures/fw-reloadB-<ts>.json
```

**If the queue never populated (0 hits both runs):** the batch first wave is not
flowing through the `manager+0xe0` event path at the sampled moments — likely
station ambient traffic is spawned directly from the `CacheShips` pool rather than
queued as spread-point events. In that case the next target shifts: trace the
direct-spawn path off `CacheShips`/`FUN_1415d8d80` instead of `request+0x98`.
Report the 0-hit result and we re-aim there.

Interpretation (the probe prints this for you):
- **Batch seeds REPRODUCE** → the wave is deterministic. Next step is purely
  static: trace `request+0x98`'s setter (the station-traffic caller of
  `FUN_141397ef0` / `FUN_141381cb0`) to learn what the seed is keyed to. If it is
  address/system-seed-derived, an offline first-wave model becomes possible.
- **Batch seeds DIFFER, `+0x5c92c` unchanged** → the variance comes from
  `request+0x98` itself (not the live RNG). Capture what context changed between
  reloads; the seed may be time/counter/save-state derived.
- **Batch seeds DIFFER, `+0x5c92c` also changed** → consistent with the live-RNG
  path (`param_8 == 0`); arrival order is not address-only, only reproducible from
  a captured RNG state.

## 5. Optional extra signal
- Note in-game the actual arrival order/types of the first few ships for each
  reload, so a deterministic batch seed can later be tied to an observed sequence.
- If you can, also record the glyphs/UA and pass `--ua` so each snapshot self-
  verifies `manager+0x68`.

## What we already know going in (so we don't re-test it)
- `manager+0x5c92c` was identical across two consecutive reloads (B2) and fixed
  across five systems (B3), and did not advance over minutes of traffic — so a
  plain `+0x5c92c` before/after is **not** the new information; `record+0x20` is.
- `manager+0x68 == FMix02(packed UA)` is verified 5/5 (validate_first_wave.py);
  `--ua` just re-confirms the manager is correctly resolved this session.

## If the manager won't resolve
The probe prints `manager not resolved`. Causes: not in a loaded system, not near
a station, or the model-table signature moved. Make sure you are actually at a
station with ambient traffic, then re-run.
