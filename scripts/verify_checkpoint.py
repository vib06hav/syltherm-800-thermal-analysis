"""Open a saved Fluent checkpoint and verify its time and temperature report."""
import math
import os
import sys
from pathlib import Path
import ansys.fluent.core as pyfluent

case=Path(sys.argv[1]); expected=float(sys.argv[2])
os.environ.setdefault('AWP_ROOT261',str(Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'ANSYS Inc'/'ANSYS Student'/'v261'))
s=None
try:
    s=pyfluent.launch_fluent(product_version='26.1',mode='solver',dimension=3,precision='double',processor_count=2,ui_mode='no_gui',start_timeout=180,cwd=str(case.parent))
    s.settings.file.read_case_data(file_name=str(case))
    actual=float(s.settings.solution.run_calculation.transient_controls.flow_time.get_state())
    result=s.settings.solution.report_definitions.compute(report_defs=['oil-mean'])
    temperature=float(result[0]['oil-mean'][0])
    if abs(actual-expected)>1e-6 or not math.isfinite(temperature):
        raise RuntimeError(f'Invalid restored state: time={actual}, oil temperature={temperature}')
    print('CHECKPOINT RESTORED',actual,temperature,flush=True)
finally:
    if s is not None: s.exit()
