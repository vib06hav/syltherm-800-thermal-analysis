"""RT60 idealized cooling enthalpy: sensible cp plus one latent contribution."""
from pathlib import Path
import numpy as np
import yaml

ROOT=Path(__file__).resolve().parents[1]
cfg=yaml.safe_load((ROOT/'config.yaml').read_text(encoding='utf-8'))
p=cfg['rt60']; cp=p['specific_heat_J_kgK']; lo=p['solidus_C']+273.15; hi=p['liquidus_C']+273.15
edge=p['edge_width_K']; latent=p['storage_53_68_J_kg']-cp*(68-53)
assert latent>0 and edge>0 and hi>lo
# Symmetric linear ramps add one edge width to the area of the plateau.
peak=latent/(hi-lo+edge)
T=np.array([273.15,lo-edge,lo,hi,hi+edge,373.15])
CP=np.array([cp,cp,cp+peak,cp+peak,cp,cp])

def effective_cp(temp):
    return float(np.interp(temp,T,CP))

def sensible_enthalpy(temp):
    return cp*(temp-cfg['ambient_temperature_K'])

def latent_fraction(temp):
    if temp<=lo-edge: return 0.0
    if temp>=hi+edge: return 1.0
    pts=np.r_[lo-edge,T[(T>lo-edge)&(T<temp)],temp]
    return float(np.trapezoid(np.interp(pts,T,CP)-cp,pts)/latent)

def latent_fraction_array(temp):
    """Cell-wise integral of the latent part of the piecewise-linear cp."""
    x=np.asarray(temp, dtype=float)
    a=np.clip(x-(lo-edge), 0.0, edge)
    b=np.clip(x-lo, 0.0, hi-lo)
    c=np.clip(x-hi, 0.0, edge)
    return (peak*(a*a/(2*edge)+b+c-c*c/(2*edge)))/latent

def enthalpy(temp):
    return sensible_enthalpy(temp)+latent*latent_fraction(temp)

def fluent_points():
    return [{'item':float(t),'value':float(v)} for t,v in zip(T,CP)]

if __name__=='__main__':
    assert abs(enthalpy(341.15)-enthalpy(326.15)-160000)<1e-6
    assert abs(latent_fraction(lo-edge))<1e-12 and abs(latent_fraction(hi+edge)-1)<1e-12
    assert abs(latent-130000)<1e-9
    print(f'RT60 latent={latent:.0f} J/kg; heat capacity integrated over 53–68 C = {enthalpy(341.15)-enthalpy(326.15):.3f} J/kg')
