"""
NMS Crash Site Position Predictor
Reverse-engineered from NMS.exe (Ghidra decompilation)

Algorithm trace:
  FUN_141183140 → FUN_142b2c480 → FUN_1418215f0  (Voronoi cell computation)
  FUN_141183140 → FUN_1414d5d10                    (building selection)

Key data structures:
  GcPlanetBuildingData at planet_data + 0x3258 (loaded from MBIN "BuildingData" field):
    +0x00: Buildings array (ptr+size, 0x10 bytes)
    +0x10: BuildingSlots array (ptr+size, 0x10 bytes)
    +0x20: OverrideBuildings array (ptr+size, 0x10 bytes)
    +0x30: PlanetUA identifier
    +0x38: PlanetRadius (float)
    +0x3c: Spacing (float)
    +0x40: VoronoiPointDivisions (float)
    +0x44: VoronoiPointSeed (uint)
    +0x48: VoronoiSectorSeed (uint)
    ...
    +0x98: runtime copy of PlanetRadius (float) -- read as param_9[7] low 32
    +0xa0: runtime copy of VoronoiPointDivisions (float) -- guard <= 0.0
    +0xa4: runtime copy of VoronoiSectorSeed or VoronoiPointSeed (uint)
    +0xa8: runtime copy of VoronoiSectorSeed (uint) -- XOR'd into cell hash

  Building entry at index * 0xe0 + building_table_base:
    +0xd3: classification byte
      0x02 = CrashedShip (crash site)
      0x07 = CrashedFreighter
      0x01 = common structures
      ...

  Probability table at *(longlong*)(planet_data + 0x32c8):
    1000 entries x 12 bytes each
    [int32 building_index][float probability][uint8 valid][uint8 pad x3]

Usage:
  1. Extract MBIN data for the planet type using nmsarc/mbincompiler
  2. Provide Voronoi parameters from GcPlanetBuildingData
  3. Call predict_crash_sites() with planet position and parameters

  OR run with --scan-all to enumerate known planet type presets.

Current reverse-engineering status:
  - The 64-bit planet runtime seed expands into a 26-slot subsystem seed table.
    The building-generation path corresponds to slot 3 in the FUN_14154f870
    layout (local_218/local_210), exposed by building_rng_from_planet_seed().
  - VoronoiPointDivisions is halved before FUN_1418215f0 does its 16-bit
    fixed-point quantization. The game works in the halved division grid; 65536
    is precision, not the number of cells per face.
  - The remaining high-risk area is exact cube-face edge wrapping at face
    borders; the face order/basis tables, RNG, hash, and probability-table
    primitives below now follow the decompile more closely.
"""

import struct
import math
from typing import Iterator

# ============================================================
# LCG (Linear Congruential Generator)
# Multiplier: 0x5a76f899, state = {lo32, hi32}
# Step: new64 = lo32 * 0x5a76f899 + hi32
#       rng[0] = new64 & 0xFFFFFFFF
#       rng[1] = new64 >> 32
# ============================================================

MULT = 0x5a76f899

def lcg_step(rng: list) -> int:
    """Advance LCG state, return the random numerator (post-step lo32)."""
    lo = rng[0] & 0xFFFFFFFF
    hi = rng[1] & 0xFFFFFFFF
    new = (lo * MULT + hi) & 0xFFFFFFFFFFFFFFFF
    rng[0] = new & 0xFFFFFFFF
    rng[1] = new >> 32
    return rng[0]

def lcg_float(rng: list) -> float:
    """Advance LCG, return float in [0, 1)."""
    lo = lcg_step(rng)
    return lo * 2.3283064370807974e-10  # lo / 2^32


def mix_seed_hash(prev_lo: int, next_state: int) -> int:
    """
    Hash two adjacent LCG low words into a 64-bit seed value.

    This is the repeated seed-table mixer from FUN_14154d0f0 / FUN_14154f870:
      ((next_lo >> 1) ^ ((next_lo << 32) | prev_lo))
      * 0x64dd81482cbd31d7, then the 33-bit avalanche multiply.
    """
    next_lo = next_state & 0xFFFFFFFF
    val = ((next_lo >> 1) ^ ((next_lo << 32) | (prev_lo & 0xFFFFFFFF))) & 0xFFFFFFFFFFFFFFFF
    val = (val * 0x64dd81482cbd31d7) & 0xFFFFFFFFFFFFFFFF
    val = ((val >> 33) ^ val) & 0xFFFFFFFFFFFFFFFF
    val = (val * 0xE36AA3966B4F36E7) & 0xFFFFFFFFFFFFFFFF
    return ((val >> 33) ^ val) & 0xFFFFFFFFFFFFFFFF


