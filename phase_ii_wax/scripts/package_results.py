"""Curate only completed comparative results; do not include temporary checkpoints."""
import json, shutil, sys, zipfile
from pathlib import Path
import pandas as pd
folder=Path(sys.argv[1]).resolve(); root=Path(__file__).resolve().parents[1]; parent=root.parent
summary=json.loads((folder/'summary.json').read_text())
if summary['status']!='numerical_checks_passed' or not summary.get('verification_passed'): raise RuntimeError('Packaging requires passed numerical gates')
sub=folder/'faculty_submission'; sub.mkdir()
for group in ('native','results','figures','materials','scripts','validation'): (sub/group).mkdir()
files=[]
for mat in ('syltherm','rt60'):
    for ext in ('cas.h5','dat.h5'): files.append((folder/f'{mat}_production_final.{ext}',sub/'native'/f'{mat}.{ext}'))
    for name in (f'{mat}_temperature_300s.csv',f'analytical_{mat}.csv'): files.append((folder/name,sub/'results'/name))
for name in ('comparative_300s.csv','analytical_sensitivity.csv'):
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
for f in (parent/'config.yaml',parent/'run_overnight.py',parent/'requirements.txt'):
    files.append((f,repro/f.name))
files.append((parent/'geometry'/'prepared_metadata.json',repro/'geometry'/'prepared_metadata.json'))
files.append((parent/'materials'/'syltherm_800_saturated_liquid.csv',repro/'materials'/'syltherm_800_saturated_liquid.csv'))
for name in ('summary.json','analytical_summary.json','material_checks.json'): files.append((folder/name,sub/'validation'/name))
for source,dest in files:
    if not source.is_file(): raise FileNotFoundError(source)
    if shutil.disk_usage(folder).free-source.stat().st_size < 10*1024**3: raise RuntimeError('Insufficient disk for safe packaging')
    dest.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(source,dest)
