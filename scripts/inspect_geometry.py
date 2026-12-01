"""Inspect the original STEP without modifying it. Gmsh/OpenCASCADE uses STEP units."""
import csv
import json
from pathlib import Path

import gmsh

ROOT = Path(__file__).resolve().parents[1]
gmsh.initialize()
try:
    gmsh.option.setNumber("General.Terminal", 1)
    gmsh.model.add("original")
    imported = gmsh.model.occ.importShapes(str(ROOT / "serpentine_tube_ID12_wall2.step"))
    gmsh.model.occ.synchronize()
    rows = []
    for dim in (0, 1, 2, 3):
        for _, tag in gmsh.model.getEntities(dim):
            row = {"dimension": dim, "tag": tag, "type": gmsh.model.getType(dim, tag),
                   "measure": gmsh.model.occ.getMass(dim, tag) if dim else 0,
                   "bbox": gmsh.model.getBoundingBox(dim, tag),
                   "boundary": gmsh.model.getBoundary([(dim, tag)], oriented=False) if dim else []}
            rows.append(row)
    (ROOT / "geometry" / "step_entities.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print("Imported:", imported)
    print("Counts:", {d: len(gmsh.model.getEntities(d)) for d in range(4)})
    for row in rows:
        if row["dimension"] in (2, 3):
            print(row)
finally:
    gmsh.finalize()
