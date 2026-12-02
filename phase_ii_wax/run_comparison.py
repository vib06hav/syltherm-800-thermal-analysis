"""Sequential offline comparison. No result is considered verified until every gate passes."""
import argparse, importlib.util, json, os, re, shutil, sys, time, traceback
from datetime import datetime
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.integrate import cumulative_trapezoid
import yaml

ROOT=Path(__file__).resolve().parent
PARENT=ROOT.parent
sys.path.insert(0,str(ROOT/'scripts'))
sys.path.insert(0,str(PARENT/'scripts'))
import material_model as pcm
from analytical_baseline import h_air, copper_cp
spec=importlib.util.spec_from_file_location('previous_overnight',PARENT/'run_overnight.py')
old=importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
old.ROOT=ROOT
PYTHON=Path(sys.executable)
cfg=yaml.safe_load((ROOT/'config.yaml').read_text())
table=np.genfromtxt(ROOT/'materials'/'syltherm_800_saturated_liquid.csv',delimiter=',',names=True)
MESHES={'optimized':PARENT/'geometry'/'optimized_mesh_fluent.msh',
        'refined':PARENT/'geometry'/'refined_20261201_035807_531673_mesh_fluent.msh'}

def solve(folder, material, mesh, label, duration, dt, cadence, checkpoint=0, fields=''):
    cmd=[PYTHON,ROOT/'scripts'/'comparison_worker.py','--material',material,'--mesh-file',mesh,
         '--run-dir',folder,'--label',label,'--duration',duration,'--dt',dt,'--interval',cadence,
         '--checkpoint',checkpoint,'--fields-at',fields]
    log=folder/f'{label}.log'
    old.run_child(cmd,log,label)
    return read_solve(folder,label,duration,dt,cadence)

def read_solve(folder,label,duration,dt,cadence):
    log=folder/f'{label}.log'
    d=pd.read_csv(folder/f'{label}.csv')
    if d.time_s.tolist()!=list(range(0,duration+1,cadence)): raise ValueError(f'{label}: incorrect output times')
    if not np.allclose(d.dt_s.to_numpy(),dt,rtol=0,atol=1e-9): raise ValueError(f'{label}: incorrect solver time step')
    if not np.isfinite(d.select_dtypes(include='number').to_numpy()).all(): raise ValueError(f'{label}: invalid numbers')
    text=log.read_text(encoding='utf-8',errors='replace')
    quality=re.search(r'^MESH_QUALITY (.+)$',text,re.MULTILINE)
    if not quality: raise ValueError(f'{label}: missing Fluent mesh quality report')
    d.attrs['mesh_quality']=json.loads(quality.group(1))
    n=round(duration/dt)
    if text.count('solution is converged')<n or len(re.findall(r'Flow time =',text))<n:
        raise ValueError(f'{label}: not all {n} steps show convergence')
    for ext in ('cas.h5','dat.h5'):
        f=folder/f'{label}_final.{ext}'
        if not f.is_file() or not f.stat().st_size: raise ValueError(f'{label}: missing {ext}')
    return d

def reuse_solve(source, destination, summary, material, variant, duration, dt, cadence):
    """Reuse only an individually passed check whose inputs and output still validate."""
    label=material+'_'+variant
    recorded=summary.get(material,{}).get(variant+'_screen')
    if not recorded: return None
    d=read_solve(source,label,duration,dt,cadence)
    checked=screen(d,label,material)
    if abs(checked['energy_error_fraction']-recorded['energy_error_fraction'])>1e-10:
        raise ValueError(f'{label}: saved screening result no longer matches its output')
    import h5py
    for ext,group in [('cas.h5','meshes/1'),('dat.h5','results/1')]:
        with h5py.File(source/f'{label}_final.{ext}','r') as f:
            if group not in f: raise ValueError(f'{label}: invalid saved native {ext}')
    for suffix in ('.csv','.log','_final.cas.h5','_final.dat.h5'):
        old.disk_check()
        shutil.copy2(source/f'{label}{suffix}',destination/f'{label}{suffix}')
    print(f'Reused passed verification {label} from {source}',flush=True)
    return d

