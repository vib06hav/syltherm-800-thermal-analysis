"""Offline, fail-closed orchestration for the conduction-only Fluent study."""
from __future__ import annotations
import argparse
import ctypes
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import yaml
import h5py
import psutil

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'scripts'))
from analytical_baseline import h_air, oil_cp, copper_cp, data as oil_table, ta, t0

MIN_DISK = 10 * 1024**3
TIME_TOL = 1.0
MESH_TOL = 1.0
OVER_TOL = 0.1
ENERGY_TOL = 0.02
MASS_TOL = 0.0001
PYTHON = Path(sys.executable)
INPUT_HASHES = {}
STAGE_STATS = {}

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()

def inputs_unchanged():
    for path,expected in INPUT_HASHES.items():
        if not path.is_file() or digest(path)!=expected:
            raise RuntimeError(f'Input changed during run: {path}')

class MemoryStatus(ctypes.Structure):
    _fields_ = [('dwLength',ctypes.c_ulong),('dwMemoryLoad',ctypes.c_ulong),
                ('ullTotalPhys',ctypes.c_ulonglong),('ullAvailPhys',ctypes.c_ulonglong),
                ('ullTotalPageFile',ctypes.c_ulonglong),('ullAvailPageFile',ctypes.c_ulonglong),
                ('ullTotalVirtual',ctypes.c_ulonglong),('ullAvailVirtual',ctypes.c_ulonglong),
                ('ullAvailExtendedVirtual',ctypes.c_ulonglong)]

def memory_available():
    stat=MemoryStatus(); stat.dwLength=ctypes.sizeof(stat)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
        raise OSError('Cannot query Windows memory')
    return stat.ullAvailPhys

def disk_check():
    free=shutil.disk_usage(ROOT).free
    if free < MIN_DISK: raise RuntimeError(f'Disk below 10 GiB: {free} bytes free')
    return free

def wait_for_fluent_release(timeout=180):
    deadline=time.monotonic()+timeout
    while True:
        names=[]
        for proc in psutil.process_iter(['name']):
            name=(proc.info.get('name') or '').lower()
            if name in ('fluent.exe','cx2610.exe','fl2610.exe'): names.append(name)
        if not names: return
        disk_check()
        if time.monotonic()>deadline:
            raise RuntimeError(f'Fluent processes still active after {timeout}s: {names}; refusing overlapping sessions')
        time.sleep(2)

def run_child(cmd, log, stage):
    disk_check()
    inputs_unchanged()
    wait_for_fluent_release()
    print(f'[{datetime.now().isoformat(timespec="seconds")}] {stage}',flush=True)
    begin=time.monotonic(); peak_bytes=0
    with log.open('x',encoding='utf-8') as stream:
        proc=subprocess.Popen([str(x) for x in cmd],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL,env={**os.environ,'PYTHONUNBUFFERED':'1','PYTHONOPTIMIZE':'0'})
        last_size=-1; last_activity=time.monotonic()
        try:
            while proc.poll() is None:
                if shutil.disk_usage(ROOT).free < MIN_DISK:
                    raise RuntimeError('Disk fell below 10 GiB; stopping active child')
                measured=0
                for process in psutil.process_iter(['pid','name','memory_info']):
                    if process.info['pid']==proc.pid or (process.info.get('name') or '').lower() in ('fluent.exe','cx2610.exe','fl2610.exe'):
                        info=process.info.get('memory_info')
                        if info: measured += info.rss
                peak_bytes=max(peak_bytes,measured)
                size=log.stat().st_size
                if size != last_size: last_size=size; last_activity=time.monotonic()
                if time.monotonic()-last_activity > 1800:
                    raise RuntimeError('Child produced no log output for 30 minutes')
                time.sleep(2)
        except BaseException:
            proc.terminate()
            try: proc.wait(timeout=30)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()
            raise
        STAGE_STATS[stage]={'wall_seconds':time.monotonic()-begin,'sampled_process_working_set_peak_bytes':peak_bytes}
        if proc.returncode != 0: raise RuntimeError(f'{stage} failed with exit code {proc.returncode}; see {log}')
    wait_for_fluent_release()

