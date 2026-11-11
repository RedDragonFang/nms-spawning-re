# Documentation Map

Start here:

- [Local Usage Guide](local_usage.md) — install, launch, browser interface,
  API examples, performance, and troubleshooting.
- [In-Game Validation Plan](in_game_validation_plan.md) — what is usable now
  and the planned save-watcher/validation companion.
- [First-wave Live Runbook](first_wave_live_runbook.md) — step-by-step read-only
  station-reload capture to decide whether the first wave is deterministic.
- [Prediction Scope](prediction_scope.md) — what can be checked by sight and
  what remains for ship appearance, crashed ships, and first-wave arrivals.
- [Finish Plan](finish_plan.md) — concrete remaining work, finish criteria,
  and recommended order.
- [Claude Handoff](claude_handoff.md) — implementation-ready continuation plan
  for the remaining prediction models.

Research references:

- [Research Log](research_log.md) — chronological work journal; earlier
  hypotheses may be superseded by later entries.
- [Algorithm Notes](algorithm_notes.md) — recovered formats and algorithms.
- [Ghidra Findings](ghidra_findings.md) — executable-level evidence.
- [MBIN Field Reference](mbin_field_reference.md) — schema and raw-mining
  reference.
- [Blockers](BLOCKERS.md) — unresolved tooling limitations and current impact.

Current practical status: manual browser lookup is usable locally for systems,
planets, and civilian ship pools. Ship visible-module prediction is mid-unlock:
descriptor selection and module catalogs exist, but live seed-to-visible-module
parity and colors remain future work. First-wave research has a new stable
address-derived seed result (`manager+0x68 = FMix02(packed UA)`), but exact
arrival order remains a scheduler/timer problem.
