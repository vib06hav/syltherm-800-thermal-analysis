"""Numerical checks on the RT60 apparent-heat-capacity representation."""
from pathlib import Path
import argparse
import json
import numpy as np
from scipy.integrate import quad
import material_model as m

# Independently integrate the tabulated Fluent cp, without using the enthalpy
# function under test.  Splitting at its knots avoids missing the narrow ramps.
integrated = sum(quad(lambda x: float(np.interp(x, m.T, m.CP)), a, b)[0]
                 for a,b in zip([326.15, *m.T[(m.T>326.15)&(m.T<341.15)]],
                                [*m.T[(m.T>326.15)&(m.T<341.15)], 341.15]))
temps=np.linspace(m.lo-m.edge-1,m.hi+m.edge+1,1001)
error=float(np.max(np.abs(m.latent_fraction_array(temps)-[m.latent_fraction(t) for t in temps])))
assert abs(integrated-160000)<1e-5
assert error<1e-10
assert m.latent_fraction_array(np.array([348.15,303.15])).tolist()==[1.0,0.0]
# Unequal cell volumes deliberately demonstrate why applying f to mean T is wrong.
local=np.array([m.lo-1,m.hi+1]); weights=np.array([1.,3.])
spatial=float(np.average(m.latent_fraction_array(local),weights=weights))
wrong=m.latent_fraction(float(np.average(local,weights=weights)))
assert abs(spatial-wrong)>0.05
result={'integrated_53_to_68_C_J_per_kg':integrated,'derived_latent_J_per_kg':m.latent,
        'array_vs_scalar_max_absolute_error':error,'two_cell_volume_weighted_fraction':spatial,
        'fraction_of_volume_mean_temperature_incorrect':wrong}
parser=argparse.ArgumentParser()
parser.add_argument('--output-file',type=Path,default=Path(__file__).resolve().parents[1]/'validation'/'material_checks.json')
out=parser.parse_args().output_file
out.write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