def rng_state_from_seed64(seed: int, valid: bool = True) -> list:
    """
    Initialize the 2x32-bit NMS LCG state from a 64-bit seed field.

    This matches the recurring decompiled pattern:
      lo = seed_lo or 1
      hi = rot16(seed_lo) ^ seed_hi ^ seed_lo
    Invalid/absent seed fields become state {1, 0}.
    """
    if not valid:
        return [1, 0]

    seed &= 0xFFFFFFFFFFFFFFFF
    lo = seed & 0xFFFFFFFF
    hi = (seed >> 32) & 0xFFFFFFFF
    state_lo = lo if lo != 0 else 1
    state_hi = ((lo >> 16) | (lo << 16)) & 0xFFFFFFFF
    state_hi = (state_hi ^ hi ^ lo) & 0xFFFFFFFF
    return [state_lo, state_hi]


def derive_planet_seed_table(planet_seed: int, valid: bool = True, slots: int = 26) -> list[int]:
    """
    Expand a planet's 64-bit runtime seed into the per-subsystem seed table.

    FUN_14154d0f0/FUN_14154f870 generate two hashed seed values per loop for
    13 loops. The building-generation seed used before FUN_1414d9490 maps to
    slot 3 in the FUN_14154f870 layout (local_218/local_210).
    """
    rng = rng_state_from_seed64(planet_seed, valid)
    out: list[int] = []

    while len(out) < slots:
        step1 = (rng[0] * MULT + rng[1]) & 0xFFFFFFFFFFFFFFFF
        step1_lo = step1 & 0xFFFFFFFF
        step2 = (step1_lo * MULT + (step1 >> 32)) & 0xFFFFFFFFFFFFFFFF
        out.append(mix_seed_hash(step1_lo, step2))

        step3 = ((step2 & 0xFFFFFFFF) * MULT + (step2 >> 32)) & 0xFFFFFFFFFFFFFFFF
        step3_lo = step3 & 0xFFFFFFFF
        step4 = (step3_lo * MULT + (step3 >> 32)) & 0xFFFFFFFFFFFFFFFF
        out.append(mix_seed_hash(step3_lo, step4))

        rng[0] = step4 & 0xFFFFFFFF
        rng[1] = step4 >> 32

    return out[:slots]


BUILDING_GENERATOR_SEED_SLOT = 3


def building_rng_from_planet_seed(planet_seed: int, valid: bool = True) -> list:
    """Return the RNG state used for per-planet building generation."""
    seeds = derive_planet_seed_table(planet_seed, valid)
    return rng_state_from_seed64(seeds[BUILDING_GENERATOR_SEED_SLOT], True)

# ============================================================
# Voronoi cell hash helpers (from FUN_1418215f0 / FUN_142b2c630)
# ============================================================

def float_hash_64(f: float) -> int:
    """
    Hash a float to 64-bit using the NMS float hash (from FUN_1418215f0 inner loop).
    Equivalent to: CONCAT44(f, f * -2.0) XOR stuff, mixed with 0x64dd81482cbd31d7.
    """
    bits = struct.unpack('<I', struct.pack('<f', f))[0]
    # (uint)f >> 1  XOR  CONCAT44(f, f*-2.0)  *  constant
    neg2f = struct.unpack('<I', struct.pack('<f', f * -2.0))[0]
    hi = bits
    lo = neg2f
    val = ((lo | (hi << 32)) ^ (bits >> 1)) & 0xFFFFFFFFFFFFFFFF
    v = (val * 0x64dd81482cbd31d7) & 0xFFFFFFFFFFFFFFFF
    v = ((v >> 33) ^ v) & 0xFFFFFFFFFFFFFFFF
    v = (v * 0xE36AA5C613612997) & 0xFFFFFFFFFFFFFFFF  # -0x1c955a39ec9ed669
    v = (v >> 33) ^ v
    return v & 0xFFFFFFFFFFFFFFFF


