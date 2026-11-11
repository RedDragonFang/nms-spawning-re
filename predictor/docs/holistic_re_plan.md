# Holistic Reverse-Engineering Plan

This is the strategic checkpoint for the No Man's Sky spawning project. It
answers three questions:

1. Are we on track to port the algorithms offline?
2. Where did we lose track or overclaim?
3. What tools, web knowledge, and verification work should Qwen use next?

## Current Answer

We are partially on track. The core address -> system -> planet -> ship-pool path
is in good shape. Crash sites are now countable for the captured fixture system
and filterable through an offline known-site catalog. But the project is not yet
complete for arbitrary offline spawning because the hardest remaining work is not
more UI or more one-off captures. It is complete binary coverage, searchable
decompiler evidence, and stronger validators for the parts still living in native
terrain/scene/scheduler code.

## What Is Actually Solid

- Address packing/glyphs and system seeds.
- System attribute draw order, backed by fixture validation.
- Planet/moon layout and planet seeds.
- Runtime-captured NMS 5.97 solar globals and AI ship model tables.
- Civilian ship pool seed/class/model-resource path.
- Crash-site region-building counts for captured planet attributes.
- Offline placed-crash catalog filtering by base model for the captured system.
- First-wave boundary: known manager seed relation, unsupported arrival order.

## Where We Lost Track

### 1. Static MBIN Decoding

We initially expected MBINCompiler/libMBIN to decode target tables cleanly. NMS
5.97 struct drift broke that assumption: released layouts read list headers where
the game data has inline floats. The workaround moved to runtime captures and raw
scans. That unblocked progress but left static table interpretation incomplete.

Needed reset:

- track newer libMBIN/MBINCompiler releases/issues;
- diff template layouts against runtime structs;
- keep "raw bytes", "runtime field", and "named MBIN field" separate.

### 2. Crash Sites

We blurred several concepts:

- generated building-row count;
- crash/distress/freighter subset count;
- placed-building seed;
- per-session planet base seed;
- shareable crash identity seed;
- generated coordinate vs captured/catalog coordinate.

The current API now separates generated counts from known crash rows, but the
full terrain-driven coordinate generator still remains.

Needed reset:

- finish sector enumeration and grouped offsets;
- validate per-site generated position against multiple observed crashes;
- keep `cGcPlanet+0x31a0` out of offline identity claims unless explicitly live.

### 3. Ship Appearance

The descriptor skeleton parser is useful, but it is not enough. Visible ship
parts are selected through scene-node/module layers. We have catalogs, not
validated seed -> module parity.

Needed reset:

- capture paired ship seed and selected ID vectors;
- reconstruct scene-node walk, aliases, filters, null choices, and exclusions;
- then add colors/decals/procedural textures.

### 4. First Wave

We found static relationships, but not a full scheduler model. Address-only
first-wave prediction remains unsupported.

Needed reset:

- define reset contexts;
- capture repeated event queues plus observed arrivals;
- trace exact setters for scheduler state and request seeds.

## What Remains To Verify

High priority:

- all native functions that write/read ship appearance seed and selected IDs;
- terrain sector enumeration and grouped building placement;
- crash-site type filtering and weighting;
- crash-site inventory, damage, class grade, and repair cost;
- first-wave request seed and scheduler float/state usage;
- NMS 5.97 MBIN struct drift for relevant tables.

Medium priority:

- broad in-game validation of full civilian ship rosters;
- readable part labels and user-facing appearance summaries;
- supercharged slot generation;
- settlement/POI generation if it shares region-building code needed for crash
  placement.

## How Qwen Can Succeed Where We Failed

### Build A Complete Searchable Corpus

Failure mode so far: important knowledge lives in scattered docs, local Ghidra
state, runtime captures, and Python ports. Qwen needs all of it queryable at
once.

Create:

- function index JSONL;
- xref graph JSONL;
- pseudocode corpus;
- string/constant reference tables;
- struct-offset ledger;
- algorithm-claim ledger;
- fixture-to-validator map.

### Use MCP Deliberately

MCP should expose:

- resources: files, pseudocode, fixtures, validators, function bundles;
- tools: xrefs, decompile, search, run validator, export bundle;
- prompts: repeatable workflows such as "validate this port against evidence".

Official MCP docs describe tools as model-invoked operations with schemas and
resources as application-provided context identified by URIs. That maps well to
reverse engineering if we keep permissions tight.

