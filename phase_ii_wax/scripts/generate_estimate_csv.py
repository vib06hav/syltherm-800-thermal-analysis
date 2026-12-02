"""Recreate the labelled 10-hour equilibrium estimate from published observations."""
import csv,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
if len(sys.argv)!=2: raise SystemExit('Usage: python generate_estimate_csv.py OUTPUT.csv')
source=root/'data'/'actual_Fluent_observations_10s.csv'
with source.open(newline='',encoding='utf-8') as f: rows=list(csv.DictReader(f))
if len(rows)!=2570 or int(float(rows[-1]['time_s']))!=25690: raise RuntimeError('Unexpected observed data')
if any(not (0<float(rows[-1][k])-30<1e-5) for k in ('material_temperature_C','copper_temperature_C')):
    raise RuntimeError('Not sufficiently close to the 30 C ambient')
with Path(sys.argv[1]).open('x',newline='',encoding='utf-8') as f:
    w=csv.writer(f);w.writerow(['time_s','time_minutes','time_hours','wax_temperature_C','copper_temperature_C','value_source'])
    for r in rows:
        t=int(float(r['time_s']))
        if t%300==0:w.writerow([t,t/60,t/3600,f"{float(r['material_temperature_C']):.10f}",f"{float(r['copper_temperature_C']):.10f}",'actual_Fluent_output'])
    for t in range(25800,36001,300):w.writerow([t,t/60,t/3600,'30.0000000000','30.0000000000','equilibrium_estimate_NOT_Fluent_output'])
