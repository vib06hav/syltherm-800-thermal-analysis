"""Plot element temperatures from a native Fluent checkpoint, offline."""
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
import ansys.fluent.core as pyfluent

folder=Path(sys.argv[1]); label=sys.argv[2]; second=int(sys.argv[3])
stem=folder/f'{label}_checkpoint_{second:05d}'
s=pyfluent.FileSession(case_file_name=str(stem)+'.cas.h5',data_file_name=str(stem)+'.dat.h5')
fd=s.fields.field_data
surface=fd.get_surface_data(['vertices','faces'],['exterior'])['exterior']
temperature=fd.get_scalar_field_data('SV_T',['exterior'],node_value=False)['exterior']-273.15
xyz=surface.vertices; faces=surface.connectivity
assert len(faces)==len(temperature)>0 and np.all(np.isfinite(temperature))
order=np.argsort([np.mean(xyz[f,2]) for f in faces])
fig,ax=plt.subplots(figsize=(10,3.8),constrained_layout=True)
c=PolyCollection([xyz[faces[i],:2]*1000 for i in order],array=temperature[order],cmap='inferno',edgecolors='none',rasterized=True)
ax.add_collection(c); ax.autoscale(); ax.set_aspect('equal'); ax.set(xlabel='x (mm)',ylabel='y (mm)',title=f'Fluent exterior surface element temperature at {second} s')
fig.colorbar(c,ax=ax,label='Temperature (°C)'); fig.savefig(folder/f'contour_{second}.png',dpi=200); plt.close(fig)
