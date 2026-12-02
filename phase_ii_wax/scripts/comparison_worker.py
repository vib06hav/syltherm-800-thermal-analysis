"""Isolated Fluent solve worker; called sequentially by run_overnight.py."""
import argparse
import csv
import json
import os
import re
import shutil
import time
from pathlib import Path

import numpy as np
import yaml
import ansys.fluent.core as pyfluent
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
from analytical_baseline import h_air, copper_cp
import material_model as pcm

ROOT = Path(__file__).resolve().parents[1]
cfg = yaml.safe_load((ROOT/'config.yaml').read_text(encoding='utf-8'))
initial = float(cfg['initial_temperature_K'])
ambient = float(cfg['ambient_temperature_K'])
# h_air is shared with the original validated study and uses its 303.15 K ambient.
if abs(ambient-303.15)>1e-9:
    raise ValueError('The shared convection correlation requires a 303.15 K ambient')
parser = argparse.ArgumentParser()
parser.add_argument('--material', choices=['syltherm','rt60'], required=True)
parser.add_argument('--mesh-file', type=Path, required=True)
parser.add_argument('--run-dir', type=Path, required=True)
parser.add_argument('--duration', type=int, default=10)
parser.add_argument('--dt', type=float, default=1)
parser.add_argument('--later-dt', type=float)
parser.add_argument('--switch-at', type=int, default=600)
parser.add_argument('--interval', type=int, default=10)
parser.add_argument('--checkpoint', type=int, default=0)
parser.add_argument('--label', required=True)
parser.add_argument('--fields-at', default='', help='Comma-separated seconds for local PCM field exports')
args = parser.parse_args()
args.run_dir = args.run_dir.resolve()
args.mesh_file = args.mesh_file.resolve()
field_times = {int(x) for x in args.fields_at.split(',') if x}
assert args.label.isidentifier() and 0 < args.duration <= 36000 and args.interval > 0
assert args.duration % args.interval == 0 and abs(args.interval/args.dt-round(args.interval/args.dt)) < 1e-9
assert args.later_dt is None or (args.switch_at % args.interval == 0 and abs(args.interval/args.later_dt-round(args.interval/args.later_dt)) < 1e-9)
assert args.checkpoint == 0 or args.checkpoint % args.interval == 0
args.run_dir.mkdir(parents=True, exist_ok=True)
out = args.run_dir/f'{args.label}.csv'
assert not out.exists(), f'Refusing to overwrite {out}'
table = np.genfromtxt(ROOT/'materials'/'syltherm_800_saturated_liquid.csv', delimiter=',', names=True)
def points(field):
    return [{'item': float(t+273.15), 'value': float(v)} for t,v in zip(table['temperature_C'], table[field])]

