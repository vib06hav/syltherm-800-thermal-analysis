# Independent review of overnight run 20261201_035728_587736

The run's `summary.json` reports success. This review reads the saved results without modifying the run directory. The model is a fixed-density, conduction-only reference; it does not predict internal buoyancy, sealed-vessel pressure, or physical pressure safety. The numerical comparisons below cover the first 600 s only, not the entire ten-hour run.

## Checks of actual output

- `production.csv` contains 3,601 records from 0 to 36,000 s at 10 s spacing. `temperature_300s.csv` contains exactly 121 rows at 0, 300, ..., 36,000 s and matches the corresponding raw rows.
- Oil volume-average temperature is 400.000°C at initialization and 30.00000000014°C at 36,000 s. The reported oil mass is constant in all samples; the oil mean decreases monotonically at the sampled times.
- The log contains 18,300 flow-time entries and 18,301 convergence messages, with no `Warning:` or `Error:` strings. Text counting alone does not establish mesh or physical validity.
- Final case and data, plus the final checkpoint pair, are readable HDF5 files with the expected `meshes` and `results` groups. All 21 checkpoint pairs from 0 through 36,000 s at 1,800 s spacing are present. This review did not reopen each checkpoint in Fluent.
- At the time of the independent audit, the original source input SHA-256 hashes matched the archived run summary. Repository scripts have since received path-portability and mesh-bootstrap changes; the original runner is retained in the release archive.
- Independently recomputing comparisons from the saved CSVs gives maximum oil/copper average-temperature differences of 0.129/0.044 K for the refined-versus-optimized mesh, 0.305/0.279 K for 1 s versus 2 s, and 0.055/0.053 K for 10 s versus 5 s convection updates. These pass the run's 1 K screening threshold over 0–600 s only.
- The run's exterior heat-loss and native enthalpy-change totals differ by 0.528%. Flux integration uses a boundary-condition estimate for the initial flux because the native report at initialization is zero before the first solve.

## Retained-energy reporting issue

The original `summary.json` and `validation_report.md` report `remaining_fraction = 5.53215e-5` (0.00553%). This is an artifact of inconsistent copper heat-capacity treatment: Fluent used a piecewise-linear table, while the output summary integrated the continuous Shomate function. Their approximately 11.8 J difference is material when subtracting nearly equal 213 kJ quantities at ambient temperature.

Integrating the **same piecewise-linear oil and copper tables used by Fluent** from 30°C to 400°C gives approximately 213,252.748917 J initially, versus a reported native enthalpy drop of 213,252.748872 J. The residual, approximately 0.000045 J, is at the scale of numerical and report precision; it should not be presented as a precise retention measurement. Both oil and copper averages are within approximately 1.5e-10 K of the ambient temperature. The defensible conclusion for this model is **essentially zero remaining sensible energy above 30°C** after ten hours. The original files are preserved unchanged.

The 456,556-cell refined mesh passed the run's chosen screening checks against the optimized mesh, but only over the first 600 s. The modeled external convection uses an isolated horizontal-cylinder correlation updated from the mean surface temperature, assumes emissivity 0.8 and unit environmental view factor, and omits plume and tube-to-tube radiation effects. The physically important potential for internal buoyancy remains unresolved.
