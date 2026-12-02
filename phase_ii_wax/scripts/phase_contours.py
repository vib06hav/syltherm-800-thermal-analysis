"""Plot explicitly derived local PCM fractions and Fluent temperatures on a thin mid-plane slab."""
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.tri as tri
folder=Path(sys.argv[1]); made=0
for f in sorted(folder.glob('rt60_production_field_*.npz')):
    d=np.load(f); xyz=d['coordinates_m']; frac=d['liquid_fraction']; temp=d['temperature_K']-273.15
    if not ((frac<.99).any() and (frac>.01).any()): continue
    z=xyz[:,2]; center=(np.min(z)+np.max(z))/2; width=.0007
    sel=np.flatnonzero(abs(z-center)<width)
    if len(sel)<20: raise RuntimeError(f'Insufficient cells for phase contour: {f}')
    xy=xyz[sel,:2]*1000; mesh=tri.Triangulation(xy[:,0],xy[:,1]); v=xy[mesh.triangles]
    longest=np.maximum.reduce([np.linalg.norm(v[:,0]-v[:,1],axis=1),np.linalg.norm(v[:,1]-v[:,2],axis=1),np.linalg.norm(v[:,2]-v[:,0],axis=1)])
    mesh.set_mask(longest>3.0)
    if np.all(mesh.mask): raise RuntimeError('All plot triangles are outside the 3 mm connection limit')
    t=int(f.stem.rsplit('_',1)[-1])
    for values,kind,cmap in [(temp,'temperature_C','inferno'),(frac,'derived_liquid_fraction','viridis')]:
        fig,ax=plt.subplots(figsize=(10,4),constrained_layout=True)
        plot=ax.tricontourf(mesh,values[sel],levels=15,cmap=cmap)
        ax.set(xlabel='x (mm)',ylabel='y (mm)',title=f'{kind.replace("_"," ")} at {t} s; cell centres in 1.4 mm slab')
        ax.set_aspect('equal'); fig.colorbar(plot,ax=ax); fig.savefig(folder/f'pcm_{kind}_{t:05d}.png',dpi=180); plt.close(fig)
    made+=1
if not made: raise RuntimeError('No saved PCM field shows simultaneous liquid and solidifying cells')
print(f'Generated {made} PCM temperature and derived phase-field contour pairs')
