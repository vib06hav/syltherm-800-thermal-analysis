"""Convert the Gmsh debug mesh in mm to a Fluent face-based mesh in SI metres."""
from pathlib import Path
import argparse
import meshlane

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--label", default="debug")
args = parser.parse_args()
assert args.label.isidentifier()
mesh = meshlane.read(ROOT / "geometry" / f"{args.label}_mesh_gmsh.msh", file_format="gmsh")
mesh.points *= 0.001
mesh.cell_sets.pop("gmsh:bounding_entities", None)
meshlane.write(ROOT / "geometry" / f"{args.label}_mesh_fluent.msh", mesh, file_format="ansys", binary=False,
               zone_types={"copper": "solid", "oil": "fluid", "oil-copper": "wall", "exterior": "wall"})
print("Converted. A successful conversion is not a Fluent mesh-quality validation.")