def solve(folder, mesh, label, duration, dt, interval, checkpoint=0, later=None):
    cmd=[PYTHON,ROOT/'scripts'/'overnight_worker.py','--run-dir',folder,'--mesh-file',mesh,
         '--label',label,'--duration',duration,'--dt',dt,'--interval',interval,'--checkpoint',checkpoint]
    if later is not None: cmd += ['--later-dt',later,'--switch-at',600]
    log=folder/f'{label}.log'
    run_child(cmd,log,f'Fluent solve: {label}')
    df=pd.read_csv(folder/f'{label}.csv')
    if list(df.time_s) != list(range(0,duration+1,interval)):
        raise RuntimeError(f'{label}: missing or incorrect report times')
    if not np.isfinite(df.select_dtypes(include='number').to_numpy()).all():
        raise RuntimeError(f'{label}: non-finite result')
    # Fluent stops each time step at convergence or at its iteration limit.
    text=log.read_text(encoding='utf-8',errors='replace')
    expected=round(min(duration,600)/dt)
    if duration>600:
        expected += round((duration-600)/(later if later is not None else dt))
    if text.count('solution is converged') < expected or len(re.findall(r'Flow time =',text)) < expected:
        raise RuntimeError(f'{label}: not all {expected} time steps reported convergence')
    for ext in ('cas.h5','dat.h5'):
        f=folder/f'{label}_final.{ext}'
        if not f.is_file() or not f.stat().st_size: raise RuntimeError(f'Missing final file {f}')
    return df

def screen(df, name):
    oil=df['oil-mean'].to_numpy(); copper=df['copper-mean'].to_numpy()
    if abs(oil[0]-t0)>0.01 or abs(copper[0]-t0)>0.01: raise RuntimeError(f'{name}: wrong initialization')
    for zone in ('oil','copper'):
        m=df[f'{zone}-mass'].to_numpy()
        if m[0] <= 0: raise RuntimeError(f'{name}: invalid {zone} mass')
        if np.ptp(m)/m[0] >= MASS_TOL: raise RuntimeError(f'{name}: {zone} mass drift')
    if (np.diff(oil)>0.01).any() or (np.diff(copper)>0.01).any(): raise RuntimeError(f'{name}: unexpected mean temperature rise')
    overshoot=max(0.0,float(df['oil-max'].max()-t0),float(df['copper-max'].max()-t0))
    if overshoot > OVER_TOL: raise RuntimeError(f'{name}: sampled oil overshoot {overshoot:.6g} K exceeds {OVER_TOL} K')
    q=-df['exterior_heat_W_into_domain'].to_numpy().copy()
    q[0]=df['surface-area'].iloc[0]*(h_air(t0)[0]*(t0-ta)+0.8*5.670374419e-8*(t0**4-ta**4))
    Q=float(np.trapezoid(q,df.time_s))
    E=sum(float(df[f'{z}-mass'].iloc[0]) * float(df[f'{z}-enthalpy'].iloc[0]-df[f'{z}-enthalpy'].iloc[-1]) for z in ('oil','copper'))
    err=abs(Q-E)/max(abs(Q),1e-30)
    if Q<=0 or E<=0 or err>ENERGY_TOL: raise RuntimeError(f'{name}: energy balance difference {err:.3%}')
    return {'heat_loss_J':Q,'enthalpy_drop_J':E,'energy_relative_error':err,'oil_overshoot_K':overshoot}

def compare(a,b,name,tolerance):
    d=a.merge(b,on='time_s',suffixes=('_a','_b'))
    if len(d)!=len(a) or len(d)<2: raise RuntimeError(f'{name}: report-time mismatch')
    diff={f:float(np.max(np.abs(d[f'{f}_a']-d[f'{f}_b']))) for f in ('oil-mean','copper-mean')}
    if max(diff.values())>tolerance: raise RuntimeError(f'{name}: max differences {diff} K exceed {tolerance} K')
    return diff