(repro/'README.md').write_text('Reproduction copy retaining project layout. Supply the original geometry/optimized_mesh_fluent.msh and geometry/refined_20261201_035807_531673_mesh_fluent.msh, install requirements in a project-local .venv, and use ANSYS Fluent Student 2026 R1 with a valid license. Use phase_ii/run_comparison.bat; simulations are long and verification can stop the run.\n',encoding='utf-8')
a=summary['syltherm']['results']; b=summary['rt60']['results']
syl=pd.read_csv(sub/'results'/'syltherm_temperature_300s.csv'); pcm=pd.read_csv(sub/'results'/'rt60_temperature_300s.csv')
report=f'''# Comparative thermal-retention study: Syltherm 800 and RT60

## Scope and methodology

The two equal-volume cases use the same 12 mm internal diameter, 16 mm external diameter serpentine copper tube with 2 mm assumed sealed end caps. Both start at 75 °C; ambient air and the radiative surroundings are at 30 °C. Exterior heat loss uses the prior horizontal-cylinder natural-convection engineering correlation, updated during the transient, plus nonlinear radiation with an assumed emissivity of 0.8. Geometry and orientation assumptions are inherited from the prior study. There is no applied heating.

These are fixed-density, conduction-only transient thermal references with coupled oil/copper interfaces. Internal buoyancy, RT60 contraction and void formation, changes in thermal contact, and internal pressure are not modeled. This is not experimental validation, a full natural-convection CFD model, or evidence of pressure safety.

RT60's 160 kJ/kg total storage over 53–68 °C includes 30 kJ/kg sensible heat for an assumed constant 2 kJ/(kg K) specific heat; the remaining 130 kJ/kg is the derived latent contribution. Its distribution over 55–61 °C is assumed uniform with small table shoulders; it is not a recovered manufacturer cooling curve. RT60 at 770 kg/m³ is the 80 °C liquid-density approximation applied at 75 °C. Syltherm density at 75 °C is interpolated from the supplied manufacturer-derived table. Both densities are fixed. PCM phase fractions are model-derived cellwise from this enthalpy curve and then volume averaged. The derived field is not Fluent's native solidification model. Material references and uncertainties appear in materials/rt60_sources.md.

## Solver and numerical checks

ANSYS Fluent Student 2026 R1, double precision, transient first-order energy equation, no flow, temperature-dependent heat capacity and conductivity, and the 456,556-cell refined tetrahedral mesh were used. The 5 s step, 10 s convection-update cadence, and refined mesh were screened against 2.5 s steps, 5 s convection updates, and the optimized mesh for each case for the first 1,800 s, including RT60 solidification according to the pipeline's 1%/99% fraction criteria. Temperature differences were limited to 1 K, mean phase-fraction differences to 0.05, total energy error to 2%, mass drift to 0.01%, and overshoot to 0.1 K. Fluent's measured mesh-quality values and numerical differences are in validation/summary.json. These checks do not establish experimental accuracy or prove all later-time discretization errors are bounded. The sensitivity CSV is an independent lumped-model parameter study, not Fluent output.

## Results

Each case contains 121 native-solver observations from 0 to 36,000 s, sampled every 300 s. Full solver report values and raw screening results are recorded in the run folder.

| Quantity | Syltherm | RT60 |
|---|---:|---:|
| Initial material temperature (°C) | {a['initial_temperature_C']:.4f} | {b['initial_temperature_C']:.4f} |
| Final material temperature (°C) | {a['final_temperature_C']:.4f} | {b['final_temperature_C']:.4f} |
| Material mass (kg) | {a['material_mass_kg']:.6f} | {b['material_mass_kg']:.6f} |
| Initial material sensible energy above ambient (J) | {a['initial_material_sensible_J']:.2f} | {b['initial_material_sensible_J']:.2f} |
| Initial material latent energy (J) | {a['initial_material_latent_J']:.2f} | {b['initial_material_latent_J']:.2f} |
| Initial copper energy above ambient (J) | {a['initial_copper_J']:.2f} | {b['initial_copper_J']:.2f} |
| Initial material energy per unit tube volume (J/m³) | {a['initial_material_energy_J_per_m3']:.2f} | {b['initial_material_energy_J_per_m3']:.2f} |
| Initial material energy per unit mass (J/kg) | {a['initial_material_energy_J_per_kg']:.2f} | {b['initial_material_energy_J_per_kg']:.2f} |
| Final calculated whole-system remaining energy (J) | {a['final_system_remaining_J']:.4f} | {b['final_system_remaining_J']:.4f} |

Threshold values in validation/summary.json are the first solver reporting time at or below each temperature. The initial and final volume-averaged liquid fractions are {b['initial_liquid_fraction']:.6f} and {b['final_liquid_fraction']:.6f}. Derived PCM onset and completion are the first reporting times with volume-averaged liquid fraction ≤0.99 and ≤0.01, respectively: {b.get('solidification_onset_first_report_s')} s and {b.get('solidification_completion_first_report_s')} s. This is a numerical convention, not a measured phase-transition time. Temperature, latent energy, total energy and copper-energy time series are in the CSV files; values close to zero remaining energy can exhibit cancellation error and should not be interpreted as exact.

RT60 here represents one particular commercial grade, with an approximate enthalpy curve. The result must not be generalized to all paraffin waxes. Comparisons should consider absolute retained energy and retained percentage as well as temperature.

## Reproduction and native files

Native files are in native/. Open ANSYS Fluent 2026 R1 in double precision, use File → Read → Case & Data, select the .cas.h5 file and its corresponding .dat.h5 when prompted. Reproduction scripts depend on the original project Python environment and original prepared optimized/refined meshes, which are intentionally omitted from this package; see the project workspace. No Workbench archive is claimed.
'''
(sub/'TECHNICAL_REPORT.md').write_text(report,encoding='utf-8')
(sub/'FINAL_STATUS.md').write_text('# Submission status\n\nCompleted equal-condition comparative Fluent simulations and numerical screens. Submit this folder or its accompanying archive. See TECHNICAL_REPORT.md for model limitations and validation/summary.json for actual screening values.\n',encoding='utf-8')
required=[p for p in sub.rglob('*') if p.is_file()]
size=sum(x.stat().st_size for x in required)
if shutil.disk_usage(folder).free-size < 10*1024**3: raise RuntimeError('Insufficient disk for safe archive creation')
temp=folder/'faculty_submission.zip.part'; final=folder/'faculty_submission.zip'
with zipfile.ZipFile(temp,'x',allowZip64=True) as z:
    for f in required: z.write(f,f.relative_to(folder),compress_type=zipfile.ZIP_STORED if f.suffix=='.h5' else zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(temp) as z:
    if z.testzip() is not None: raise RuntimeError('Archive integrity check failed')
temp.rename(final)
print(f'Faculty submission: {sub}; archive: {final}')