def screen(d,name,material):
    for z in ('oil','copper'):
        m=d[f'{z}-mass'].to_numpy()
        if m[0]<=0 or np.ptp(m)/m[0]>=1e-4: raise ValueError(f'{name}: {z} mass drift')
        if abs(d[f'{z}-mean'].iloc[0]-348.15)>0.01: raise ValueError(f'{name}: initialization')
        if (np.diff(d[f'{z}-mean'])>0.01).any(): raise ValueError(f'{name}: mean-temperature rise')
        if d[f'{z}-max'].max()-348.15>0.1 or d[f'{z}-min'].min()<303.05: raise ValueError(f'{name}: temperature overshoot')
    q=-d.exterior_heat_W_into_domain.to_numpy().copy()
    q[0]=d['surface-area'].iloc[0]*(h_air(348.15)[0]*45+cfg['emissivity']*5.670374419e-8*(348.15**4-303.15**4))
    heat=float(np.trapezoid(q,d.time_s))
    drop=sum(float(d[f'{z}-mass'].iloc[0]*(d[f'{z}-enthalpy'].iloc[0]-d[f'{z}-enthalpy'].iloc[-1])) for z in ('oil','copper'))
    error=abs(drop-heat)/max(abs(heat),1e-20)
    if heat<=0 or drop<=0 or error>0.02: raise ValueError(f'{name}: energy error {error:.2%}')
    if material=='rt60':
        phase=d.pcm_liquid_fraction.to_numpy()
        if abs(phase[0]-1)>1e-7 or (np.diff(phase)>0.001).any() or phase.min() < -1e-8 or phase.max()>1+1e-8:
            raise ValueError(f'{name}: phase fraction bounds/monotonicity')
        if d.time_s.iloc[-1]>=36000 and phase[-1]>.01:
            raise ValueError(f'{name}: final PCM liquid fraction exceeds 0.01')
        # The PCM enthalpy drop must equal local sensible plus latent contributions.
        h_drop=d['oil-enthalpy'].iloc[0]-d['oil-enthalpy'].to_numpy()
        expected=pcm.cp*(d['oil-mean'].iloc[0]-d['oil-mean'].to_numpy())+pcm.latent*(1-phase)
        difference=float(np.max(np.abs(h_drop-expected)))
        if difference>max(100.,0.01*pcm.latent): raise ValueError(f'{name}: enthalpy / local phase mismatch: {difference} J/kg')
    else: difference=None
    return {'energy_error_fraction':error,'heat_loss_J':heat,'enthalpy_drop_J':drop,
            'max_phase_enthalpy_difference_J_kg':difference,'mesh_quality':d.attrs.get('mesh_quality')}

def compare(a,b,name,phase=False):
    x=a.merge(b,on='time_s',suffixes=('_a','_b'))
    if len(x)<2 or len(x)!=min(len(a),len(b)): raise ValueError(f'{name}: unmatched report times')
    diffs={c:float(np.max(np.abs(x[c+'_a']-x[c+'_b']))) for c in ('oil-mean','copper-mean')}
    if max(diffs.values())>1: raise ValueError(f'{name}: temperature difference {diffs}')
    if phase:
        diffs['liquid_fraction']=float(np.max(np.abs(x['pcm_liquid_fraction_a']-x['pcm_liquid_fraction_b'])))
        if diffs['liquid_fraction']>0.05: raise ValueError(f'{name}: phase difference exceeds 0.05')
    return diffs

