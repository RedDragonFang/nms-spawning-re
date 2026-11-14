"""Planet biome, subtype and class from the address (FUN_141682bf0, build 26540391).

Runs on the system generator's RNG straight after the body layout
(system_rng.body_layout(return_rng=True)). Per base body, in order:

  class = Initial (1) for the start planet (index galaxy insertion_limit - 1)
          when the system mode is 1 or 3, else 0 (2 when mode is 3)
  biome = weighted pick: start planet  -> ValidStartPlanetBiome list
                         purple moon   -> ValidPurpleMoonBiome list
                         giant (size 4)-> ValidGiantPlanetBiome list
                         otherwise     -> all 17 BiomeProbability of the star colour
          (1 shuffle; GasGiant forced for body 0 in gas-giant systems)
  subtype = weighted pick from biomefilenames[biome] (1 shuffle; PurpleSystemWeight
          for purple stars; subtype 24 excluded for start planets), then the
          biomefilenamesarchive list can force/replace subtype 24 (no RNG advance)
  re-roll the body while it repeats the previous biome (unless the star has
          fewer than 2 possible biomes) or a must-live planet came out Dead,
          Weird, Waterworld or GasGiant.
Then Dead -> Weird (chance ConvertDeadToWeird) on an RNG seeded scrambled(UA),
and the additional (Prime) bodies on a local RNG branch with PrimeBiomeProbability.

Verified against live planet records (solar+0x21b0/+0x21b4/+0x21b8 and the
cGcPlanetGenerationInputData block) for two systems.
"""
import biome_tables as bt
import galaxy
import ships
import system_rng

f32 = ships._f32
_K = 0x5A76F899
_N = 2.3283064370807974e-10


def _u(r):
    r._shuffle()
    return r.s0 * _N


class _Local:
    """Two-word MWC state copy (the decompile's uVar62/uVar51 locals)."""

    def __init__(self, s0, s1):
        self.s0, self.s1 = s0, s1

    def shuffle(self):
        w = self.s0 * _K + self.s1
        self.s0, self.s1 = w & 0xFFFFFFFF, (w >> 32) & 0xFFFFFFFF
        return self.s0

    def u(self):
        return self.shuffle() * _N


def _pick_list(x, lst, w, default):
    cum = 0.0
    for b in lst:
        if not (x < cum or cum + w[b] < x):
            return b
        cum = f32(cum + w[b])
    return default


def _subtype_pick(x_unit, opts, weight):
    tot = f32(sum(weight(o) for o in opts))
    x = f32(x_unit * tot)
    i = 0
    for o in opts:
        if x < weight(o):
            break
        i += 1
        x = f32(x - weight(o))
    return opts[min(i, len(opts) - 1)]["subtype"]


def _archive(subtype, biome, s0, s1, archive, star):
    """biomefilenamesarchive pass; s0/s1 = state before the subtype draw (copy only)."""
    if star == 4:
        return subtype
    opts = archive["files"][biome]
    if not opts:
        return subtype
    c = _Local(s0, s1)
    tot = f32(sum(o["weight"] for o in opts))
    x = f32(c.u() * tot)
    i = 0
    for o in opts:
        if not (o["weight"] <= x):
            break
        i += 1
        x = f32(x - o["weight"])
    if opts[min(i, len(opts) - 1)]["subtype"] == 24:
        return 24
    if subtype == 24:
        w = lambda o: 0.0 if o["subtype"] == 24 else o["weight"]
        return _subtype_pick(c.u(), opts, w)
    return subtype


