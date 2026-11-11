# Qwen Project Setup Guide

Purpose: prepare Qwen to independently reverse engineer No Man's Sky deterministic
spawning and procedural-generation algorithms, using this repository as evidence
and scaffolding but not as an authority.

This guide assumes:

- project root: `/var/home/admin/Documents/nms-spawn-predictor`
- game install: `/var/home/admin/Documents/No Man's Sky`
- target build: No Man's Sky 5.97, telemetry build 170671
- host has Ghidra project/imports and a Python virtualenv already present

## Operating Rule

Treat every current port as a hypothesis until it has one of:

- a binary/decompiler citation: function address, pseudocode line, xref, or data
  address;
- a runtime-memory capture with offsets and build number;
- an offline fixture and validator that reproduces the live result;
- an external source that agrees with the binary and is marked as external.

The repo has useful work. It also has mistakes, superseded hypotheses, and
live-only captures. Qwen's job is not to preserve our conclusions; it is to
produce a complete, readable, searchable, independently validated offline port.

## Baseline Commands

```bash
cd /var/home/admin/Documents/nms-spawn-predictor
.venv/bin/python -B 5_validation/validate_galaxy.py
.venv/bin/python -B 5_validation/validate_ships.py
.venv/bin/python -B 5_validation/validate_crash_sites.py
.venv/bin/python -B 5_validation/validate_expert_boundaries.py
```

Full sweep:

```bash
for f in 5_validation/validate_*.py; do
  echo "== $f =="
  .venv/bin/python -B "$f" || exit 1
done
```

Run local app:

```bash
./run_local.sh
```

Then open `http://127.0.0.1:5000`.

## Repository Map

- `1_extraction/`: HGPAK and MBIN extraction helpers.
- `2_mbin_analysis/`: raw and bespoke MBIN/table parsers.
- `3_exe_analysis/`: Ghidra/xref/decompiler automation and exported findings.
- `4_seed_engine/`: readable Python ports of currently understood algorithms.
- `5_validation/`: validators and regression gates.
- `6_ui/`: Flask backend and static UI.
- `data/`: extracted runtime data, fixtures, captures, catalogs.
- `docs/`: research log, handoffs, known blockers, scope/status.
- `tools/`: live read-only capture and scan tools.

Start reading in this order:

1. `docs/prediction_scope.md`
2. `docs/finish_plan.md`
3. `docs/handoff_chatgpt_finish.md`
4. `docs/gpt_handoff.md`
5. `docs/crash_site_generation.md`
6. `docs/ship_descriptor_selection.md`
7. `docs/first_wave_research.md`
8. `docs/BLOCKERS.md`
9. `4_seed_engine/*.py`
10. `5_validation/validate_*.py`

## Current Verified Islands

These are the strongest areas, but still re-check before building on them:

- UniverseAddress packing/glyph decoding.
- Address -> system seed.
- System attributes and planet layout seed draw order.
- NMS 5.97 solar globals and AI ship model table, captured from runtime memory.
- Civilian ship pool seed/class/model-resource path.
- Descriptor skeleton parser and visible-module catalog coverage.
- Crash-site generated-building counts for the captured fixture system.
- First-wave boundary: manager `+0x68 = FMix02(packed UniverseAddress)`, but
  first-wave order/timing is not ported.

## Known Weak Areas

- Static MBIN decompilation is blocked by NMS 5.97 struct drift in released
  libMBIN/MBINCompiler builds.
- Ship visible parts are scene-node/module selections, not fully captured by
  `*_proc.descriptor.mbin` skeletons.
- Ship colors, decals, procedural textures, inventory, slots, damage, and
  supercharged slots are not ported.
- Crash-site full coordinate enumeration is not complete; current offline site
  rows come from captured placed-building catalog fixtures.
- First-wave arrival order is context/runtime-scheduler dependent and should not
  be claimed address-only.

## Recommended MCP/Tooling Stack

MCP is useful here because Qwen needs external context and actions without
stuffing the whole project into its prompt. Official MCP docs describe it as an
open standard for connecting AI applications to files, databases, tools, and
workflows. The server features that matter most here are Resources and Tools:
Resources expose queryable context such as files or application-specific data,
while Tools let the model invoke external actions such as xref lookup, decompile,
or validation.

Install or build these MCP-style capabilities:

1. Filesystem/resource server
   - Expose only the project root, selected Ghidra exports, and read-only game
     metadata.
   - Provide resource templates for `function://{addr}`,
     `pseudocode://{addr}`, `xref://{addr}`, `fixture://{name}`,
     `validator://{name}`.

2. Git server
   - Read diffs and history.
   - Avoid write-capable Git tools unless explicitly approved.