def initial_energy(d, material):
    amb=cfg['ambient_temperature_K']; init=cfg['initial_temperature_K']
    cx=np.r_[amb,np.arange(300.,701.,50.)[(np.arange(300.,701.,50.)>amb)&(np.arange(300.,701.,50.)<init)],init]
    cu=float(d['copper-mass'].iloc[0])*float(np.trapezoid([copper_cp(t) for t in cx],cx))
    m=float(d['oil-mass'].iloc[0])
    if material=='rt60': sensible=m*pcm.cp*(init-amb); latent=m*pcm.latent
    else:
        tx=table['temperature_C']+273.15
        xs=np.r_[amb,tx[(tx>amb)&(tx<init)],init]
        sensible=m*float(np.trapezoid(np.interp(xs,tx,table['cp_J_kg_K']),xs)); latent=0.
    return sensible,latent,cu

def process(d, material):
    sensible,latent,cu=initial_energy(d,material)
    r=pd.DataFrame({'time_s':d.time_s,'time_minutes':d.time_s/60,'time_hours':d.time_s/3600,
        'material_temperature_C':d['oil-mean']-273.15,'copper_temperature_C':d['copper-mean']-273.15,
        'material_min_C':d['oil-min']-273.15,'material_max_C':d['oil-max']-273.15,
        'temperature_drop_K':348.15-d['oil-mean']})
    r['material_remaining_J']=sensible+latent+d['oil-mass'].iloc[0]*(d['oil-enthalpy']-d['oil-enthalpy'].iloc[0])
    r['material_retained_percent']=100*r.material_remaining_J/(sensible+latent)
    r['material_remaining_J_per_m3']=r.material_remaining_J/float(d['oil-volume'].iloc[0])
    r['material_remaining_J_per_kg']=r.material_remaining_J/float(d['oil-mass'].iloc[0])
    r['copper_remaining_J']=cu+d['copper-mass'].iloc[0]*(d['copper-enthalpy']-d['copper-enthalpy'].iloc[0])
    r['system_remaining_J']=r.material_remaining_J+r.copper_remaining_J
    r['system_retained_percent']=100*r.system_remaining_J/(sensible+latent+cu)
    q=-d.exterior_heat_W_into_domain.to_numpy().copy()
    q[0]=d['surface-area'].iloc[0]*(h_air(348.15)[0]*45+cfg['emissivity']*5.670374419e-8*(348.15**4-303.15**4))
    r['integrated_heat_loss_J']=cumulative_trapezoid(q,d.time_s,initial=0)
    if material=='rt60':
        r['derived_volume_mean_liquid_fraction']=d.pcm_liquid_fraction
        r['derived_volume_mean_solid_fraction']=1-d.pcm_liquid_fraction
        r['latent_remaining_J']=latent*d.pcm_liquid_fraction
        r['latent_released_J']=latent-r.latent_remaining_J
    return r,{'initial_material_sensible_J':sensible,'initial_material_latent_J':latent,
              'initial_copper_J':cu,'material_mass_kg':float(d['oil-mass'].iloc[0]),
              'internal_volume_m3':float(d['oil-volume'].iloc[0]),
              'initial_material_energy_J_per_m3':(sensible+latent)/float(d['oil-volume'].iloc[0]),
              'initial_material_energy_J_per_kg':(sensible+latent)/float(d['oil-mass'].iloc[0])}