def planet_biomes(packed_ua, mode=1, f0=4, gas_giant=None):
    """[{index, biome, biome_name, subtype, class}] for every body (base + additional).

    gas_giant: system flag +0x755 (key attribute +0x2d), forcing GasGiant on body 0;
    from the address when None."""
    attrs = galaxy.system_key_attributes(packed_ua)
    if gas_giant is None:
        gas_giant = attrs["gas_giant"]
    bodies, r = system_rng.body_layout(packed_ua, return_rng=True)
    star = attrs["star_type"]
    S = bt.star_lists()
    e = S["star"][star]
    if f0 == 3 and star == 0:
        e = S["lush_yellow"]
    if f0 == 1 and star == 0:
        e = S["abandoned_yellow"]
    FL = bt.file_list()
    AR = bt.file_list("biomefilenamesarchive")
    base = [b for b in bodies if b["base"]]
    extra = [b for b in bodies if not b["base"]]
    start = attrs["insertion_limit"] - 1
    zero = sum(1 for v in e[:17] if v == 0.0)
    out = []
    ec = 0
    while ec < len(base):
        typ = base[ec]["type"]
        cls = 1 if (mode in (1, 3) and ec == start) else (2 if mode == 3 else 0)
        b37 = False
        if f0 == 3 and cls == 1:
            b37, bio = True, 0
        elif cls == 1:
            tot = f32(sum(e[b] for b in FL["start"]))
            bio = _pick_list(f32(_u(r) * tot), FL["start"], e, 4)
        elif star == 4 and typ == 3:
            tot = f32(sum(e[i] for i in range(len(FL["purple_moon"]))))
            bio = _pick_list(f32(_u(r) * tot), FL["purple_moon"], e, 6)
        else:
            u = _u(r)
            if typ == 4:
                tot = f32(sum(e[i] for i in range(len(FL["giant"]))))
                bio = _pick_list(f32(tot * u), FL["giant"], e, 6)
            else:
                tot = f32(sum(e[:17]))
                x = f32(tot * u)
                cum, bio = 0.0, 0
                for i in range(17):
                    if cum <= x <= f32(cum + e[i]):
                        bio = i
                        break
                    cum = f32(cum + e[i])
        if gas_giant and ec == 0:
            bio = 15
        excl = cls == 1 and f0 == 4
        s0, s1 = r.s0, r.s1
        opts = FL["files"][bio]
        if opts:
            w = lambda o: 0.0 if (o["subtype"] == 24 and excl) else (
                o["purple_weight"] if star == 4 else o["weight"])
            st = _subtype_pick(_u(r), opts, w)
        else:
            st = 1
        st = _archive(st, bio, s0, s1, AR, star)
        b64 = ec == 0 or bio != out[-1]["biome"] or 17 - zero < 2
        b38 = False
        if cls == 1:
            b38 = bio not in (6, 7, 15)
            if len(FL["start"]) == 1:
                b64 = True
        elif len(base) == 1 and not gas_giant:
            b38 = True
        if (b37 or ec == 0 or b64) and (not b38 or bio not in (6, 7, 14, 15)):
            out.append({"index": base[ec]["index"], "biome": bio, "subtype": st, "class": cls})
            ec += 1

    # Dead -> Weird on an RNG seeded from the address (not the generator RNG).
    if star != 4:
        dw = system_rng._scrambled(packed_ua)
        for p in out:
            if p["biome"] == 6:
                if _u(dw) < S["dead_to_weird"]:
                    p["biome"] = 7
                    p["converted_dead"] = True
                    weird = FL["files"][7]
                    dw._shuffle()
                    p["subtype"] = weird[(len(weird) * dw.s0) >> 32]["subtype"]

    # Additional (Prime) bodies: local branch of the generator RNG.
    loc = _Local(r.s0, r.s1)
    for _ in range(loc.shuffle() % 11 + 3):
        loc.shuffle()
    ep = e[17:34]
    for b in extra:
        cls = 2 if mode == 3 else 0
        if star == 4 and b["type"] == 3:
            lst, x = FL["purple_moon"], f32(loc.u() * f32(sum(ep[i] for i in range(len(FL["purple_moon"])))))
        elif b["type"] == 4:
            lst, x = FL["giant"], f32(loc.u() * f32(sum(ep[i] for i in range(len(FL["giant"])))))
        else:
            lst, x = list(range(17)), f32(loc.u() * f32(sum(ep)))
        bio = 0
        for c in lst:
            if x < ep[c]:
                bio = c
                break
            x = f32(x - ep[c])
        else:
            bio = 0
        if gas_giant and b["index"] == 0:
            bio = 15
        s0, s1 = loc.s0, loc.s1
        opts = FL["files"][bio]
        if opts:
            st = _subtype_pick(loc.u(), opts, lambda o: o["purple_weight"] if star == 4 else o["weight"])
        else:
            st = 1
        st = _archive(st, bio, s0, s1, AR, star)
        out.append({"index": b["index"], "biome": bio, "subtype": st, "class": cls, "prime": True})
    for p in out:
        p["biome_name"] = bt.BIOMES[p["biome"]]
    return out