Recommended custom resources:

- `function://FUN_1414db6d0`
- `xref-to://0x146b44dd8`
- `struct://cGcPlanet`
- `fixture://planet_attrs_runtime`
- `validator://validate_crash_sites`
- `claim://crash.region_count`

Recommended custom tools:

- `ghidra_decompile(addr)`
- `ghidra_xrefs(addr)`
- `ghidra_export_bundle(addr)`
- `search_all(query, kind)`
- `run_validator(name)`
- `compare_port_to_pseudocode(port_symbol, function_addr)`
- `record_claim(claim_json)`

### Make Decompiler Output AI-Readable

Do not ask Qwen to reason over raw decompiler dumps alone. Convert functions into
bundles:

```json
{
  "addr": "0x1414db6d0",
  "name": "FUN_1414db6d0",
  "role_guess": "region building count / placement setup",
  "callers": [],
  "callees": [],
  "strings": [],
  "constants": [],
  "field_reads": [{"base": "cGcPlanet", "offset": "0x3238"}],
  "field_writes": [],
  "pseudocode": "...",
  "notes": []
}
```

Qwen can then search and compare across functions without losing the thread.

## Web Knowledge Sources

Use as hints:

- MCP official docs/specification and reference servers.
- Ghidra official docs and scripting examples.
- MBINCompiler/libMBIN releases and issues.
- NMS Modding Wiki and community MBIN layout notes.
- ReNMS references.
- No Man's Sky Coordinate Exchange for crash-site observations.
- reverse-engineering papers/writeups about LLM-assisted decompiler cleanup,
  including Ghidra MCP and readability metrics.

Do not treat community posts as algorithm proof. They are validation targets.

## Immediate Next Work Packages

### Package 1: Qwen Context Infrastructure

Deliverables:

- `data/re/qwen/function_index.jsonl`
- `data/re/qwen/pseudocode/`
- `data/re/qwen/xrefs.jsonl`
- `data/re/qwen/algorithm_claims.jsonl`
- MCP or script wrapper for function bundle export.

Exit criteria:

- Qwen can answer "where is offset +0x3238 read?" from the corpus.
- Qwen can list every caller/callee around crash placement and ship model
  selection.

### Package 2: Crash Coordinate Completion

Deliverables:

- complete terrain-sector enumeration port;
- grouped-building offset port;
- multi-site fixture with coordinates and ship model;
- validator that reproduces positions within an agreed tolerance.

Exit criteria:

- an arbitrary captured fixture system can produce crash/distress coordinates
  offline, not merely load captured positions.

### Package 3: Ship Appearance Parity

Deliverables:

- scene-node walk implementation;
- paired live seed -> selected module fixtures;
- readable raw module output;
- validator for fighter, dropship, scientific, shuttle, exotic if possible.

Exit criteria:

- seed -> raw visible module IDs matches live capture.

### Package 4: MBIN Drift Audit

Deliverables:

- table of target MBIN classes, released libMBIN layout, runtime layout, and
  drift;
- fixed local parser or explicit reason to remain runtime-capture-based.

Exit criteria:

- Qwen can say which tables are safe statically and which require runtime data.

## Research Notes From Web Pass

- MCP is an open standard for connecting AI applications to external systems,
  including data sources, tools, and workflows. For this project, MCP should be a
  structured context/tool layer, not a magic reasoning upgrade.
- MCP tools are model-controlled; official guidance recommends human visibility
  and confirmation for sensitive operations.
- MCP resources are well suited for exposing files, database-like schemas, and
  application-specific context through URIs and templates.
- The reference MCP server repository provides examples for filesystem, git,
  memory, fetch, and other servers, but the maintainers warn these are reference
  implementations, not production-ready security boundaries.
- The MCP ecosystem has documented security risks. A reverse-engineering MCP
  setup should be local, pinned, least-privilege, and heavily logged.
- Recent LLM-assisted reverse-engineering research points at a real issue we
  have felt: decompiler output may be functionally useful but unreadable.
  Readability work must preserve functional equivalence, ideally via validators
  and structural checks.

## North Star

The final result should be a readable offline reference implementation where
every user-facing prediction is labelled by evidence strength:

- validated;
- algorithm-ported but fixture-limited;
- catalog/capture-backed;
- hypothesis;
- unsupported.

That honesty is what lets the project keep moving without building on sand.
