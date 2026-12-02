"""Independent lumped sensible/latent energy balances; not Fluent results."""
import csv
import argparse
import json
import sys
from pathlib import Path
import numpy as np
from scipy.integrate import quad, solve_ivp
import yaml
import material_model as pcm

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT.parent
parser=argparse.ArgumentParser()
parser.add_argument('--output-dir',type=Path,default=ROOT/'results')
parser.add_argument('--summary-file',type=Path,default=ROOT/'validation'/'analytical_summary.json')
parser.add_argument('--material',choices=['syltherm','rt60'],help='Calculate only the selected material')
args=parser.parse_args()
args.output_dir.mkdir(parents=True,exist_ok=True)
args.summary_file.parent.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(PARENT/'scripts'))
from analytical_baseline import h_air, copper_cp

cfg=yaml.safe_load((ROOT/'config.yaml').read_text(encoding='utf-8'))
g=json.loads((ROOT/'materials'/'geometry_metadata.json').read_text(encoding='utf-8'))
oil=np.genfromtxt(ROOT/'materials'/'syltherm_800_saturated_liquid.csv',delimiter=',',names=True)
ambient=cfg['ambient_temperature_K']; initial=cfg['initial_temperature_K']; area=g['external_area_mm2']*1e-6
volume=g['oil']['volume_mm3']*1e-9; copper_mass=g['copper']['volume_mm3']*1e-9*8933
oil_density=float(np.interp(initial-273.15,oil['temperature_C'],oil['density_kg_m3']))
def oil_cp(T): return float(np.interp(T-273.15,oil['temperature_C'],oil['cp_J_kg_K']))
def oil_energy(T):
    knots=oil['temperature_C']+273.15
    return quad(oil_cp,ambient,T,points=[k for k in knots if ambient<k<T],epsabs=1e-6)[0]
def cu_energy(T): return quad(copper_cp,ambient,T,epsabs=1e-6)[0]
times=np.arange(0,cfg['duration_s']+1,cfg['output_interval_s'])
results={}
for name,rho,heat,energy in [('syltherm',oil_density,oil_cp,oil_energy),('rt60',cfg['rt60']['liquid_density_kg_m3'],pcm.effective_cp,pcm.enthalpy)]:
    if args.material and name != args.material:
        continue
    mass=volume*rho; initial_energy=mass*energy(initial)+copper_mass*cu_energy(initial)
    def rhs(t,y):
        T=y[0]; h,_=h_air(T)
        q=area*(h*(T-ambient)+cfg['emissivity']*5.670374419e-8*(T**4-ambient**4))
        return [-q/(mass*heat(T)+copper_mass*copper_cp(T)),q]
    sol=solve_ivp(rhs,(0,int(times[-1])),[initial,0],t_eval=times,rtol=1e-9,atol=1e-8,max_step=5)
    assert sol.success and len(sol.t)==121 and np.all(np.diff(sol.y[0])<=1e-6)
    actual=mass*energy(sol.y[0,-1])+copper_mass*cu_energy(sol.y[0,-1])
    residual=abs(initial_energy-actual-sol.y[1,-1])/initial_energy
    assert residual<2e-4, f'{name}: energy residual {residual}'
    with (args.output_dir/f'analytical_{name}.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.writer(f); writer.writerow(['time_s','lumped_temperature_C','material_energy_J','copper_energy_J','heat_loss_J','lumped_pcm_liquid_fraction'])
        for t,T,Q in zip(sol.t,*sol.y):
            writer.writerow([int(t),T-273.15,mass*energy(T),copper_mass*cu_energy(T),Q,pcm.latent_fraction(T) if name=='rt60' else ''])
    results[name]={'initial_density_kg_m3':rho,'material_mass_kg':mass,'material_initial_energy_J':mass*energy(initial),
                   'material_initial_latent_energy_J':mass*pcm.latent if name=='rt60' else 0,
                   'copper_initial_energy_J':copper_mass*cu_energy(initial),'energy_residual_relative':residual,
                   'temperature_C_at_10h':float(sol.y[0,-1]-273.15)}
args.summary_file.write_text(json.dumps(results,indent=2),encoding='utf-8')
print(json.dumps(results,indent=2))