def outputs(folder, df):
    rows=df[df.time_s%300==0]
    if list(rows.time_s)!=list(range(0,36001,300)): raise RuntimeError('Production did not produce exactly 121 requested times')
    rows.to_csv(folder/'temperature_300s.csv',index=False)
    fig,ax=plt.subplots(figsize=(7.2,4.5),constrained_layout=True)
    ax.plot(df.time_s/3600,df['oil-mean']-273.15,label='Fluent oil')
    ax.plot(df.time_s/3600,df['copper-mean']-273.15,label='Fluent copper')
    ax.set(xlabel='Time (h)',ylabel='Temperature (°C)',title='Conduction-only reference'); ax.grid(alpha=.25); ax.legend()
    fig.savefig(folder/'temperature.png',dpi=200); plt.close(fig)
    fig,ax=plt.subplots(figsize=(7.2,4.5),constrained_layout=True)
    ax.plot(df.time_s/3600,t0-df['oil-mean']); ax.set(xlabel='Time (h)',ylabel='Oil mean temperature drop (°C)'); ax.grid(alpha=.25)
    fig.savefig(folder/'temperature_drop.png',dpi=200); plt.close(fig)
    baseline=pd.read_csv(ROOT/'results'/'analytical_baseline.csv')
    fig,ax=plt.subplots(figsize=(7.2,4.5),constrained_layout=True)
    ax.plot(df.time_s/3600,df['oil-mean']-273.15,label='Fluent oil')
    ax.plot(baseline.time_s/3600,baseline.temperature_C,'--',label='Lumped analytical')
    ax.set(xlabel='Time (h)',ylabel='Temperature (°C)'); ax.grid(alpha=.25); ax.legend()
    fig.savefig(folder/'analytical_comparison.png',dpi=200); plt.close(fig)
    def piecewise_integral(x,y):
        knots=np.r_[ta,x[(x>ta)&(x<t0)],t0]
        return float(np.trapezoid(np.interp(knots,x,y),knots))
    oil_x=oil_table['temperature_C']+273.15
    copper_x=np.arange(300.,701.,50.)
    initial=(float(df['oil-mass'].iloc[0])*piecewise_integral(oil_x,oil_table['cp_J_kg_K'])+
             float(df['copper-mass'].iloc[0])*piecewise_integral(copper_x,np.array([copper_cp(x) for x in copper_x])))
    drop=sum(float(df[f'{zone}-mass'].iloc[0])*float(df[f'{zone}-enthalpy'].iloc[0]-df[f'{zone}-enthalpy'].iloc[-1]) for zone in ('oil','copper'))
    raw_fraction=(initial-drop)/initial
    # Cancellation near ambient is below meaningful numerical resolution; do not present it as an exact fraction.
    remaining=None if abs(raw_fraction)<1e-8 else raw_fraction
    return {'initial_oil_C':float(df['oil-mean'].iloc[0]-273.15), 'final_oil_C':float(df['oil-mean'].iloc[-1]-273.15),
            'temperature_drop_K':float(df['oil-mean'].iloc[0]-df['oil-mean'].iloc[-1]),
            'initial_sensible_energy_relative_to_ambient_J':initial,'remaining_fraction':remaining,
            'remaining_fraction_raw_estimate':raw_fraction,
            'remaining_fraction_note':'Below 1e-8: effectively zero at reporting resolution' if remaining is None else 'Piecewise material integration'}

def validate_checkpoint(folder, label, second):
    stem=folder/f'{label}_checkpoint_{second:05d}'
    case=Path(str(stem)+'.cas.h5'); data=Path(str(stem)+'.dat.h5')
    if not case.is_file() or not data.is_file(): raise RuntimeError(f'Incomplete checkpoint {stem}')
    with h5py.File(case,'r') as c, h5py.File(data,'r') as d:
        if 'meshes/1' not in c or 'results/1' not in d: raise RuntimeError(f'Invalid checkpoint {stem}')

def make_report(folder, summary):
    text=['# Offline Fluent run', '', f"Status: {summary['status']}", '',
          'Model: fixed-density, no internal flow; natural convection and radiation are approximate. Not a pressure-safety or buoyancy-resolved simulation.', '',
          'The 1 s and 2 s solver steps, and 5 s and 10 s convection update periods, were compared during the first 600 s only. Later-time accuracy and the actual sealed vessel require additional validation.', '',
          'Initial heat flux is calculated from the initialized boundary condition because the Fluent flux report before the first iteration is zero.', '',
          'The details, criteria, and measured errors are in summary.json; raw observations and solver logs are retained in this folder.', '',
          '```json', json.dumps(summary,indent=2), '```', '']
    (folder/'validation_report.md').write_text('\n'.join(text),encoding='utf-8')

