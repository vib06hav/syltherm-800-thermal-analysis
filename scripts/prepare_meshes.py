"""Regenerate the two local meshes required by the overnight verification workflow."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
for folder in ('geometry', 'logs', 'validation', 'results'):
    (ROOT / folder).mkdir(exist_ok=True)
for label, size, netgen in [('debug', '3.0', False), ('optimized', '1.5', True)]:
    gmsh_mesh = ROOT / 'geometry' / f'{label}_mesh_gmsh.msh'
    fluent_mesh = ROOT / 'geometry' / f'{label}_mesh_fluent.msh'
    if not gmsh_mesh.exists() and not fluent_mesh.exists():
        cmd = [sys.executable, str(ROOT / 'scripts' / 'mesh_debug.py'), '--size', size, '--label', label]
        if netgen:
            cmd.append('--netgen')
        subprocess.run(cmd, cwd=ROOT, check=True)
    if not fluent_mesh.exists():
        if not gmsh_mesh.is_file():
            raise FileNotFoundError(f'Missing Gmsh mesh: {gmsh_mesh}')
        subprocess.run([sys.executable, str(ROOT / 'scripts' / 'convert_debug_mesh.py'), '--label', label], cwd=ROOT, check=True)
    print(f'{label}: {fluent_mesh}', flush=True)