def outputs(folder, frames, summary):
    processed={}
    for mat,d in frames.items():
        r,meta=process(d,mat); summary[mat]['results']=meta
        rows=r[r.time_s%300==0]
        if rows.time_s.tolist()!=list(range(0,36001,300)): raise ValueError(f'{mat}: missing 300-second observations')
        rows.to_csv(folder/f'{mat}_temperature_300s.csv',index=False)
        processed[mat]=r
        baseline=pd.read_csv(folder/f'analytical_{mat}.csv')
        fig,ax=plt.subplots(constrained_layout=True)
        ax.plot(r.time_s/60,r.material_temperature_C,label='Fluent material mean')
        ax.plot(r.time_s/60,r.copper_temperature_C,label='Fluent copper mean')
        ax.plot(baseline.time_s/60,baseline.lumped_temperature_C,'--',label='Lumped analytical')
        ax.set(xlabel='Time (min)',ylabel='Temperature (°C)',title=mat+' cooling')
        ax.grid(alpha=.25); ax.legend(); fig.savefig(folder/f'{mat}_cooling.png',dpi=180); plt.close(fig)
        temp=r.material_temperature_C.to_numpy()
        meta['threshold_first_report_s']={str(t): next((int(s) for s,v in zip(r.time_s,temp) if v<=t),None) for t in (60,55,50,40)}
        meta['initial_temperature_C']=float(temp[0]); meta['final_temperature_C']=float(temp[-1]); meta['final_system_remaining_J']=float(r.system_remaining_J.iloc[-1])
        if mat=='rt60':
            meta['initial_liquid_fraction']=float(r.derived_volume_mean_liquid_fraction.iloc[0])
            meta['final_liquid_fraction']=float(r.derived_volume_mean_liquid_fraction.iloc[-1])
            meta['solidification_onset_first_report_s']=next((int(s) for s,v in zip(r.time_s,r.derived_volume_mean_liquid_fraction) if v<=.99),None)
            meta['solidification_completion_first_report_s']=next((int(s) for s,v in zip(r.time_s,r.derived_volume_mean_liquid_fraction) if v<=.01),None)
    b=processed['rt60']
    if 'syltherm' in processed:
        a=processed['syltherm']
        a[a.time_s%300==0].merge(b[b.time_s%300==0],on='time_s',suffixes=('_syltherm','_rt60')).to_csv(folder/'comparative_300s.csv',index=False)
    for field,title,ylabel,early in [('material_temperature_C','Cooling','Temperature (°C)',False),('material_temperature_C','Early cooling','Temperature (°C)',True),('system_remaining_J','System energy remaining','Energy (J)',False),('system_retained_percent','System energy retained','Initial energy retained (%)',False)]:
        fig,ax=plt.subplots(constrained_layout=True)
        for mat,r in processed.items(): ax.plot(r.time_s/60,r[field],label=mat)
        ax.set(xlabel='Time (min)',ylabel=ylabel,title=title); ax.grid(alpha=.25); ax.legend()
        if early: ax.set_xlim(0,30)
        fig.savefig(folder/(title.lower().replace(' ','_')+'.png'),dpi=180); plt.close(fig)
    for field,title,ylabel in [('derived_volume_mean_liquid_fraction','Derived PCM liquid fraction','Liquid fraction'),('latent_released_J','PCM latent energy released','Energy (J)')]:
        fig,ax=plt.subplots(constrained_layout=True); ax.plot(b.time_s/60,b[field]); ax.grid(alpha=.25)
        ax.set(xlabel='Time (min)',ylabel=ylabel,title=title); fig.savefig(folder/(field+'.png'),dpi=180); plt.close(fig)


