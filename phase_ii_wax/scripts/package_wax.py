"""Package completed RT60-only Fluent results, never a comparative claim."""
import json, shutil, sys, zipfile
from pathlib import Path
import pandas as pd
folder=Path(sys.argv[1]).resolve(); root=Path(__file__).resolve().parents[1]; parent=root.parent
summary=json.loads((folder/'summary.json').read_text(encoding='utf-8'))
if summary.get('mode')!='rt60_only' or summary.get('status')!='numerical_checks_passed' or not summary.get('verification_passed') or 'production_screen' not in summary.get('rt60',{}):
    raise RuntimeError('Packaging requires a completed, screened RT60-only production run')
d=pd.read_csv(folder/'rt60_temperature_300s.csv')
if d.time_s.tolist()!=list(range(0,36001,300)): raise RuntimeError('RT60 must contain exactly 121 observations')
sub=folder/'faculty_submission'; sub.mkdir()
for name in ('native','results','figures','materials','scripts','validation'): (sub/name).mkdir()
files=[]
for ext in ('cas.h5','dat.h5'): files.append((folder/f'rt60_production_final.{ext}',sub/'native'/f'rt60.{ext}'))
for name in ('rt60_temperature_300s.csv','analytical_rt60.csv','analytical_sensitivity.csv'):
    files.append((folder/name,sub/'results'/name))
for f in folder.glob('*.png'): files.append((f,sub/'figures'/f.name))
for f in (root/'materials').iterdir():
    if f.is_file(): files.append((f,sub/'materials'/f.name))
repro=sub/'scripts'
for f in (root/'scripts').glob('*.py'): files.append((f,repro/'phase_ii'/'scripts'/f.name))
for f in (root/'config.yaml',root/'run_comparison.py',root/'run_comparison.bat'):
    files.append((f,repro/'phase_ii'/f.name))
for f in (root/'materials').iterdir():
    if f.is_file(): files.append((f,repro/'phase_ii'/'materials'/f.name))
for f in (parent/'scripts'/'analytical_baseline.py',parent/'scripts'/'overnight_contour.py',parent/'scripts'/'verify_checkpoint.py'):
    files.append((f,repro/'scripts'/f.name))
for f in (parent/'config.yaml',parent/'run_overnight.py',parent/'requirements.txt'): files.append((f,repro/f.name))
files.extend([(parent/'geometry'/'prepared_metadata.json',repro/'geometry'/'prepared_metadata.json'),
              (parent/'materials'/'syltherm_800_saturated_liquid.csv',repro/'materials'/'syltherm_800_saturated_liquid.csv')])
for name in ('summary.json','analytical_summary.json','material_checks.json'):
    files.append((folder/name,sub/'validation'/name))
for variant in ('refined','optimized','time','convection'):
    files.append((folder/f'rt60_{variant}.csv',sub/'validation'/f'rt60_{variant}.csv'))
for src,dst in files:
    if not src.is_file(): raise FileNotFoundError(src)
    if shutil.disk_usage(folder).free-src.stat().st_size < 10*1024**3: raise RuntimeError('Less than 10 GiB free for packaging')
    dst.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,dst)