def combine_hashes(h1: int, h2: int, h3: int, seed: int) -> int:
    """
    Combine three float hashes + XOR with seed.
    From the final section of FUN_1418215f0 / FUN_142b2c630.
    """
    HASH_MUL = 0x9DDFEA08EB382D69  # -0x622015f714c7d297 as uint64

    # combine h1 and h2
    v = ((h1 >> 33 ^ h1 ^ h2) * HASH_MUL) & 0xFFFFFFFFFFFFFFFF
    v = ((v >> 47 ^ v ^ h1) * HASH_MUL) & 0xFFFFFFFFFFFFFFFF
    uVar11 = ((v >> 47 ^ v) * HASH_MUL) & 0xFFFFFFFFFFFFFFFF

    # incorporate h3
    v = ((h2 >> 33 ^ uVar11 ^ h3) * HASH_MUL) & 0xFFFFFFFFFFFFFFFF
    v = ((v >> 47 ^ v ^ uVar11) * HASH_MUL) & 0xFFFFFFFFFFFFFFFF
    uVar11 = ((v >> 47 ^ v) * HASH_MUL) & 0xFFFFFFFFFFFFFFFF

    # XOR with sector seed
    v = ((seed ^ uVar11) * HASH_MUL) & 0xFFFFFFFFFFFFFFFF
    v = ((v >> 47 ^ v ^ uVar11) * HASH_MUL) & 0xFFFFFFFFFFFFFFFF
    return ((v >> 47 ^ v) * HASH_MUL) & 0xFFFFFFFFFFFFFFFF


def hash_voronoi_center(cx: float, cy: float, cz: float, sector_seed: int) -> int:
    """
    Hash a 3D Voronoi cell center position with the sector seed.
    This implements FUN_142b2c630 / the final step of FUN_1418215f0.
    """
    hx = float_hash_64(cx)
    hy = float_hash_64(cy)
    hz = float_hash_64(cz)
    return combine_hashes(hx, hy, hz, sector_seed)


# ============================================================
# Voronoi geometry: cube-sphere mapping
# ============================================================

# Six cube faces, each defined by two tangent vectors and a face normal.
# These are the literal DAT_144dc1530 / DAT_144dc1580 / DAT_144dc15d0 tables
# extracted from Binaries/NMS.exe.
FACE_U_AXES = [
    ( 0.0,  1.0,  0.0),
    ( 0.0, -1.0,  0.0),
    ( 0.0,  0.0,  1.0),
    ( 0.0,  0.0, -1.0),
    ( 1.0,  0.0,  0.0),
    (-1.0,  0.0,  0.0),
]

FACE_V_AXES = [
    ( 1.0,  0.0,  0.0),
    (-1.0,  0.0,  0.0),
    ( 0.0,  1.0,  0.0),
    ( 0.0, -1.0,  0.0),
    ( 0.0,  0.0, -1.0),
    ( 0.0,  0.0,  1.0),
]

FACE_NORMALS = [
    ( 0.0,  0.0, -1.0),
    ( 0.0,  0.0,  1.0),
    ( 1.0,  0.0,  0.0),
    (-1.0,  0.0,  0.0),
    ( 0.0, -1.0,  0.0),
    ( 0.0,  1.0,  0.0),
]

NORMAL_TO_FACE = {normal: i for i, normal in enumerate(FACE_NORMALS)}


def normalize(v):
    mag = math.sqrt(v[0]*v[0] + v[1]*v[1] + v[2]*v[2])
    if mag == 0:
        return (0.0, 0.0, 0.0)
    return (v[0]/mag, v[1]/mag, v[2]/mag)


