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
    # Order matches FUN_142dde500 (build 26540391): xRARE, then xNEVER, then xWEIRD.
    if "xRARE" in name:
        return "RARE"
    if "xNEVER" in name:
        return "NEVER"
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
    # One entry per Children element; the game walks each with its own sub-seed.
    child_lists: list[list["Group"]] = field(default_factory=list)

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
            # Each entry is a baked VariableSizeString {i64 rel offset, i32 len}.
            slen, sp = self._list(rdp + i * 0x10)
            ref = self._cstr(sp, min(slen, 0x200)) if sp is not None else ""
            if ref:
                opt.refs.append(ref)
        # Children -> node wrappers -> groups
        if _depth < 32:
            ccnt, cdp = self._list(p + 0x20)
            for i in range(ccnt):
                groups = self._node_groups(cdp + i * NODE_STRIDE, _depth + 1)
                opt.child_lists.append(groups)
                opt.children.extend(groups)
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

    def parse_root(self):
        """Root groups from the MBIN root list (field at 0x20, after the header).

        This is the TkModelDescriptorList the game walks, in file order. Falls
        back to the find_roots heuristic when the root field is not a list.
        """
        cnt, dp = self._list(0x20)
        if not cnt:
            return self.parse()
        self._group_cache.clear()
        return [self.parse_group(dp + i * GROUP_STRIDE) for i in range(cnt)]

    def parse(self):
        """Parse the whole file into a forest of root groups (TRUNK first)."""
        roots = self.find_roots()
        self._group_cache.clear()
        forest = [self.parse_group(p) for p in roots]
        forest.sort(key=lambda g: g.type != "_TRUNK_")
        return forest


def parse_root_file(path) -> list[Group]:
    """Root groups of a descriptor file, in the order the game walks them."""
    return DescriptorParser(Path(path).read_bytes()).parse_root()


def parse_file(path) -> list[Group]:
    return DescriptorParser(Path(path).read_bytes()).parse()


class DescriptorLibrary:
    """Loads descriptor trees for ReferencePaths, like FUN_142dde6f0.

    A referenced `X.SCENE.MBIN` maps to `X.DESCRIPTOR.MBIN`; most referenced
    scenes have none (None). Reads the pre-extracted spacecraft descriptors in
    data/ship_descriptors/descriptors/ (all of models/common/spacecraft, so a
    missing file means the game has none), else NMSARC.Precache.pak (Python 3.14).
    """

    LOCAL_DIR = Path(__file__).resolve().parents[1] / "data" / "ship_descriptors" / "descriptors"

    def __init__(self, pak=None, local_dir=None):
        self._pak = pak
        self._names = None
        self._cache: dict[str, list[Group] | None] = {}
        self._dir = Path(local_dir) if local_dir else self.LOCAL_DIR

    def _open(self):
        if self._pak is None:
            import sys
            sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "1_extraction"))
            from extract_ship_descriptors import PRECACHE
            from hgpak import HGPAK
            self._pak = HGPAK(PRECACHE)
        if self._names is None:
            self._names = {n.lower(): n for n in self._pak.list_files()}

    def load(self, scene_path: str) -> list[Group] | None:
        key = scene_path.lower().replace(".scene.", ".descriptor.")
        if key not in self._cache and self._pak is None and self._dir.is_dir():
            f = self._dir / key.replace("/", "__")
            self._cache[key] = DescriptorParser(f.read_bytes()).parse_root() if f.exists() else None
        if key not in self._cache:
            self._open()
            name = self._names.get(key)
            self._cache[key] = (
                DescriptorParser(self._pak.read(name)).parse_root() if name else None
            )
        return self._cache[key]


def normalize_part_id(part_id: str) -> str:
    """FUN_142ddd8f0 id normalisation: strip a trailing 'LOD<digit>' and upper-case."""

    i = part_id.find("LOD")
    if i < 0 or len(part_id) - i != 4 or not part_id[i + 3].isdigit():
        return part_id
    return part_id[:i][:31].upper()


def _all_never(groups) -> bool:
    """FUN_142ddc0c0: true only if every option of every (non-empty) group is NEVER."""

    if not groups:
        return False
    for g in groups:
        if not g.options:
            return False
        if any(o.rarity != "NEVER" for o in g.options):
            return False
    return True


def select(forest, seed, library=None, *, forced="", exclude=(), tags=()):
    """Walk a descriptor tree for a 64-bit seed; returns chosen part ids in order.

    Port of build 26540391 FUN_142ddd8f0 (walk) + FUN_142de15e0 (group pick),
    called via FUN_142dddec0:
    - one cTkPersonalRNG per descriptor, scramble-seeded from the seed;
    - per group: skip if any option is already selected; weights NORMAL/WEIRD 20,
      RARE 1, NEVER 0; `forced` substring matches win (1 match: no draw, more:
      one uniform draw); otherwise one draw, roll = (s0 * total) >> 32;
    - chosen id is LOD-normalised and appended once;
    - each Children element: skipped if all-NEVER, else walked with a GenSeed
      sub-seed (a `_PLAYER_` group passes its own seed instead, without a draw);
    - each ReferencePath: a GenSeed sub-seed is drawn unless its descriptor
      loads and is all-NEVER; loaded descriptors are walked with no forced or
      exclude lists. Without a `library`, references are skipped entirely
      (RNG still advanced), which is correct only when none have descriptors.
    `tags` (FUN_142de38b0 suffix filter) is not ported; only empty is supported.
    Validation against a live ship is pending.
    """
    from prng import cTkPersonalRNG

    if tags:
        raise NotImplementedError("descriptor tag filter (FUN_142de38b0) not ported")

    def seeded_rng(s):
        rng = cTkPersonalRNG()
        rng.reseed_scrambled(s)
        return rng

    chosen: list[str] = []

    def pick(group, rng, forced_, exclude_):
        def ok(o):
            return not any(e and e in o.id for e in exclude_)

        total = sum(RARITY_WEIGHT.get(o.rarity, 0) for o in group.options if ok(o))
        if total == 0:
            return None
        if any(o.id in chosen for o in group.options):
            return None
        cands = [o for o in group.options if forced_ and ok(o) and forced_ in o.id]
        if len(cands) == 1:
            return cands[0]
        if cands:
            return cands[(len(cands) * rng._shuffle()) >> 32]
        roll = (rng._shuffle() * total) >> 32
        acc = 0
        for o in group.options:
            if not ok(o):
                continue
            w = RARITY_WEIGHT.get(o.rarity, 0)
            if acc <= roll < acc + w:
                return o
            acc += w
        return None

    def walk(groups, s, forced_, exclude_):
        rng = seeded_rng(s)
        for g in groups:
            o = pick(g, rng, forced_, exclude_)
            if o is None:
                continue
            nid = normalize_part_id(o.id)
            if nid not in chosen:
                chosen.append(nid)
            for child in o.child_lists:
                if not child or _all_never(child):
                    continue
                if g.type == "_PLAYER_":
                    walk(child, s, forced_, exclude_)
                else:
                    walk(child, rng.gen_seed().value, forced_, exclude_)
            for ref in o.refs:
                d = library.load(ref) if library is not None else None
                if d is not None and _all_never(d):
                    continue
                sub = rng.gen_seed().value
                if d is not None:
                    walk(d, sub, "", ())

    walk(forest, seed, forced, tuple(exclude))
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