def main():
    p=argparse.ArgumentParser(); p.add_argument('--smoke',action='store_true')
    p.add_argument('--verify-only',action='store_true')
    p.add_argument('--wax-only',action='store_true',help='Run RT60 only; do not simulate Syltherm')
    p.add_argument('--reuse-verification',type=Path,help='Reuse individually passed checks from this previous run')
    args=p.parse_args()
    runs=ROOT/'runs'; runs.mkdir(exist_ok=True)
    folder=runs/(datetime.now().strftime('%Y%m%d_%H%M%S_%f')+('_smoke' if args.smoke else ('_wax' if args.wax_only else '_comparison'))); folder.mkdir()
    summary={'status':'running','smoke':args.smoke,'run_directory':str(folder),'criteria':{'temperature_difference_K':1,'phase_fraction_difference':0.05,'energy_relative':0.02,'mass_relative':0.0001,'overshoot_K':0.1}}
    summary['mode']='rt60_only' if args.wax_only else 'comparison'
    materials=('rt60',) if args.wax_only else ('syltherm','rt60')
    lock=None
    try:
        import msvcrt
        lock=(runs/'.comparison.lock').open('a+b'); lock.seek(0); lock.write(b'0'); lock.flush(); lock.seek(0)
        try: msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError: lock.close(); lock=None; raise RuntimeError('Another comparison pipeline holds the lock')
        summary['disk_free_initial_bytes']=old.disk_check()
        summary['memory_available_initial_bytes']=old.memory_available()
        summary['logical_cpu_count']=os.cpu_count()
        if summary['memory_available_initial_bytes'] < (512 if args.smoke else 2048)*1024**2: raise RuntimeError('Insufficient available memory')
        exe=Path(os.environ.get('AWP_ROOT261',r'C:\Program Files\ANSYS Inc\ANSYS Student\v261'))/'fluent'/'ntbin'/'win64'/'fluent.exe'
        if not exe.is_file(): raise FileNotFoundError(exe)
        if (cfg['initial_temperature_K'],cfg['ambient_temperature_K'],cfg['duration_s'],cfg['output_interval_s'],cfg['emissivity']) != (348.15,303.15,36000,300,0.8):
            raise ValueError('This screened comparison requires the specified 75 °C, 30 °C, 36000 s, 300 s and emissivity 0.8 configuration')
        sources=[*MESHES.values(),ROOT/'config.yaml',ROOT/'run_comparison.py',ROOT/'run_comparison.bat',
                 *sorted((ROOT/'scripts').glob('*.py')),ROOT/'materials'/'syltherm_800_saturated_liquid.csv',
                 ROOT/'materials'/'geometry_metadata.json', PARENT/'config.yaml',PARENT/'run_overnight.py',
                 PARENT/'scripts'/'analytical_baseline.py',PARENT/'scripts'/'overnight_contour.py',PARENT/'scripts'/'verify_checkpoint.py',
                 PARENT/'geometry'/'prepared_metadata.json',PARENT/'materials'/'syltherm_800_saturated_liquid.csv']
        for path in sources:
            if not path.is_file(): raise FileNotFoundError(path)
            old.INPUT_HASHES[path]=old.digest(path)
        summary['input_sha256']={str(k):v for k,v in old.INPUT_HASHES.items()}
        previous=None; reuse_dir=None
        if args.reuse_verification:
            reuse_dir=args.reuse_verification.resolve()
            previous=json.loads((reuse_dir/'summary.json').read_text(encoding='utf-8'))
            required=[*MESHES.values(),ROOT/'config.yaml',ROOT/'scripts'/'comparison_worker.py',
                      ROOT/'scripts'/'material_model.py',ROOT/'materials'/'syltherm_800_saturated_liquid.csv',
                      PARENT/'config.yaml',PARENT/'scripts'/'analytical_baseline.py',
                      PARENT/'geometry'/'prepared_metadata.json',PARENT/'materials'/'syltherm_800_saturated_liquid.csv']
            for path in required:
                if previous.get('input_sha256',{}).get(str(path))!=old.INPUT_HASHES[path]:
                    raise ValueError(f'Cannot reuse verification: changed or unrecorded input {path}')
            summary['reused_checks_from']=str(reuse_dir)
        old.run_child([PYTHON,ROOT/'scripts'/'check_material.py','--output-file',folder/'material_checks.json'],folder/'material_check.log','material check')
        analytical_cmd=[PYTHON,ROOT/'scripts'/'analytical_comparison.py','--output-dir',folder,'--summary-file',folder/'analytical_summary.json']
        if args.wax_only: analytical_cmd += ['--material','rt60']
        old.run_child(analytical_cmd,folder/'analytical.log','analytical baseline')
        old.run_child([PYTHON,ROOT/'scripts'/'analytical_sensitivity.py',folder/'analytical_sensitivity.csv'],folder/'sensitivity.log','analytical parameter sensitivity')
        old.run_child([PYTHON,ROOT/'scripts'/'check_fluent.py',folder],folder/'license.log','license check')
        if args.smoke:
            for material in materials:
                d=solve(folder,material,MESHES['refined'],material+'_smoke',10,1,10,10,'0' if material=='rt60' else '')
                summary[material]=screen(d,material+'_smoke',material)
                old.validate_checkpoint(folder,material+'_smoke',10)
            old.run_child([PYTHON,PARENT/'scripts'/'verify_checkpoint.py',folder/'rt60_smoke_checkpoint_00010.cas.h5',10],folder/'checkpoint_restore.log','restore PCM checkpoint')
            summary['status']='smoke_passed'
        else:
            frames={}
            for mat in materials:
                summary[mat]={}; phase=mat=='rt60'
                variants=[('refined',MESHES['refined'],5,10),('optimized',MESHES['optimized'],5,10),('time',MESHES['refined'],2.5,10),('convection',MESHES['refined'],5,5)]
                tests={}
                for label,mesh,dt,cadence in variants:
                    key=mat+'_'+label
                    tests[label]=reuse_solve(reuse_dir,folder,previous,mat,label,1800,dt,cadence) if previous else None
                    if tests[label] is None:
                        tests[label]=solve(folder,mat,mesh,key,1800,dt,cadence)
                    summary[mat][label+'_screen']=screen(tests[label],key,mat)
                if phase and (tests['refined'].pcm_liquid_fraction.iloc[0]<.99 or tests['refined'].pcm_liquid_fraction.iloc[-1]>.01):
                    raise ValueError('PCM verification did not cover both onset and completion at 1800 s')
                for label in ('optimized','time','convection'):
                    summary[mat][label+'_difference']=compare(tests['refined'],tests[label],mat+' '+label,phase)
            summary['verification_passed']=True
            if args.verify_only:
                summary['status']='verification_passed'
            else:
              for mat in materials:
                  key=mat+'_production'
                  frames[mat]=solve(folder,mat,MESHES['refined'],key,36000,5,10,1800,'300,600,900,1200,1500,1800' if mat=='rt60' else '')
                  summary[mat]['production_screen']=screen(frames[mat],key,mat)
                  for sec in range(1800,36001,1800): old.validate_checkpoint(folder,key,sec)
                  old.run_child([PYTHON,PARENT/'scripts'/'verify_checkpoint.py',folder/f'{key}_final.cas.h5',36000],folder/f'{key}_reopen.log',f'{key} native reopen')
                  for sec in (1800,36000):
                      old.run_child([PYTHON,PARENT/'scripts'/'overnight_contour.py',folder,key,sec],folder/f'{key}_contour_{sec}.log',f'{key} contour {sec}')
                      (folder/f'contour_{sec}.png').rename(folder/f'{key}_contour_{sec}.png')
              outputs(folder,frames,summary)
              old.run_child([PYTHON,ROOT/'scripts'/'phase_contours.py',folder],folder/'phase_contours.log','derived phase contours')
              summary['status']='numerical_checks_passed'
              (folder/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
              old.run_child([PYTHON,ROOT/'scripts'/('package_wax.py' if args.wax_only else 'package_results.py'),folder],folder/'packaging.log','faculty packaging')
              summary['status']='success'
    except BaseException as exc:
        summary['status']='failed'; summary['error']=str(exc); summary['traceback']=traceback.format_exc(); print(summary['traceback'],flush=True)
    finally:
        if lock is not None: lock.seek(0); msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1); lock.close()
        summary['stage_stats']=old.STAGE_STATS; summary['finished']=datetime.now().isoformat(timespec='seconds')
        (folder/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
        (folder/'STATUS.md').write_text('# Comparative run status\n\n'+summary['status']+'\n\nFixed-density conduction-only reference; no internal flow, shrinkage, pressure safety or experimental validation. RT60 phase fraction is derived from cell temperature and assumed enthalpy. See summary.json and logs.\n',encoding='utf-8')
        print(f"Status {summary['status']}: {folder}",flush=True)
    return 0 if summary['status'] in ('success','smoke_passed','verification_passed') else 1

if __name__=='__main__': sys.exit(main())