def pos_to_cube_face_uv(px: float, py: float, pz: float):
    """
    Map a 3D position on a sphere to the game face index and UV in [-1, 1].
    Based on cube-sphere projection in FUN_1418215f0.
    Returns (face_index, u, v) where u, v in [-1, 1].
    """
    ax, ay, az = abs(px), abs(py), abs(pz)
    if az >= ax and az >= ay:
        normal = (0.0, 0.0, 1.0 if pz > 0.0 else -1.0)
        face = NORMAL_TO_FACE[normal]
        plane = (px / az, py / az, normal[2])
    elif ax >= ay and ax >= az:
        normal = (1.0 if px > 0.0 else -1.0, 0.0, 0.0)
        face = NORMAL_TO_FACE[normal]
        plane = (normal[0], py / ax, pz / ax)
    else:
        normal = (0.0, 1.0 if py > 0.0 else -1.0, 0.0)
        face = NORMAL_TO_FACE[normal]
        plane = (px / ay, normal[1], pz / ay)

    u_axis = FACE_U_AXES[face]
    v_axis = FACE_V_AXES[face]
    u = plane[0] * u_axis[0] + plane[1] * u_axis[1] + plane[2] * u_axis[2]
    v = plane[0] * v_axis[0] + plane[1] * v_axis[1] + plane[2] * v_axis[2]
    return face, u, v


def cube_uv_to_sphere(face: int, u: float, v: float, radius: float):
    """Convert cube face UV back to sphere position."""
    n = FACE_NORMALS[face]
    ua = FACE_U_AXES[face]
    va = FACE_V_AXES[face]
    # Point on cube face: normal + u * u_axis + v * v_axis
    cx = n[0] + u * ua[0] + v * va[0]
    cy = n[1] + u * ua[1] + v * va[1]
    cz = n[2] + u * ua[2] + v * va[2]
    # Normalize to sphere surface
    mag = math.sqrt(cx*cx + cy*cy + cz*cz)
    return (cx/mag * radius, cy/mag * radius, cz/mag * radius)


# ============================================================
# Voronoi jitter hash (from LAB_14182234b in FUN_1418215f0)
# ============================================================

def voronoi_jitter_hashes(cell_u: float, cell_v: float, cell_w: float):
    """
    Compute jitter hashes for a Voronoi cell given integer center coords.
    The 'w' component encodes the cube face (it's the face-normal component).
    Returns three uint32 hash values (h_u, h_v, h_w) used for jitter displacement.
    From the code:
      fVar23 = fVar26 * 113.0 + fVar29 + fVar38 * 57.0
      uVar8 = (((uint)fVar23 ^ 0x3d0000) >> 16 ^ (uint)fVar23) * 9
      uVar6 = (uVar8 >> 4 ^ uVar8) * 0x1b873593
    """
    def scalar_hash(x: float) -> int:
        bits = struct.unpack('<I', struct.pack('<f', x))[0]
        h = ((bits ^ 0x3d0000) >> 16 ^ bits) & 0xFFFFFFFF
        h = (h * 9) & 0xFFFFFFFF
        h = (h >> 4 ^ h) & 0xFFFFFFFF
        h = (h * 0x1b873593) & 0xFFFFFFFF
        return h

    hu = scalar_hash(cell_u * 113.0 + cell_v + cell_w * 57.0)
    hv = scalar_hash(cell_v * 113.0 + cell_u * 57.0 + cell_w)
    hw = scalar_hash(cell_v * 57.0 + cell_u + cell_w * 113.0)
    return hu, hv, hw


def hash_to_unit_float(h: int) -> float:
    """Convert a 32-bit hash to a float in [1.0, 2.0) then subtract 1.0 → [0, 1)."""
    # From code: (float)((uVar8 >> 0xf ^ uVar8) & 0x7fffff | 0x3f800000) - 1.0
    h = h & 0xFFFFFFFF
    h2 = (h >> 15) ^ h
    bits = (h2 & 0x7FFFFF) | 0x3F800000
    f = struct.unpack('<f', struct.pack('<I', bits))[0]
    return f - 1.0


# ============================================================
# RNG seeding from Voronoi cell hash (from FUN_141183140)
# ============================================================

def seed_rng_from_hash(cell_hash: int) -> list:
    """
    Initialize LCG state from 64-bit Voronoi cell hash.
    From FUN_141183140 post-Voronoi seeding code.
    """
    rng = rng_state_from_seed64(cell_hash, True)
    lcg_step(rng)
    return rng


# ============================================================
# Building probability table lookup (from FUN_1414d5d10)
# ============================================================