(repro/'README.md').write_text('Supply the original geometry/optimized_mesh_fluent.msh and geometry/refined_20261201_035807_531673_mesh_fluent.msh, the project-local Python environment, and Fluent 2026 R1. Run phase_ii/run_comparison.bat with --wax-only and the appropriate verified-results directory.\n',encoding='utf-8')
b=summary['rt60']['results']; end=d.iloc[-1]
report=f'''# RT60 wax thermal reference

This is one RT60 wax simulation in the 12 mm inner-diameter, 16 mm outer-diameter serpentine copper tube with assumed 2 mm end caps. Copper and wax start at 75 °C, with stationary ambient air and radiative surroundings at 30 °C. Exterior natural convection uses the horizontal-cylinder correlation and assumed emissivity 0.8. There is no external heating.

The model is a fixed-density, conduction-only transient thermal reference with copper/wax thermal coupling, exterior natural convection and radiation. It does not resolve internal buoyancy, shrinkage, voids, contact changes, pressure or mechanical safety. It is not experimentally validated. Results are for RT60, not all paraffin waxes.

RT60 uses an assumed uniform phase-change distribution across 55–61 °C. The nominal 160 kJ/kg total storage over 53–68 °C includes 30 kJ/kg sensible heat, giving 130 kJ/kg inferred latent energy. The 770 kg/m³ density at 80 °C is an approximation at 75 °C. Liquid fraction is derived locally from the assumed enthalpy relation and volume averaged; it is not Fluent's native solidification model. See materials/rt60_sources.md for uncertainties and references.

Fluent Student 2026 R1 used double precision, first-order transient energy and the 456,556-cell refined mesh. Mesh sensitivity, 5 s versus 2.5 s time-step sensitivity, and 10 s versus 5 s convection-update sensitivity were checked over the first 1,800 s including solidification. Acceptance limits and measured results are in validation/summary.json. These numerical checks do not constitute experimental validation and do not establish later-time accuracy.

The file results/rt60_temperature_300s.csv contains 121 Fluent observations including the initial state. The independent lumped analytical estimate and parameter sensitivity are separately labelled.

| Result | Value |
|---|---:|
| Initial wax mean temperature (°C) | {b['initial_temperature_C']:.4f} |
| Final wax mean temperature (°C) | {b['final_temperature_C']:.4f} |
| Final copper mean temperature (°C) | {end['copper_temperature_C']:.4f} |
| Wax mass (kg) | {b['material_mass_kg']:.6f} |
| Initial wax sensible energy above ambient (J) | {b['initial_material_sensible_J']:.2f} |
| Initial wax latent energy (J) | {b['initial_material_latent_J']:.2f} |
| Initial copper energy above ambient (J) | {b['initial_copper_J']:.2f} |
| Final wax energy above ambient (J) | {end['material_remaining_J']:.4f} |
| Final system energy above ambient (J) | {b['final_system_remaining_J']:.4f} |
| Final volume-mean derived liquid fraction | {b['final_liquid_fraction']:.6f} |

First reported mean liquid fractions ≤0.99 and ≤0.01 occur at {b.get('solidification_onset_first_report_s')} s and {b.get('solidification_completion_first_report_s')} s. These are numerical conventions, not measured phase-transition times. Temperature thresholds, integrated heat loss, energy per mass and volume, normalized energy, and phase fraction are in the data and summary. Near-zero energies can be affected by numerical cancellation.

Open native/rt60.cas.h5 and its matching native/rt60.dat.h5 using Fluent's File → Read → Case & Data. Scripts retain the original project layout; the original meshes and licensed environment are required for reproduction. No Workbench project is claimed.
'''
(sub/'TECHNICAL_REPORT.md').write_text(report,encoding='utf-8')
(sub/'FINAL_STATUS.md').write_text('# Submission status\n\nRT60 wax-only Fluent production and its numerical screens completed. See TECHNICAL_REPORT.md and validation/summary.json.\n',encoding='utf-8')
all_files=[f for f in sub.rglob('*') if f.is_file()]; size=sum(f.stat().st_size for f in all_files)
if shutil.disk_usage(folder).free-size < 10*1024**3: raise RuntimeError('Less than 10 GiB free for archive')
tmp=folder/'faculty_submission.zip.part'; final=folder/'faculty_submission.zip'
with zipfile.ZipFile(tmp,'x',allowZip64=True) as z:
    for f in all_files: z.write(f,f.relative_to(folder),compress_type=zipfile.ZIP_STORED if f.suffix=='.h5' else zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(tmp) as z:
    if z.testzip() is not None: raise RuntimeError('Archive integrity check failed')
tmp.rename(final)
print('RT60 wax submission:',sub,'archive:',final)
