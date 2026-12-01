"""Launch a real local double-precision Fluent solver, query it, and close it."""
import logging
import os
from pathlib import Path
import sys
import traceback

import ansys.fluent.core as pyfluent

ROOT = Path(__file__).resolve().parents[1]
INSTALL = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "ANSYS Inc" / "ANSYS Student" / "v261"
os.environ.setdefault("AWP_ROOT261", str(INSTALL))
logging.basicConfig(filename=ROOT / "logs" / "pyfluent.log", level=logging.DEBUG)
session = None
try:
    print(f"Python: {sys.version}", flush=True)
    print(f"PyFluent: {pyfluent.__version__}", flush=True)
    print(f"AWP_ROOT261: {os.environ['AWP_ROOT261']}", flush=True)
    session = pyfluent.launch_fluent(
        product_version="26.1", mode="solver", dimension=3, precision="double",
        processor_count=2, ui_mode="no_gui", start_timeout=180,
        cwd=str(ROOT / "logs"), cleanup_on_exit=True,
    )
    print(f"CONNECTED: {session.get_fluent_version()}", flush=True)
    print(f"Session type: {type(session).__name__}", flush=True)
finally:
    if session is not None:
        session.exit()
        print("CLOSED cleanly", flush=True)