def prob_table_lookup(rng: list, prob_table: list) -> int:
    """
    Select a building index from the 1000-entry probability table.
    prob_table: list of (building_index: int, probability: float, valid: bool)
    Returns building_index or -1 if rejected.
    """
    # FUN_1414d5d10 advances once for the 1000-slot index, then once more
    # for the probability threshold check.
    index_lo = lcg_step(rng)
    threshold_lo = lcg_step(rng)

    table_index = int((index_lo * 2.3283064370807974e-10) * 999.0)

    entry = prob_table[table_index]
    if not entry[2]:  # valid flag == 0 → skip
        return -1

    rand_float = threshold_lo * 2.3283064370807974e-10
    if entry[1] <= rand_float:  # probability <= random → reject
        return -1

    return entry[0]  # building index


# ============================================================
# Main Voronoi cell enumeration
# ============================================================

def voronoi_grid_scale(voronoi_divisions: float) -> float:
    """
    Convert GcPlanetBuildingData.VoronoiPointDivisions to the game cell scale.

    FUN_141183140 passes VoronoiPointDivisions * 0.5 to FUN_1418215f0.
    FUN_1418215f0 multiplies by 65536, floors, then multiplies by 1/65536;
    that is fixed-point quantization around this smaller cell-space value.
    """
    return voronoi_divisions * 0.5


def quantize_voronoi_coord(value: float, cell_scale: float) -> float:
    """Match FUN_1418215f0's round-to-nearest 16-bit fixed-point coordinate."""
    scaled = value * cell_scale * 65536.0 + 0.5
    truncated = float(int(scaled))
    floored = truncated - (1.0 if scaled < truncated else 0.0)
    return floored * 1.5258789e-05


def voronoi_cell_center_from_grid(
    face: int,
    cell_u: float,
    cell_v: float,
    voronoi_divisions: float,
    planet_radius: float,
) -> tuple:
    """Build a jittered Voronoi center using the game's face basis tables."""
    scale = voronoi_grid_scale(voronoi_divisions)
    if scale == 0.0:
        return (0.0, 0.0, 0.0)

    u_axis = FACE_U_AXES[face]
    v_axis = FACE_V_AXES[face]
    normal = FACE_NORMALS[face]

    gx = u_axis[0] * cell_u + v_axis[0] * cell_v + normal[0] * scale
    gy = u_axis[1] * cell_u + v_axis[1] * cell_v + normal[1] * scale
    gz = u_axis[2] * cell_u + v_axis[2] * cell_v + normal[2] * scale

    hu, hv, hw = voronoi_jitter_hashes(gx, gy, gz)
    gx += (u_axis[0] + v_axis[0]) * hash_to_unit_float(hw) * 0.01
    gy += (u_axis[1] + v_axis[1]) * hash_to_unit_float(hv) * 0.01
    gz += (u_axis[2] + v_axis[2]) * hash_to_unit_float(hu) * 0.01

    nx, ny, nz = normalize((gx, gy, gz))
    return (nx * planet_radius, ny * planet_radius, nz * planet_radius)

def find_nearest_voronoi_cell(
    px: float, py: float, pz: float,
    face: int, u: float, v: float,
    voronoi_divisions: float,
    planet_radius: float,
) -> tuple:
    """
    Find the nearest Voronoi cell center for a point on a sphere face.

    Returns (cell_center_x, cell_center_y, cell_center_z).
    """
    scale = voronoi_grid_scale(voronoi_divisions)

    # Scale UV to grid coords
    gu = quantize_voronoi_coord(u, scale)
    gv = quantize_voronoi_coord(v, scale)
    base_u = math.floor(gu)
    base_v = math.floor(gv)

    best_dist = float('inf')
    best_center = (0.0, 0.0, 0.0)

    # FUN_1418215f0 checks a 3x3 neighborhood; this deliberately stays local.
    for du in range(-1, 2):
        for dv in range(-1, 2):
            cell_u = float(base_u + du)
            cell_v = float(base_v + dv)
            cell_sphere = voronoi_cell_center_from_grid(face, cell_u, cell_v, voronoi_divisions, planet_radius)

            # Distance from query point to this Voronoi center
            dx = cell_sphere[0] - px
            dy = cell_sphere[1] - py
            dz = cell_sphere[2] - pz
            dist = dx*dx + dy*dy + dz*dz

            if dist < best_dist:
                best_dist = dist
                best_center = cell_sphere

    return best_center


