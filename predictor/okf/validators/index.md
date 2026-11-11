# Validator

The six `5_validation/*.py` suites. Run all six before and after any change
to `4_seed_engine/`:

```
python -B 5_validation/validate_galaxy.py
python -B 5_validation/validate_ships.py
python -B 5_validation/validate_crash_sites.py
python -B 5_validation/validate_ship_appearance.py
python -B 5_validation/validate_first_wave.py
python -B 5_validation/validate_expert_boundaries.py
```

* [validate_galaxy](validate_galaxy.md) — address -> system/planet seed cascade.
* [validate_ships](validate_ships.md) — civilian ship pool primitives.
* [validate_crash_sites](validate_crash_sites.md) — the largest suite; crash-site seeds, sector transform, mSeed enumeration.
* [validate_ship_appearance](validate_ship_appearance.md) — appearance building blocks (not yet full seed->appearance parity).
* [validate_first_wave](validate_first_wave.md) — first-wave manager-seed math and support boundaries.
* [validate_expert_boundaries](validate_expert_boundaries.md) — endpoints around unfinished tracks stay labelled as such.
