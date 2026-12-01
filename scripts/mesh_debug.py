"""Make an initial tetrahedral debug mesh; not a mesh independence study."""
from pathlib import Path
import json
import argparse
import numpy as np
import gmsh

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--size", type=float, default=3.0, help="Maximum mesh size in mm")
parser.add_argument("--label", default="debug", help="Output label")
parser.add_argument("--netgen", action="store_true", help="Apply Netgen optimization")
args = parser.parse_args()
assert 0.5 <= args.size <= 5 and args.label.isidentifier()
gmsh.initialize()
try:
    gmsh.model.add("sealed_serpentine")
    gmsh.model.occ.importShapes(str(ROOT / "geometry" / "sealed_copper_oil.brep"))
    gmsh.model.occ.synchronize()
    volumes = sorted(gmsh.model.getEntities(3), key=lambda v: gmsh.model.occ.getMass(*v))
    copper, oil = volumes
    faces = [set(gmsh.model.getBoundary([v], oriented=False)) for v in volumes]
    shared = faces[0] & faces[1]
    outside = faces[0] - shared
    for dim, entities, name in [(3, [oil[1]], "oil"), (3, [copper[1]], "copper"),
                                (2, [f[1] for f in shared], "oil-copper"),
                                (2, [f[1] for f in outside], "exterior")]:
        group = gmsh.model.addPhysicalGroup(dim, entities)
        gmsh.model.setPhysicalName(dim, group, name)
    gmsh.option.setNumber("Mesh.MeshSizeMin", args.size * 2 / 3)
    gmsh.option.setNumber("Mesh.MeshSizeMax", args.size)
    gmsh.model.mesh.generate(3)
    if args.netgen:
        gmsh.model.mesh.optimize("Netgen")
    types, ids, _ = gmsh.model.mesh.getElements(3)
    assert list(types) == [4], f"Expected linear tetrahedra, got {types}"
    qualities = gmsh.model.mesh.getElementQualities(ids[0], "minSICN")
    report = {"nodes": len(gmsh.model.mesh.getNodes()[0]), "cells": len(ids[0]),
              "min_sicn": min(qualities), "p01_sicn": float(np.percentile(qualities, 1)),
              "oil_cells": len(gmsh.model.mesh.getElements(3, oil[1])[1][0]),
              "copper_cells": len(gmsh.model.mesh.getElements(3, copper[1])[1][0])}
    assert report["min_sicn"] > 0
    (ROOT / "validation" / f"{args.label}_mesh.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    gmsh.write(str(ROOT / "geometry" / f"{args.label}_mesh_gmsh.msh"))
    print(json.dumps(report, indent=2))
finally:
    gmsh.finalize()