def enumerate_voronoi_cells(
    face: int,
    voronoi_divisions: float,
    planet_radius: float,
) -> Iterator[tuple]:
    """
    Enumerate all Voronoi cells on a given cube face.
    Yields (cell_center_x, cell_center_y, cell_center_z).
    """
    scale = voronoi_grid_scale(voronoi_divisions)
    # Face UV ranges from -1 to 1; in game cell coords: -scale to +scale.
    limit = int(math.ceil(scale)) + 1

    for gi in range(-limit, limit + 1):
        for gj in range(-limit, limit + 1):
            yield voronoi_cell_center_from_grid(face, float(gi), float(gj), voronoi_divisions, planet_radius)


# ============================================================
# Main predictor
# ============================================================

class CrashSitePredictor:
    """
    Predicts crash site positions on a planet given its building data parameters.

    Parameters come from the GcPlanetBuildingData MBIN struct:
      voronoi_divisions:  VoronoiPointDivisions (float) - grid density
      voronoi_seed:       VoronoiSectorSeed (uint) - XOR'd into cell hash
      planet_radius:      PlanetRadius (float) - sphere radius in game units
      prob_table:         Probability table [(building_index, prob_float, valid_bool), ...]
                         1000 entries, from the "Buildings" probability data
      building_types:     Dict mapping building_index to classification byte (from +0xd3)
    """

    CRASHED_SHIP_CLASSIFICATION = 0x02
    CRASHED_FREIGHTER_CLASSIFICATION = 0x07

    def __init__(
        self,
        voronoi_divisions: float,
        voronoi_seed: int,
        planet_radius: float,
        prob_table: list,
        building_types: dict,
    ):
        self.voronoi_divisions = voronoi_divisions
        self.voronoi_seed = voronoi_seed & 0xFFFFFFFF
        self.planet_radius = planet_radius
        self.prob_table = prob_table
        self.building_types = building_types

    def _cell_to_crash(self, center: tuple) -> bool:
        """Check if a Voronoi cell center will produce a crash site."""
        cx, cy, cz = center

        # Hash the cell center position + XOR with sector seed
        cell_hash = hash_voronoi_center(cx, cy, cz, self.voronoi_seed)

        # Seed the LCG from the cell hash
        rng = seed_rng_from_hash(cell_hash)

        # Sample building from probability table
        building_idx = prob_table_lookup(rng, self.prob_table)
        if building_idx < 0:
            return False

        # Check if this building is a crash site
        cls_byte = self.building_types.get(building_idx, 0xFF)
        return cls_byte in (self.CRASHED_SHIP_CLASSIFICATION, self.CRASHED_FREIGHTER_CLASSIFICATION)

    def find_crash_sites(self, target_x: float, target_y: float, target_z: float,
                         search_radius_cells: int = 50) -> list:
        """
        Find crash sites near a target position on the planet surface.
        target_x/y/z: position on the planet surface (distance ~= planet_radius from center)
        search_radius_cells: number of Voronoi cells to search in each direction
        Returns list of (x, y, z) world positions of crash sites.
        """
        face, u, v = pos_to_cube_face_uv(target_x, target_y, target_z)
        scale = voronoi_grid_scale(self.voronoi_divisions)

        base_u = math.floor(quantize_voronoi_coord(u, scale))
        base_v = math.floor(quantize_voronoi_coord(v, scale))

        crash_sites = []

        for du in range(-search_radius_cells, search_radius_cells + 1):
            for dv in range(-search_radius_cells, search_radius_cells + 1):
                cell_u = float(base_u + du)
                cell_v = float(base_v + dv)
                center = voronoi_cell_center_from_grid(
                    face, cell_u, cell_v, self.voronoi_divisions, self.planet_radius
                )

                if self._cell_to_crash(center):
                    crash_sites.append(center)

        return crash_sites

    def scan_all_faces(self) -> list:
        """Scan all six cube faces and return all crash site positions on the planet."""
        crash_sites = []
        for face in range(6):
            for center in enumerate_voronoi_cells(face, self.voronoi_divisions, self.planet_radius):
                if self._cell_to_crash(center):
                    crash_sites.append(center)

        return crash_sites


