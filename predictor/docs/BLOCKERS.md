# Blockers

## BLOCKER-1 (Phase 2): No released libMBIN matches NMS 5.97 MBIN structs

**Status:** Open for general MBIN→MXML decompilation, but no longer blocking
the current system/planet/civilian-ship predictor. Required NMS 5.97 solar
globals and AI ship model tables were recovered from read-only runtime memory.

### What was attempted
- Extracted target MBINs from HGPAK paks successfully (container format fully solved — see `1_extraction/hgpak.py` and algorithm_notes.md).
- Decompiled via `libMBIN.NMSTemplate.DeserializeBinaryTemplate(reader, className)` (headerless payloads; class auto-resolved from filename via reflection over `libMBIN.dll`).
- Also reconstructed a proper 0x60 MBIN header (real GUID, via `WriteToMbin` on an empty template) and ran the **official** `MBINCompiler-linux`.

### What failed
Every targeted file fails during deserialization, always at its **first `List<>` field**, e.g.:
```
GcSolarGenerationGlobals  -> InvalidListException: magic 3D4CCCCD expected xxxxxx01 at 0xE0
GcAISpaceshipGlobals      -> InvalidListException: magic 40800000 expected xxxxxx01 at 0x90
GcGameplayGlobals         -> InvalidListException: magic 3F800000 expected xxxxxx01 at 0xA0
GcSpaceshipGlobals        -> InvalidListException: magic 3F000000 expected xxxxxx01 at 0x280
```
The "magic" values (3D4CCCCD=0.05, 40800000=4.0, 3F800000=1.0, 3F000000=0.5) are **float32 data**, i.e. libMBIN reads a `List` header where the file actually holds inline floats.

### Root cause (diagnosed)
Field-level **struct drift**. Concrete example for `GcSolarGenerationGlobals`:
- libMBIN layout: `0xC0 Vector3f SolarSystemSize`, `0xD0 List AsteroidSettings`, `0xE0 NMSString0x10 ...`
- raw 5.97 bytes at `0xD0`: `00 00 c0 3f 00 00 80 3f 00 00 00 3f cd cc 4c 3d` = floats `1.5, 1.0, 0.5, 0.05` — **not** a 16-byte list header.

Tested libMBIN **6.43.0-pre1, 6.44.0-pre3, 6.45.0-pre1** — all identical layout, all fail at the same offset. So the released MBINCompiler line has not been updated to match this game build (NMS **5.97**, telemetry build **170671**), or this build postdates the latest release. There is no released decompiler that parses these structs cleanly.

### Human action that would unblock
1. Wait for / obtain a `libMBIN` build that targets NMS 5.97 (monkeyman192/MBINCompiler), **or**
2. Hand-correct the drifted `libMBIN` C# struct definitions for the ~10 spawn-relevant classes and rebuild (labor-intensive, fragile), **or**
3. Accept best-effort raw extraction (done — see `2_mbin_analysis/raw_mine.py` + `docs/mbin_field_reference.md`): reliable for pre-first-list scalar fields and all embedded strings; numeric values past the first list are not safely field-mapped.

### Impact on the project
- The current predictor is unblocked: executable tracing plus read-only runtime
  extraction recovered its solar probabilities, geometry values, ship
  weightings, pool size, model IDs, roles/classes, and scene resources.
- Clean static decoding is still useful for future targets such as
  inventory/class-grade tables, crash-site data, and supercharged slots.
- Runtime fixtures are version-specific and currently target NMS 5.97.
