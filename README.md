# NMS Spawning Reverse Engineering

Research into how No Man's Sky generates planets, ships, crashed ships and other spawns, with the goal of predicting them offline from a galactic address.

- `okf/` — knowledge base in [Open Knowledge Format v0.2](https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md). Start at `okf/index.md`.
- `predictor/` — the working predictor engine (`4_seed_engine/`), validators (`5_validation/`) and web app (`6_ui/`), rebuilt from the original project's layout.
- `recovered/` — read-only archive of files reconstructed from old session logs (see `okf/project/recovery-2026-11-10.md`).
- `tools/` — recovery and OKF-check helpers.

## Run

```bash
uv venv -p python3.14 .venv && uv pip install -p .venv/bin/python -r predictor/requirements.txt lz4 pyyaml
.venv/bin/python predictor/1_extraction/extract_ship_descriptors.py   # once; reads the installed game
predictor/run_local.sh                           # web app on http://127.0.0.1:5000
cd predictor
../.venv/bin/python 5_validation/validate_galaxy.py   # needs data/known_spawns from your save
```

Ground truth comes from your own save (`5_validation/hg_save.py` → `deobfuscate.py` → `extract_ground_truth.py`) and stays local. Pak extraction (`1_extraction/`) needs Python 3.14 for `compression.zstd`. Web app usage: `predictor/docs/local_usage.md`.
- `work/` — local only (Ghidra project, pinned game binary); not committed.

Analysis uses [rea](https://github.com/morluto/rea) with Ghidra, memory-capped for a 16 GB machine. See `CLAUDE.md`.

No game files, binaries or decompiler output are included in this repository.