# ============================================================
# Example planet type presets
# These MUST be filled in from actual MBIN extraction.
# Use: nmsarc, psarcextract, MBINCompiler to read game files.
# Path: NMS/GAMEDATA/METADATA/REALITY/TABLES/GCBUILDINGLAYOUTTABLE.MBIN
#   or: planet type files under METADATA/GENERATION/PLANETS/BIOMES/
# ============================================================

# TODO: Extract these from MBIN files using MBINCompiler
# The BuildingData.VoronoiPointDivisions, VoronoiSectorSeed, PlanetRadius fields
PLANET_TYPE_PRESETS = {
    # Format: planet_type_name -> {voronoi_divisions, voronoi_seed, planet_radius}
    # Example (NOT REAL - fill in from MBIN extraction):
    # "lush": {
    #     "voronoi_divisions": 1.0,
    #     "voronoi_seed": 0x12345678,
    #     "planet_radius": 800.0,
    # },
}


# ============================================================
# Probability table format notes
# ============================================================
# The probability table at *(longlong*)(planet_data + 0x32c8) has 1000 entries.
# Each entry is 12 bytes:
#   [0:4]  int32  - building index into the building entry table
#   [4:8]  float  - probability threshold (reject if random > this)
#   [8:9]  uint8  - valid flag (0 = skip this slot)
#   [9:12] uint8  - padding
#
# The building entry table at *(longlong*)(planet_data + 0x32b8):
#   Each entry is 0xe0 = 224 bytes
#   +0xd3 byte = classification:
#     0x02 = CrashedShip (crash sites for ships - most common crash site type)
#     0x07 = CrashedFreighter
#     0x01 = common structures (trading posts, manufacturing, etc.)
#     0x06, 0x10, 0x16, 0x18 = other structure types
#     0x24 (='$'), 0x39 (='9') = filtered/skipped types


if __name__ == "__main__":
    # Demo: show algorithm components
    print("NMS Crash Site Predictor - Algorithm Verification")
    print("=" * 60)

    # Test LCG
    rng = [0x12345678, 0x9ABCDEF0]
    print(f"LCG test: float = {lcg_float(rng):.6f}")

    # Test Voronoi jitter hash
    hu, hv, hw = voronoi_jitter_hashes(0.0, 0.0, 1.0)
    print(f"Jitter hashes for (0,0,1): {hu:#010x}, {hv:#010x}, {hw:#010x}")

    # Test cube-sphere mapping
    px, py, pz = 0.577, 0.577, 0.577  # roughly (1,1,1) normalized
    face, u, v = pos_to_cube_face_uv(px, py, pz)
    print(f"Cube face UV for ({px:.3f}, {py:.3f}, {pz:.3f}): face={face}, u={u:.4f}, v={v:.4f}")

    # Test hash + RNG seeding
    center_hash = hash_voronoi_center(1.0, 0.0, 0.0, 0xDEADBEEF)
    rng2 = seed_rng_from_hash(center_hash)
    print(f"Cell hash for (1,0,0) seed=0xDEADBEEF: {center_hash:#018x}")
    print(f"Seeded RNG: lo={rng2[0]:#010x} hi={rng2[1]:#010x}")

    print()
    print("To use the predictor:")
    print("  1. Extract MBIN data from the game (see PLANET_TYPE_PRESETS comment)")
    print("  2. Build prob_table and building_types from the extracted data")
    print("  3. Create CrashSitePredictor with those parameters")
    print("  4. Call find_crash_sites(planet_x, planet_y, planet_z)")
    print()
    print("Key struct offsets:")
    print("  GcPlanetBuildingData at planet_data + 0x3258")
    print("    +0x38: PlanetRadius (float)")
    print("    +0x40: VoronoiPointDivisions (float)")
    print("    +0x44: VoronoiPointSeed (uint)")
    print("    +0x48: VoronoiSectorSeed (uint) - XOR'd into cell hash")
    print("  Building entry table at *(longlong*)(planet_data + 0x32b8)")
    print("    Entry size: 0xe0 bytes")
    print("    +0xd3: classification byte (0x02 = CrashSite)")
    print("  Probability table at *(longlong*)(planet_data + 0x32c8)")
    print("    1000 entries x 12 bytes each")
