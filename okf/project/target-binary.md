---
type: Target Binary
title: NMS.exe under analysis
description: The pinned No Man's Sky executable this project analyzes, and how it relates to the 5.97 build the recovered knowledge was derived from.
resource: ../../work/bin/NMS.exe
tags: [binary, version]
status: stable
generated:
  by: claude-code/claude-opus-5-5
  at: 2026-11-10T22:50:00-07:00
sources:
  - id: steam
    resource: ~/.local/share/Steam/steamapps/appmanifest_275850.acf
    title: Steam app manifest (scope descriptor, local machine)
  - id: old-ghidra-log
    resource: ~/.config/ghidra/ghidra_12.1.2_PUBLIC/application.log
    title: Old Ghidra log naming the 5.97 binary hash
---

# Current game build (pinned and analyzed 2026-11-11)

| Field | Value |
|---|---|
| Path (pinned copy) | `/var/home/admin/nms-re-work/bin-26540391/NMS.exe` |
| Size | 89,540,680 bytes |
| MD5 | `02a844201976f3cd08c582312433f3bf` |
| SHA-256 | `092236962ee050e419424699b5c343a0173f7773d5ad0866b7ec366d334c07d4` |
| Game file date | 2026-11-11 |
| Steam buildid | 26540391 |
| Ghidra project | `/var/home/admin/nms-re-work/ghidra-26540391/NMS.gpr` (program `NMS.exe`), analyzed 2026-11-11: 2577 s, peak 7.9 GB + 2 GB zram swap, `-max-cpu 3` |

All paks were rewritten the same day. The building table and the 8 ship descriptor trees are byte-identical to build 26386568 (checked by locating each old extract in the new Precache stream).

# Analyzed target, build 26386568 (pinned 2026-11-10)

| Field | Value |
|---|---|
| Path (pinned copy) | `work/bin/NMS.exe` → `/var/home/admin/nms-re-work/bin/NMS.exe` |
| Size | 89,535,560 bytes |
| MD5 | `99d4e94c291ced4dca269b8884572870` |
| SHA-256 | `a77fc29877789c3da9181afeb5941b9b85a27d3df24919a24403cf8e194c6109` |
| Game file date | 2026-11-08 |
| Steam buildid | 26386568 [^steam] |
| Superseded by | build 26540391 (2026-11-11); all `FUN_` addresses here apply to 26386568 only |
| Ghidra project | `work/ghidra/NMS.gpr` (program `NMS.exe`) |

The game version number is not yet recorded. Read it from the main menu or the binary's version strings and add it here.

# Previous target: NMS 5.97 (telemetry build 170671)

All recovered knowledge refers to this build. NMS.exe MD5 `c3d5eb22584837fbe42d278f01742e95` [^old-ghidra-log], about 82 MB, image base `0x140000000`. MSVC RTTI was intact, so class names are recoverable. The new binary probably keeps RTTI too.

# Consequences

- Every `FUN_14xxxxxxx`, `DAT_14xxxxxxx`, vtable address and struct offset in recovered notes is **stale** until re-located ([relocate-5-97-functions](/playbooks/relocate-5-97-functions.md)).
- Algorithms, magic constants, class names and MBIN field names usually survive updates. Treat them as strong hints, not facts.
- When the game updates again, pin the new binary in a new folder and re-analyze; never overwrite an analyzed binary.

[^steam]: Steam app manifest on this machine.
[^old-ghidra-log]: Old Ghidra application log recorded `NMS.exe?MD5=c3d5eb22584837fbe42d278f01742e95`.