3. Ghidra MCP or custom Ghidra bridge
   - Required tools:
     - `list_functions(pattern | addr_range)`
     - `decompile(addr)`
     - `xrefs_to(addr)`
     - `xrefs_from(addr)`
     - `data_refs(addr)`
     - `rename_symbol(addr, name, reason)`
     - `export_function_bundle(addr)`
   - Every returned function bundle should include address, current name,
     signature, callers, callees, decompiled C, referenced strings, referenced
     constants, and guessed struct offsets.

4. Search/index server
   - Index all pseudocode, disassembly text, strings, extracted MBIN text,
     runtime JSON fixtures, Python ports, docs, and validators.
   - Prefer ripgrep-like exact search plus semantic search.
   - Queries Qwen needs:
     - `constant:0x9DDFEA08EB382D69`
     - `offset:+0x31a0`
     - `string:DISTRESSSIGNAL`
     - `callers:FUN_1414db6d0`
     - `field writer cGcPlanet +0x3238`

5. Validator runner
   - Expose safe read-only/offline validators as tools.
   - Output must be structured: pass/fail, failing assertion, fixture name,
     expected, observed.

6. Runtime capture server, read-only and manually gated
   - Only when NMS is running and the user approves.
   - No writes to process memory or saves.
   - Tools should be narrow:
     - `read_building_defs`
     - `capture_planet_attrs`
     - `scan_placed_crashed_ships`
     - `probe_first_wave`
   - Do not expose arbitrary `/proc/<pid>/mem` reads to the model without a
     fixed allowlist.

7. External web/source server
   - Search official docs, GitHub, community coordinate databases, modding docs,
     MBINCompiler/libMBIN issues, ReNMS references, and reverse-engineering
     writeups.
   - Mark external information as advisory until reconciled with binary/runtime
     evidence.

## MCP Safety Rules

MCP tools are powerful and the ecosystem has known security risks. Configure
least privilege:

- no arbitrary shell tool;
- no unrestricted filesystem root;
- no automatic install from MCP registries;
- no write access to live saves or game install;
- no network-enabled tool without logging;
- no tool that can execute untrusted text as command arguments;
- user approval required for live process reads, Ghidra bulk decompilation, and
  any action that writes files.

For this project, MCP servers should be local, pinned by commit/version, and
configured by explicit paths. Do not let Qwen discover random community MCP
servers and install them automatically.

## Data Qwen Should Produce

Qwen should create machine-searchable artifacts, not just prose:

- `data/re/qwen/function_index.jsonl`
- `data/re/qwen/xrefs.jsonl`
- `data/re/qwen/struct_fields.jsonl`
- `data/re/qwen/constants.jsonl`
- `data/re/qwen/strings.jsonl`
- `data/re/qwen/algorithm_claims.jsonl`
- `data/re/qwen/open_questions.jsonl`
- `data/re/qwen/evidence/ADDR.md` per important function

Claim schema:

```json
{
  "claim_id": "crash.region_building_count.used_in_cluster",
  "status": "hypothesis|validated|rejected|superseded",
  "algorithm": "crash_sites",
  "binary_evidence": ["FUN_1414db6d0:line 53", "FUN_1414fae20:line 18"],
  "runtime_evidence": ["data/crash_sites/fixtures/cluster_membership_runtime.json"],
  "offline_validator": "5_validation/validate_crash_sites.py",
  "current_port": "4_seed_engine/crash_sites.py#region_building_count",
  "uncertainty": "..."
}
```

## Readability Target

The final offline port should read like a hand-written reference
implementation, not a decompiler dump:

- name functions by game concept and address in comments;
- use dataclasses for native structs;
- isolate PRNG and hash primitives;
- keep every port beside a validator and fixture;
- include binary evidence in docstrings or nearby comments;
- split algorithms into small, searchable units;
- keep decompiler artifacts in `data/re/` instead of embedding walls of C in
  Python source;
- preserve original offsets and constants in names or comments.

## Success Definition

The project is on track when each feature has:

1. a binary-evidence bundle;
2. a readable Python port;
3. deterministic offline fixtures;
4. live or save-derived validation;
5. API/UI labels that do not overclaim;
6. a documented remaining-uncertainty list.

It is not enough to "seem right" from one capture. Qwen should prefer a smaller
validated feature over a larger plausible story.

## Web Knowledge To Consult

Primary:

- MCP official docs and specification: `https://modelcontextprotocol.io/`
- MCP reference servers: `https://github.com/modelcontextprotocol/servers`
- Ghidra official project: `https://github.com/NationalSecurityAgency/ghidra`
- Ghidra docs/classes: linked from the official project
- MBINCompiler/libMBIN repository and issues
- ReNMS references already vendored under `3_exe_analysis/renms_reference`

Secondary/advisory:

- NMS Modding Wiki
- No Man's Sky Coordinate Exchange/community observations
- reverse-engineering blog posts about Ghidra automation, MCP, and decompiler
  readability

External sources are hints, not proof. The binary and validators win.
