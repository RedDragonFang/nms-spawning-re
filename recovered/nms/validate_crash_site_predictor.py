#!/usr/bin/env python3
"""Small regression checks for the standalone crash_site_predictor module."""

from crash_site_predictor import (
    CrashSitePredictor,
    float_hash_64,
    hash_voronoi_center,
    pos_to_cube_face_uv,
    voronoi_cell_center_from_grid,
    voronoi_grid_scale,
)


def close(a: float, b: float, eps: float = 1e-9) -> bool:
    return abs(a - b) <= eps


def main() -> None:
    assert voronoi_grid_scale(20.0) == 10.0

    assert pos_to_cube_face_uv(1.0, 0.0, 0.0) == (2, 0.0, 0.0)
    assert pos_to_cube_face_uv(-1.0, 0.0, 0.0) == (3, 0.0, 0.0)
    assert pos_to_cube_face_uv(0.0, 1.0, 0.0) == (5, 0.0, 0.0)
    assert pos_to_cube_face_uv(0.0, -1.0, 0.0) == (4, 0.0, 0.0)
    assert pos_to_cube_face_uv(0.0, 0.0, 1.0) == (1, 0.0, 0.0)
    assert pos_to_cube_face_uv(0.0, 0.0, -1.0) == (0, 0.0, 0.0)

    assert float_hash_64(1.0) == 0x3E2006093C617B05
    assert float_hash_64(0.0) == 0x4F2CB75074EF8DAB
    assert hash_voronoi_center(1.0, 0.0, 0.0, 0xDEADBEEF) == 0x97DF8EB8CD68E68C
    assert hash_voronoi_center(100.0, 0.0, 0.0, 0x12345678) == 0x1EB987CB356FB1E8

    center = voronoi_cell_center_from_grid(2, 0.0, 0.0, 20.0, 100.0)
    assert close(center[0], 99.99997464026714)
    assert close(center[1], 0.034972921085487205)
    assert close(center[2], 0.06203902578622984)

    prob = [(0, 1.0, True)] * 1000
    predictor = CrashSitePredictor(20.0, 0xDEADBEEF, 1000.0, prob, {0: 0x02})
    assert len(predictor.scan_all_faces()) == 3174

    print("standalone crash_site_predictor: PASS")


if __name__ == "__main__":
    main()
