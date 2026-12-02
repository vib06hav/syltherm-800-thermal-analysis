"""Analytical parameter sensitivity, not Fluent results."""
import csv, json, sys
from pathlib import Path
import numpy as np
from scipy.integrate import solve_ivp
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts')); sys.path.insert(0,str(ROOT.parent/'scripts'))
import material_model as m
from analytical_baseline import h_air,copper_cp
out=Path(sys.argv[1]); g=json.loads((ROOT/'materials'/'geometry_metadata.json').read_text())
area=g['external_area_mm2']*1e-6; mass=g['oil']['volume_mm3']*1e-9*770
cu=g['copper']['volume_mm3']*1e-9*8933; amb=303.15
rows=[]
for latent,eps in [(118000,.8),(130000,.8),(142000,.8),(130000,.7),(130000,.9)]:
    def rhs(t,y):
        T=float(y[0]); h,_=h_air(T)
        q=area*(h*(T-amb)+eps*5.670374419e-8*(T**4-amb**4))
        cp=m.cp+(m.effective_cp(T)-m.cp)*latent/m.latent
        return [-q/(mass*cp+cu*copper_cp(T))]
    sol=solve_ivp(rhs,[0,36000],[348.15],rtol=1e-8,atol=1e-8,max_step=5,dense_output=True)
    if not sol.success: raise RuntimeError(sol.message)
    for sec in range(0,36001,300): rows.append((latent,eps,sec,float(sol.sol(sec)[0]-273.15)))
with out.open('w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['assumed_latent_J_kg','assumed_emissivity','time_s','analytical_temperature_C']); w.writerows(rows)