os.environ.setdefault('AWP_ROOT261', r'C:\Program Files\ANSYS Inc\ANSYS Student\v261')
s = None
try:
    s = pyfluent.launch_fluent(product_version='26.1', mode='solver', dimension=3, precision='double',
                               processor_count=cfg['execution']['processor_count'], ui_mode='no_gui',
                               start_timeout=180, cwd=str(args.run_dir))
    st = s.settings
    st.file.read_mesh(file_name=str(args.mesh_file))
    st.setup.models.energy.enabled.set_state(True)
    st.setup.models.viscous.model.set_state('laminar')
    st.setup.general.solver.time.set_state('unsteady-1st-order')
    st.solution.controls.equations.set_state({'flow': False})
    m = st.setup.materials
    m.database.copy_by_name(type='fluid', name='air', new_name='syltherm-reference')
    oil = m.fluid['syltherm-reference']
    oil.density.set_state({'option': 'value', 'value': float(np.interp(initial-273.15, table['temperature_C'], table['density_kg_m3'])) if args.material == 'syltherm' else float(cfg['rt60']['liquid_density_kg_m3'])})
    for prop, field in [('specific_heat','cp_J_kg_K'), ('thermal_conductivity','conductivity_W_m_K'), ('viscosity','dynamic_viscosity_Pa_s')]:
        getattr(oil, prop).set_state({'option':'piecewise-linear', 'piecewise_linear':
            {'function_of':'temperature', 'data_points':points(field)}})
    if args.material == 'rt60':
        oil.specific_heat.set_state({'option':'piecewise-linear', 'piecewise_linear': {'function_of':'temperature','data_points':pcm.fluent_points()}})
        oil.thermal_conductivity.set_state({'option':'value','value':float(cfg['rt60']['conductivity_W_mK'])})
    m.database.copy_by_name(type='solid', name='aluminum', new_name='copper-reference')
    cp_points = [{'item': float(t), 'value': float(copper_cp(t))} for t in range(300, 701, 50)]
    m.solid['copper-reference'].set_state({'chemical_formula': 'cu', 'density': {'value': 8933}, 'thermal_conductivity': {'value': 401},
        'specific_heat': {'option':'piecewise-linear','piecewise_linear':{'function_of':'temperature','data_points':cp_points}}})
    st.setup.cell_zone_conditions.fluid['oil'].general.material.set_state('syltherm-reference')
    st.setup.cell_zone_conditions.solid['copper'].general.material.set_state('copper-reference')
    wall = st.setup.boundary_conditions.wall['exterior'].thermal
    wall.set_state({'thermal_condition':'Mixed', 'heat_transfer_coeff': h_air(initial)[0],
                    'free_stream_temp':ambient,'external_emissivity':float(cfg['emissivity']),'ext_rad_temperature':ambient})
    coupled = st.setup.boundary_conditions.wall['oil-copper'].thermal.get_state()
    assert coupled['thermal_condition'] == 'Coupled' and coupled['wall_thickness']['value'] == 0
    reports = st.solution.report_definitions
    for name, kind, zone, field in [('oil-mean','volume-average','oil','temperature'),
        ('copper-mean','volume-average','copper','temperature'),('oil-min','volume-min','oil','temperature'),
        ('oil-max','volume-max','oil','temperature'),('copper-min','volume-min','copper','temperature'),
        ('copper-max','volume-max','copper','temperature'),('oil-mass','volume-mass','oil',None),
        ('oil-volume','volume-zonevol','oil',None),('copper-mass','volume-mass','copper',None),
        ('oil-enthalpy','volume-massavg','oil','enthalpy'),('copper-enthalpy','volume-massavg','copper','enthalpy')]:
        reports.volume.create(name)
        state={'report_type':kind,'cell_zones':[zone]}
        if field: state['field']=field
        reports.volume[name].set_state(state)
    reports.surface.create('surface-temperature')
    reports.surface['surface-temperature'].set_state({'report_type':'surface-areaavg','field':'temperature','surface_names':['exterior']})
    reports.surface.create('surface-area')
    reports.surface['surface-area'].set_state({'report_type':'surface-area','surface_names':['exterior']})
    for name, kind, field in [('quality-min','volume-min','orthogonal-quality'),('skew-max','volume-max','cell-equiangle-skew')]:
        reports.volume.create(name)
        reports.volume[name].set_state({'report_type':kind,'field':field,'cell_zones':['oil','copper']})
    names=['oil-mean','copper-mean','oil-min','oil-max','copper-min','copper-max','oil-mass','oil-volume','copper-mass','oil-enthalpy','copper-enthalpy','surface-temperature','surface-area']
    init=st.solution.initialization
    init.defaults.set_state({'temperature':initial})
    init.standard_initialize()
    quality = reports.compute(report_defs=['quality-min','skew-max'])
    print('MESH_QUALITY',json.dumps(quality),flush=True)
    assert all(np.isfinite(v[0]) for d in quality for v in d.values())
    assert next(d['quality-min'][0] for d in quality if 'quality-min' in d) > 0
    def observe(t):
        result=reports.compute(report_defs=names)
        state = {k: v[0] for d in result for k,v in d.items()}
        fluxfile = args.run_dir/f'{args.label}_flux_{t:05d}.txt'
        st.results.report.fluxes.heat_transfer(zones=['exterior'],write_to_file=True,file_name=str(fluxfile))
        match = re.search(r'^\s*exterior\s+([-+0-9.eE]+)',fluxfile.read_text(),re.MULTILINE)
        if not match: raise RuntimeError(f'Cannot parse native flux report: {fluxfile}')
        state['exterior_heat_W_into_domain'] = float(match.group(1))
        if args.material == 'rt60':
            # Read every cell and volume; averaging a transformed mean would be wrong.
            sv = s.fields.solution_variable_data
            temperature = sv.get_data(variable_name='SV_T', zone_names=['oil'])['oil']
            volume = sv.get_data(variable_name='SV_VOLUME', zone_names=['oil'])['oil']
            if len(temperature) != len(volume) or not np.all(volume > 0):
                raise RuntimeError('Cannot align local cell temperatures and volumes')
            if abs(float(np.average(temperature,weights=volume))-state['oil-mean'])>1e-5:
                raise RuntimeError('Cell arrays do not reproduce Fluent volume-average temperature')
            fraction = pcm.latent_fraction_array(temperature)
            state['pcm_liquid_fraction'] = float(np.average(fraction, weights=volume))
            if t in field_times:
                coords = sv.get_data(variable_name='SV_CENTROID', zone_names=['oil'])['oil'].reshape((-1,3))
                if len(coords) != len(temperature):
                    raise RuntimeError('Cannot align PCM centroids and temperatures')
                np.savez_compressed(args.run_dir/f'{args.label}_field_{t:05d}.npz',
                                    coordinates_m=coords,temperature_K=temperature,
                                    liquid_fraction=fraction,volume_m3=volume)
        else:
            state['pcm_liquid_fraction'] = 0.0
        return state
    state=observe(0)
    assert abs(state['oil-mean']-initial)<0.01 and abs(state['copper-mean']-initial)<0.01
    print('MATERIAL', oil.get_state(), flush=True)
    print('COPPER', m.solid['copper-reference'].get_state(), flush=True)
    print('COUPLED', coupled, 'EXTERIOR', wall.get_state(), flush=True)
    run=st.solution.run_calculation
    run.transient_controls.max_iter_per_time_step.set_state(30)
    start=time.monotonic()
    if args.checkpoint:
        st.file.write_case_data(file_name=str(args.run_dir/f'{args.label}_checkpoint_00000'))
    with out.open('x',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=['time_s']+names+['exterior_heat_W_into_domain','pcm_liquid_fraction','h_W_m2K','dt_s']); writer.writeheader()
        for t in range(0,args.duration+1,args.interval):
            h=h_air(state['surface-temperature'])[0]
            dt = args.later_dt if args.later_dt is not None and t >= args.switch_at else args.dt
            writer.writerow({'time_s':t,**state,'h_W_m2K':h,'dt_s':dt}); f.flush()
            if args.checkpoint and t and t % args.checkpoint == 0:
                if shutil.disk_usage(ROOT).free < 10*1024**3: raise RuntimeError('Less than 10 GiB free before checkpoint')
                st.file.write_case_data(file_name=str(args.run_dir/f'{args.label}_checkpoint_{t:05d}'))
            if t == args.duration: break
            if shutil.disk_usage(ROOT).free < 10*1024**3: raise RuntimeError('Less than 10 GiB free: stopping')
            wall.heat_transfer_coeff.value.set_state(h)
            run.transient_controls.time_step_size.set_state(dt)
            run.transient_controls.time_step_count.set_state(round(args.interval/dt))
            run.calculate()
            state=observe(t+args.interval)
    print('SOLVE WALL SECONDS',time.monotonic()-start,flush=True)
    st.file.write_case_data(file_name=str(args.run_dir/f'{args.label}_final'))
finally:
    if s is not None: s.exit()
