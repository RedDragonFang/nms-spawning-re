#!/usr/bin/env python3
"""Parser for NMS 5.97 baked procedural ship descriptor trees.

Reads the header-less, baked `TkModelDescriptorList` bodies extracted from
NMSARC.Precache.pak (see 1_extraction/extract_ship_descriptors.py) into a
recursive group/option tree. libMBIN cannot decode these (the precache body is a
flattened/baked form, not a standard serialized MBIN body), so this is a bespoke
reader keyed to the layout recovered in docs/ship_descriptor_selection.md.

Recovered baked layout (little-endian, offsets relative to the field):

  MBIN list field (16 B):  i64 rel_offset | i32 count | u32 marker(0xAAAAAA01)
       data is at (field_position + rel_offset).

  TkResourceDescriptorList "group" (0x20 B):
       +0x00  Descriptors list  -> TkResourceDescriptorData[count] (0xC8 each)
       +0x10  TypeId  (NMSString 0x10)   e.g. _TRUNK_, _BRANCH_, _LEAF_, _ACC_

  TkResourceDescriptorData "option" (0xC8 B):
       +0x00  Id  (NMSString 0x20)
       +0x20  Children list     -> node wrappers (0x20 each)
       +0x30  ReferencePaths    -> NMSString 0x10 entries
       +0x40  Chance (float, unused by selection)
       +0x44  Name (NMSString 0x80)

  node wrapper (0x20 B, what Children entries point at):
       +0x00  secondary list + float (marker 0xEEEEEE01)  -- ignored
       +0x10  list  -> the child TkResourceDescriptorList group(s)

Rarity is read from the option Name suffix (matches exe FUN_142b1dbb0):
  xNEVER -> weight 0, xRARE -> 1, xWEIRD -> 20, otherwise NORMAL -> 20.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

# Discrete part-descriptor group types used by the standard ship families
# (fighter/dropship/scientific/shuttle/s-class). The living (bioship), solar
# (sailship) and sentinel (sentinelship) families are parameter/geometry driven
# and carry essentially no descriptor-ID groups, so they parse to empty trees.
GROUP_TYPES = ("_TRUNK_", "_BRANCH_", "_LEAF_", "_ACC_", "_DECAL_")
OPTION_STRIDE = 0xC8
GROUP_STRIDE = 0x20
NODE_STRIDE = 0x20

# rarity -> selection weight, recovered from FUN_142b20c10 / FUN_142b1dbb0
RARITY_WEIGHT = {"NORMAL": 20, "RARE": 1, "WEIRD": 20, "NEVER": 0}


def classify_rarity(name: str) -> str:
    if "xNEVER" in name:
        return "NEVER"
    if "xRARE" in name:
        return "RARE"
    if "xWEIRD" in name:
        return "WEIRD"
    return "NORMAL"


@dataclass
class Option:
    id: str
    name: str
    chance: float
    rarity: str
    weight: int
    children: list["Group"] = field(default_factory=list)
    refs: list[str] = field(default_factory=list)

    def to_dict(self):
        d = {"id": self.id, "rarity": self.rarity, "weight": self.weight}
        if self.refs:
            d["refs"] = self.refs
        if self.children:
            d["children"] = [g.to_dict() for g in self.children]
        return d


@dataclass
class Group:
    type: str
    options: list[Option] = field(default_factory=list)

    def to_dict(self):
        return {"type": self.type, "options": [o.to_dict() for o in self.options]}


class DescriptorParser:
    def __init__(self, data: bytes):
        self.d = data
        self.n = len(data)
        self._group_cache: dict[int, Group] = {}

    # --- primitive readers -------------------------------------------------
    def _ok(self, p, size=16):
        return 0 <= p and p + size <= self.n

    def _cstr(self, p, maxlen):
        if not self._ok(p, 1):
            return ""
        end = self.d.find(b"\0", p, p + maxlen)
        raw = self.d[p:end] if end >= 0 else self.d[p:p + maxlen]
        return raw.decode("latin1", "replace")

    def _list(self, p):
        """Return (count, data_ptr) for a 16-byte MBIN list field, or (0, None)."""
        if not self._ok(p):
            return 0, None
        off = struct.unpack_from("<q", self.d, p)[0]
        cnt = struct.unpack_from("<i", self.d, p + 8)[0]
        if off == 0 or not (0 <= cnt < 4096):
            return 0, None
        dp = p + off
        return (cnt, dp) if self._ok(dp, 1) else (0, None)

    # --- structural parsers ------------------------------------------------
    def _is_group_type(self, s: str) -> bool:
        return (s in GROUP_TYPES) or (s.startswith("_") and s.endswith("_") and len(s) >= 3)

    def parse_option(self, p, _depth=0):
        if not self._ok(p, OPTION_STRIDE):
            return None
        name = self._cstr(p + 0x44, 0x80)
        rarity = classify_rarity(name)
        opt = Option(
            id=self._cstr(p, 0x20),
            name=name,
            chance=round(struct.unpack_from("<f", self.d, p + 0x40)[0], 4),
            rarity=rarity,
            weight=RARITY_WEIGHT[rarity],
        )
        # ReferencePaths
        rcnt, rdp = self._list(p + 0x30)
        for i in range(rcnt):
            ref = self._cstr(rdp + i * 0x10, 0x10)
            if ref:
                opt.refs.append(ref)
        # Children -> node wrappers -> groups
        if _depth < 32:
            ccnt, cdp = self._list(p + 0x20)
            for i in range(ccnt):
                for g in self._node_groups(cdp + i * NODE_STRIDE, _depth + 1):
                    opt.children.append(g)
        return opt

    def _node_groups(self, node_ptr, depth):
        """A Children entry is a 0x20 wrapper; its real group-list is at +0x10."""
        cnt, dp = self._list(node_ptr + 0x10)
        out = []
        for i in range(cnt):
            gp = dp + i * GROUP_STRIDE
            if self._is_group_type(self._cstr(gp + 0x10, 0x10)):
                out.append(self.parse_group(gp, depth))
        return out

    def parse_group(self, p, _depth=0):
        if p in self._group_cache:
            return self._group_cache[p]
        g = Group(type=self._cstr(p + 0x10, 0x10))
        self._group_cache[p] = g
        cnt, dp = self._list(p)
        for i in range(cnt):
            opt = self.parse_option(dp + i * OPTION_STRIDE, _depth)
            if opt is not None:
                g.options.append(opt)
        return g

    # --- root discovery ----------------------------------------------------
    def scan_groups(self):
        groups = {}
        for p in range(0, self.n - GROUP_STRIDE, 4):
            if self._is_group_type(self._cstr(p + 0x10, 0x10)):
                cnt, dp = self._list(p)
                if dp and 0 < cnt < 500:
                    groups[p] = self._cstr(p + 0x10, 0x10)
        return groups

    def find_roots(self):
        """Top-level groups = those never referenced as another option's child."""
        groups = self.scan_groups()
        referenced = set()
        for gp in groups:
            cnt, dp = self._list(gp)
            for i in range(cnt):
                op = dp + i * OPTION_STRIDE
                if not self._ok(op, OPTION_STRIDE):
                    continue
                ccnt, cdp = self._list(op + 0x20)
                for j in range(ccnt):
                    ncnt, ndp = self._list(cdp + j * NODE_STRIDE + 0x10)
                    for k in range(ncnt):
                        t = ndp + k * GROUP_STRIDE
                        if t in groups:
                            referenced.add(t)
        return [p for p in sorted(groups) if p not in referenced]

    def parse(self):
        """Parse the whole file into a forest of root groups (TRUNK first)."""
        roots = self.find_roots()
        self._group_cache.clear()
        forest = [self.parse_group(p) for p in roots]
        forest.sort(key=lambda g: g.type != "_TRUNK_")
        return forest


