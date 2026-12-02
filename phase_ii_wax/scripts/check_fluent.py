"""Launch and close the installed Fluent solver in this run's isolated directory."""
import os, sys
from pathlib import Path
import ansys.fluent.core as pyfluent
os.environ.setdefault('AWP_ROOT261',r'C:\Program Files\ANSYS Inc\ANSYS Student\v261')
s=None
try:
    s=pyfluent.launch_fluent(product_version='26.1',mode='solver',dimension=3,precision='double',processor_count=2,ui_mode='no_gui',start_timeout=180,cwd=str(Path(sys.argv[1]).resolve()))
    print('CONNECTED',s.get_fluent_version(),flush=True)
finally:
    if s is not None: s.exit()