def main():
    p=argparse.ArgumentParser(); p.add_argument('--smoke',action='store_true'); a=p.parse_args()
    if os.name!='nt': raise RuntimeError('This launcher requires Windows')
    root=ROOT/'overnight_runs'; root.mkdir(exist_ok=True)
    folder=root/(datetime.now().strftime('%Y%m%d_%H%M%S_%f') + ('_smoke' if a.smoke else '_overnight'))
    folder.mkdir()
    summary={'status':'running','smoke':a.smoke,'run_directory':str(folder),
             'model':'fixed-density conduction-only; no internal buoyancy, not pressure-safe',
             'criteria':{'mean_temperature_K':1.0,'sampled_overshoot_K':0.1,'energy_relative':0.02,'mass_relative':0.0001}}
    lock=None
    try:
        import msvcrt
        lock=(root/'.pipeline.lock').open('a+b')
        if lock.tell()==0: lock.write(b'0'); lock.flush()
        lock.seek(0)
        try: msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            lock.close(); lock=None
            raise RuntimeError('Another overnight pipeline holds the project lock')
        default_root=Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'ANSYS Inc'/'ANSYS Student'/'v261'
        exe=Path(os.environ.get('AWP_ROOT261',str(default_root)))/'fluent'/'ntbin'/'win64'/'fluent.exe'
        if not exe.is_file(): raise FileNotFoundError(f'Fluent 2026 R1 executable not found: {exe}')
        summary['disk_free_initial_bytes']=disk_check(); summary['ram_free_initial_bytes']=memory_available()
        if summary['ram_free_initial_bytes'] < (512 if a.smoke else 2048)*1024**2:
            raise RuntimeError('Insufficient available RAM: need 2 GiB for overnight verification (0.5 GiB for smoke)')
        sources=['config.yaml','materials/syltherm_800_saturated_liquid.csv','scripts/analytical_baseline.py',
                 'scripts/overnight_worker.py','scripts/mesh_debug.py','scripts/convert_debug_mesh.py',
                 'scripts/overnight_contour.py','run_overnight.py','requirements.txt','geometry/sealed_copper_oil.brep',
                 'geometry/optimized_mesh_fluent.msh','geometry/debug_mesh_fluent.msh','results/analytical_baseline.csv']
        for name in sources:
            path=ROOT/name
            if not path.is_file(): raise FileNotFoundError(f'Required input missing: {path}')
            INPUT_HASHES[path]=digest(path)
        summary['input_sha256']={str(p.relative_to(ROOT)):h for p,h in INPUT_HASHES.items()}
        run_child([PYTHON,ROOT/'scripts'/'check_fluent.py'],folder/'license_check.log','Licensed Fluent launch')
        if a.smoke:
            df=solve(folder,ROOT/'geometry'/'debug_mesh_fluent.msh','smoke',10,1,10,10)
            validate_checkpoint(folder,'smoke',10)
            run_child([PYTHON,ROOT/'scripts'/'verify_checkpoint.py',folder/'smoke_checkpoint_00010.cas.h5',10],folder/'restore_test.log','Restore smoke checkpoint')
            summary.update(status='smoke_passed',records=len(df),note='Smoke test only: no production or verification gate run')
        else:
            label='refined_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')
            run_child([PYTHON,ROOT/'scripts'/'mesh_debug.py','--size','1.4','--label',label,'--netgen'],folder/'mesh.log','Generate refined mesh')
            mesh_info=json.loads((ROOT/'validation'/f'{label}_mesh.json').read_text())
            summary['refined_mesh']=mesh_info
            if mesh_info['cells']>512000 or mesh_info['min_sicn']<=0:
                raise RuntimeError('Refined mesh exceeds conservative 512,000-cell Student limit or has nonpositive quality')
            run_child([PYTHON,ROOT/'scripts'/'convert_debug_mesh.py','--label',label],folder/'conversion.log','Convert refined mesh')
            refined=ROOT/'geometry'/f'{label}_mesh_fluent.msh'; optimized=ROOT/'geometry'/'optimized_mesh_fluent.msh'
            INPUT_HASHES[refined]=digest(refined)
            summary['refined_fluent_mesh_sha256']=INPUT_HASHES[refined]
            ref=solve(folder,refined,'refined_dt1_h10',600,1,10); summary['reference_screen']=screen(ref,'refined_dt1_h10')
            opt=solve(folder,optimized,'optimized_dt1_h10',600,1,10); summary['optimized_screen']=screen(opt,'optimized_dt1_h10')
            summary['mesh_difference_K']=compare(ref,opt,'mesh verification',MESH_TOL)
            dt2=solve(folder,refined,'refined_dt2_h10',600,2,10); summary['dt2_screen']=screen(dt2,'refined_dt2_h10')
            summary['time_step_difference_K']=compare(ref,dt2,'time-step verification',TIME_TOL)
            h5=solve(folder,refined,'refined_dt1_h5',600,1,5); summary['h5_screen']=screen(h5,'refined_dt1_h5')
            summary['convection_cadence_difference_K']=compare(ref,h5,'convection-update verification',TIME_TOL)
            summary['verification_passed']=True
            prod=solve(folder,refined,'production',36000,1,10,1800,2)
            for second in range(1800,36001,1800): validate_checkpoint(folder,'production',second)
            summary['production_screen']=screen(prod,'production')
            summary['results']=outputs(folder,prod)
            for second in (1800,36000):
                run_child([PYTHON,ROOT/'scripts'/'overnight_contour.py',folder,'production',second],folder/f'contour_{second}.log',f'Export contour at {second} s')
            summary['status']='success'
            summary['limitations']='Conduction-only; internal buoyancy and sealed-tube pressure are not modeled. The 2 s step and 10 s convection cadence were compared only over the initial 600 s.'
    except BaseException as exc:
        summary['status']='failed'; summary['error']=str(exc); summary['traceback']=traceback.format_exc()
        print(summary['traceback'],flush=True)
    finally:
        if lock is not None:
            lock.seek(0); msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1); lock.close()
        summary['finished']=datetime.now().isoformat(timespec='seconds')
        summary['stage_stats']=STAGE_STATS
        (folder/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
        make_report(folder,summary)
        print(f"Status: {summary['status']}; summary: {folder/'summary.json'}",flush=True)
    return 0 if summary['status'] in ('success','smoke_passed') else 1

if __name__=='__main__':
    sys.exit(main())
