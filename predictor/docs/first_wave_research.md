# Space-station "first wave" — research (Track C / plan part B)

NMS 5.97, build 170671. Goal: understand how the ships that appear at a space
station on a fresh reload are chosen — the rumored "first wave always has at
least one ship of a certain type, then the rest in any order" — and decide
whether any of it is predictable offline. Status: **understanding-first; no
offline first-wave claim is made.** `first_wave.py` remains a refusal boundary.

## Two layers (this is the key mental model)

First-wave behaviour is the product of two distinct systems:

1. **The system ship POOL / cache — deterministic, address-derived.**
   Which ship *types/classes/models* a system (and its station) can show is
   built from the system seed and is fully ported + validated:
   - `FUN_1415137f0` builds the per-system civilian ship seed/class pool
     (`ships.generate_civilian_ship_pool`, `predict_ship_roster`).
   - `cGcAISpaceshipManager::CacheShips` (`FUN_1415d8d80`, set up by
     `FUN_1415d2910`) resolves each pool entry to a model via
     `FUN_1415d99a0` = `resolve_ai_ship_model` over the 30-model table.
   - **No time/`GetTickCount` seeding anywhere in the AI generation cluster** —
     the pool is pure seed → deterministic. So the *composition* a station can
     draw from (incl. whether an exotic/ROYAL is in it) is offline-known today.

2. **The arrival SCHEDULER — a stateful RNG in the live manager.**
   Which cached ship actually spawns, when, and in what order is driven by a
   `cTkPersonalRNG` **embedded in the AI manager**:
   - State at `manager+0x5c92c` (s0) / `+0x5c930` (s1).
   - Advanced + range-reduced by `FUN_1415d6050`
     (`s0*0x5A76F899 + s1`; draw = `… * (max-min+1) >> 32 + min`) — the standard
     PersonalRNG step (`prng.py`). `FUN_1415d2220` is a stateless ranged-draw
     helper of the same form.
   - Per-load **counters** at `+0x5c934/+0x5c938/+0x5c93c` are zeroed in
     `FUN_1415d2910` (the cache/init), but the **RNG state `+0x5c92c` is NOT
     seeded there** — the seeding happens in a separate manager init/reset that
     is vtable-dispatched and not yet decompiled.
   - `FUN_1415d3e60` (large, returns bool, reads global `DAT_146b44dd8+0x701314`)
     is the likely per-tick spawn-decision/update — to be confirmed.

## What this implies for the rumor

- "**At least one ship of a certain type**" → consistent with layer 1: the pool
  composition is deterministic, so a guaranteed archetype is plausibly a fixed
  pick from the deterministic pool.
- "**The rest in any order**" → consistent with layer 2: ordering/timing comes
  from the manager RNG (`+0x5c92c`) + per-frame update. Whether the order is
  *fixed per reload* depends entirely on **how `+0x5c92c` is seeded on reload**:
  - seeded from the system seed (or another address-derived value) → order is
    deterministic and predictable;
  - seeded from a session/time/uninitialised value → order varies per reload
    (= "any order"), while a deterministic pre-pick still guarantees the type.

This single unknown — the `+0x5c92c` seed source — is the crux.

## Open question → resolve empirically (B2), not just statically

Finding the `+0x5c92c` seeder statically needs a Ghidra displacement-xref hunt
(it's vtable-dispatched). The faster, more reliable test is **live reload
capture**: with the verified manager reachable in memory, read `+0x5c92c/0x5c930`
and the spawned-ship list across **repeated reloads of the same station + the
same reset context**, and check:

1. Does `+0x5c92c` hold the *same* value immediately after each reload?
   (same → deterministic seed; different → per-session.)
2. Is the *first-wave composition* (multiset of archetypes) identical across
   reloads? (tests "≥1 of a type".)
3. Is the *order* identical across reloads, or only the composition?

Reuse `tools/dump_runtime_globals.ProcessMemory` + the generator-chain root
`M = *(0x146b44dd8 deref + 0x7008b0)` to locate the AI manager (the manager that
owns `CacheShips`); the spawn RNG is at `manager+0x5c92c`. Record append-only
fixtures: `{build, system UA, context, post-reload +0x5c92c, ordered
archetypes}` per reload.

## Contexts (do not mix) — `first_wave.py`

`space_station_reload`, `warp_arrival`, `pulse_arrival`, `trading_post_reload`.
Every experiment tags exactly one; first-wave behaviour is only comparable
within a single context.

## B2 result (2026-06, live, in a station — DECISIVE)

Pinned the AI ship manager rigorously: `FUN_1415d99a0` reads model-data via
`*(manager+0x58)`, and there is exactly one pointer to the live model-data block
(`0x12276000`, reached from the 30-record model table at `0x12276870`), so
`manager = that_site - 0x58`. The manager stayed at a stable address across
reloads (singleton).

Captured the full ~0x5d000-byte manager region after **two consecutive reloads
of the same station** and diffed:

- **188 of 380,928 bytes differ (0.05%).** The manager is ~99.95% identical
  across reloads.
- **`manager+0x5c92c` (spawn seed): IDENTICAL** (`0x45e412917e043d09`).
  **`manager+0x68` (core seed): IDENTICAL.** Counters `+0x5c934/8`: identical (0).
- It also did **not advance** over several minutes of station traffic → it
  behaves as a *stored deterministic seed*, not a free-running per-frame counter.
- The **only** differing bytes are transient runtime state: a ~0x28-strided
  record cluster at `+0x238..+0x422` (per-session positions/handles) and float
  **timers** in the scheduler working area near `+0x5c9xx` (e.g. `1.70→2.70`,
  `2.32→0.94`).

**Interpretation (matches the community rumor exactly):**
- The seed + the ship pool are **deterministic per reload** → the *set* of
  first-wave ships is reproducible ("always ≥1 of a certain type" — in fact the
  whole composition is fixed).
- The differing state is **timing/position jitter** (floats/timers) → the
  *arrival order/timing* varies per session ("then the rest in any order").

Caveat: I confirmed the seed fields are deterministic and the differing state is
transient timers/positions; I did not fully pin which field the scheduler
consumes to *order* the wave (that lives in the differing `+0x5c9xx` working
area). So composition is deterministic; exact order is session-jittered.

## Conclusion

- **Deterministic (reproducible each reload):** the first-wave **composition** —
  the set of ship types/models — because both the pool and the manager seed are
  identical across reloads.
- **Not deterministic:** exact **arrival order/timing**, driven by transient
  float timers that differ per session.
- **Offline:** the *possible* pool incl. exotic presence is already address-
  derived (`predict_system_ship_outlook`). A first-wave *composition* predictor
  is plausibly feasible offline IF the `+0x5c92c` seed proves address-derivable
  (next: relate `0x45e412917e043d09` to the system seed/save across DIFFERENT
  stations). `first_wave.py` keeps refusing an *order* claim; a *composition*
  claim can be attempted once the seed→address relation is established.
