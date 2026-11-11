# NMS Spawn Predictor

A local, read-only predictor for No Man's Sky 5.97 procedural systems and
civilian ship rosters.

Enter twelve portal glyphs or galactic coordinates in the browser interface.
The tool derives the system seed, system attributes, ordered planets/moons, and
the civilian ship seed/class/model pool used by the game.

## Quick start

```bash
cd /var/home/admin/Documents/nms-spawn-predictor
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./run_local.sh
```

Open <http://127.0.0.1:5000>.

Only Python and Flask are needed for normal use. NMS, Ghidra, Java, .NET, the
save decoder, and the runtime-memory extraction tools are not required.
The project-owned runtime subset is about 124 KB before the virtual environment.

See [Local Usage Guide](docs/local_usage.md) for inputs, interface details,
API examples, validation status, troubleshooting, and resource requirements.
See [Prediction Scope](docs/prediction_scope.md) for the distinction between
archetype-pool prediction and seed-specific visual or arrival prediction.

## Current accuracy

- Address → SolarSystem seed: validated 166/166.
- Address → exact saved planet slot/seed: validated 112/112.
- NMS 5.97 global values and model tables: captured from live game memory.
- Civilian ship seed/archetype pool: ported; seed-specific parts, colors, and
  arrival order are not yet shown in the UI.
- First-wave station research: manager `+0x68` is now known to be
  `FMix02(packed UniverseAddress)`, while exact order/timing is still blocked
  by session-jittered scheduler floats.
- Ship descriptor selection and visible-module catalogs are recovered, but live
  seed → visible-module parity and colors are still pending.
- Crash-site generated-building counts are validated for the captured NMS 5.97
  fixture system, and the offline placed-site catalog can be filtered by base
  ship model. Full generated coordinate enumeration, inventory/class grades,
  and supercharged slots are not yet predicted.

The tool never modifies No Man's Sky or its save files.

See [Finish Plan](docs/finish_plan.md) for the concrete remaining-work checklist.