def parse_file(path) -> list[Group]:
    return DescriptorParser(Path(path).read_bytes()).parse()


def select(forest, seed, _rng_factory=None):
    """Walk the descriptor forest with `seed`, returning the chosen option ids.

    Ports FUN_142b1d130 + FUN_142b20c10 (docs/ship_descriptor_selection.md):
    per group sum rarity weights, roll = (rng_step_u32 * total) >> 32, pick the
    cumulative bucket; recurse into the chosen option's children with a fresh
    FMix02-derived sub-seed.

    Confidence: algorithm-ported, validation pending. The mapping from a ship
    appearance seed to the top-level walk seed (CacheShips side) and the true
    file root are not yet pinned, so absolute id output is not claimed correct;
    determinism and seed-sensitivity are.
    """
    from prng import cTkPersonalRNG, cTkSeed

    def seeded_rng(s):
        # FUN_142b1d130 seed-init scramble: s0 = lo or 1; s1 = rotl16(lo)^hi^lo
        lo = s & 0xFFFFFFFF
        hi = (s >> 32) & 0xFFFFFFFF
        rng = cTkPersonalRNG()
        rng.s0 = lo or 1
        rng.s1 = (((lo << 16) | (lo >> 16)) ^ hi ^ lo) & 0xFFFFFFFF
        return rng

    chosen = []

    def pick(group, rng):
        opts = [o for o in group.options if o.weight > 0]
        total = sum(o.weight for o in opts)
        if total == 0:
            return None
        roll = (rng._shuffle() * total) >> 32
        acc = 0
        for o in opts:
            if acc <= roll < acc + o.weight:
                return o
            acc += o.weight
        return opts[-1]

    def walk(groups, rng):
        for g in groups:
            o = pick(g, rng)
            if o is None:
                continue
            chosen.append({"group": g.type, "id": o.id})
            for child in o.children:
                walk([child], seeded_rng(rng.gen_seed().value))

    walk(forest, seeded_rng(seed))
    return chosen


def flat_inventory(forest):
    """All distinct (group_type, option_id, rarity) seen anywhere in the forest."""
    seen, out = set(), []

    def walk(groups):
        for g in groups:
            for o in g.options:
                key = (g.type, o.id)
                if key not in seen:
                    seen.add(key)
                    out.append({"group": g.type, "id": o.id, "rarity": o.rarity})
                walk(o.children)
    walk(forest)
    return out


if __name__ == "__main__":
    import json
    import sys

    raw = sys.argv[1] if len(sys.argv) > 1 else (
        "data/ship_descriptors/raw/"
        "models__common__spacecraft__fighters__fighter_proc.descriptor.mbin"
    )
    forest = parse_file(raw)
    inv = flat_inventory(forest)
    print(f"roots: {len(forest)}  distinct options: {len(inv)}")
    print(json.dumps([g.to_dict() for g in forest], indent=1)[:2000])
