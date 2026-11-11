#!/usr/bin/env python3
"""Universe-address packing and portal glyph conversion.

Rebuilt 2026-11-10 (the original portal.py was lost). API matches its callers
(predictor.py, extract_ground_truth.py).

Packed 64-bit UniverseAddress, low bit first (pinned in NMS 5.97 against 166
save discoveries; see okf/algorithms/universe-address.md):

  bits  0-11  voxel X   (signed 12-bit)
  bits 12-23  voxel Z   (signed 12-bit)
  bits 24-31  voxel Y   (signed 8-bit)
  bits 32-39  galaxy / RealityIndex
  bits 40-51  solar-system index (SSI)
  bits 52-55  planet index (1-based; 0 = the system itself)

Portal glyph code: 12 hex digits "P SSS YY ZZZ XXX", coordinates in two's
complement — the same fields as the packed address, reordered.
"""
from dataclasses import asdict, dataclass

GLYPH_DIGITS = "0123456789ABCDEF"


def _signed(value, bits):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


@dataclass
class GalacticAddress:
    voxel_x: int
    voxel_y: int
    voxel_z: int
    solar_system_index: int
    planet_index: int = 0
    galaxy: int = 0

    def __post_init__(self):
        if not -2048 <= self.voxel_x <= 2047:
            raise ValueError("voxel_x out of range: %d" % self.voxel_x)
        if not -2048 <= self.voxel_z <= 2047:
            raise ValueError("voxel_z out of range: %d" % self.voxel_z)
        if not -128 <= self.voxel_y <= 127:
            raise ValueError("voxel_y out of range: %d" % self.voxel_y)
        if not 0 <= self.solar_system_index <= 0xFFF:
            raise ValueError("solar_system_index out of range")
        if not 0 <= self.planet_index <= 0xF:
            raise ValueError("planet_index out of range")
        if not 0 <= self.galaxy <= 0xFF:
            raise ValueError("galaxy out of range")

    def as_dict(self):
        return asdict(self)


def pack_universe_address(address):
    return (
        (address.voxel_x & 0xFFF)
        | (address.voxel_z & 0xFFF) << 12
        | (address.voxel_y & 0xFF) << 24
        | (address.galaxy & 0xFF) << 32
        | (address.solar_system_index & 0xFFF) << 40
        | (address.planet_index & 0xF) << 52
    )


def unpack_universe_address(packed):
    if isinstance(packed, str):
        packed = int(packed, 0) if packed.lower().startswith("0x") else int(packed, 16)
    return GalacticAddress(
        voxel_x=_signed(packed, 12),
        voxel_z=_signed(packed >> 12, 12),
        voxel_y=_signed(packed >> 24, 8),
        galaxy=(packed >> 32) & 0xFF,
        solar_system_index=(packed >> 40) & 0xFFF,
        planet_index=(packed >> 52) & 0xF,
    )


def address_to_glyphs(address):
    return "%01X%03X%02X%03X%03X" % (
        address.planet_index & 0xF,
        address.solar_system_index & 0xFFF,
        address.voxel_y & 0xFF,
        address.voxel_z & 0xFFF,
        address.voxel_x & 0xFFF,
    )


def glyphs_to_address(glyphs, galaxy=0):
    code = "".join(ch for ch in str(glyphs).upper() if not ch.isspace())
    if len(code) != 12 or any(ch not in GLYPH_DIGITS for ch in code):
        raise ValueError("portal code must be 12 hex glyph digits")
    return GalacticAddress(
        planet_index=int(code[0], 16),
        solar_system_index=int(code[1:4], 16),
        voxel_y=_signed(int(code[4:6], 16), 8),
        voxel_z=_signed(int(code[6:9], 16), 12),
        voxel_x=_signed(int(code[9:12], 16), 12),
        galaxy=galaxy,
    )


if __name__ == "__main__":
    a = GalacticAddress(voxel_x=-1744, voxel_y=-4, voxel_z=356,
                        solar_system_index=163, planet_index=1)
    p = pack_universe_address(a)
    g = address_to_glyphs(a)
    assert unpack_universe_address(p) == a and glyphs_to_address(g) == a
    print("0x%X" % p, g)
