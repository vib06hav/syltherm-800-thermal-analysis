"""Construct a capped oil volume from the STEP inner faces and add copper end caps.

Lengths in this script are millimetres, matching the input STEP. End caps are
assumed to be flat 2 mm thick copper disks beyond the two original end planes.
"""
import json
from pathlib import Path
import gmsh

ROOT = Path(__file__).resolve().parents[1]
gmsh.initialize()
try:
    gmsh.model.add("sealed_serpentine")
    assert gmsh.model.occ.importShapes(str(ROOT / "serpentine_tube_ID12_wall2.step")) == [(3, 1)]
    gmsh.model.occ.synchronize()
    assert len(gmsh.model.getEntities(2)) == 68
    # Inspect the two annular ends and use their smaller circular edges.
    disks = []
    for face in (1, 68):
        edges = [tag for dim, tag in gmsh.model.getBoundary([(2, face)], oriented=False)]
        inner = min(edges, key=lambda t: gmsh.model.occ.getMass(1, t))
        assert abs(gmsh.model.occ.getMass(1, inner) - 2 * 3.141592653589793 * 6) < 1e-4
        disks.append(gmsh.model.occ.addPlaneSurface([gmsh.model.occ.addCurveLoop([inner])]))
    shell = gmsh.model.occ.addSurfaceLoop(list(range(35, 68)) + disks, sewing=True)
    oil = gmsh.model.occ.addVolume([shell])
    cap1 = gmsh.model.occ.addCylinder(-2, 0, 0, 2, 0, 0, 8)
    cap2 = gmsh.model.occ.addCylinder(450, 0, 0, 2, 0, 0, 8)
    copper, _ = gmsh.model.occ.fuse([(3, 1)], [(3, cap1), (3, cap2)])
    gmsh.model.occ.synchronize()
    assert len(copper) == 1
    print("Pre-fragment oil volume mm3:", gmsh.model.occ.getMass(3, oil))
    print("Pre-fragment copper volume mm3:", gmsh.model.occ.getMass(*copper[0]))
    out, mapping = gmsh.model.occ.fragment(copper, [(3, oil)])
    gmsh.model.occ.synchronize()
    print("Fragment output:", out, "mapping:", mapping)
    assert len(out) == 2 and len(mapping[0]) == 1 and len(mapping[1]) == 1
    assert mapping[0][0] != mapping[1][0]
    boundary_sets = [set(gmsh.model.getBoundary([v], oriented=False)) for v in out]
    shared = boundary_sets[0] & boundary_sets[1]
    print("Shared interface faces before export:", len(shared))
    assert shared
    info = {"units": "mm", "end_cap_thickness_mm": 2,
            "copper": {"entity": mapping[0][0], "volume_mm3": gmsh.model.occ.getMass(*mapping[0][0])},
            "oil": {"entity": mapping[1][0], "volume_mm3": gmsh.model.occ.getMass(*mapping[1][0])}}
    copper_faces = set(gmsh.model.getBoundary(mapping[0], oriented=False))
    info["external_area_mm2"] = sum(gmsh.model.occ.getMass(*f) for f in copper_faces - shared)
    info["interface_area_mm2"] = sum(gmsh.model.occ.getMass(*f) for f in shared)
    (ROOT / "geometry" / "prepared_metadata.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    gmsh.write(str(ROOT / "geometry" / "sealed_copper_oil.step"))
    gmsh.write(str(ROOT / "geometry" / "sealed_copper_oil.brep"))
    print(json.dumps(info, indent=2))
finally:
    gmsh.finalize()
