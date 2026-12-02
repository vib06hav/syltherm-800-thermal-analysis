# RT60 wax: partial Fluent results and labelled 10-hour estimate

> **Incomplete Fluent run:** the actual wax simulation stops at **25,690 s (7.14 h)**. The last 35 five-minute temperatures through ten hours are **equilibrium estimates**, not Fluent results. There is no 10-hour Fluent case/data in this repository. The estimated interval is visibly shaded in the figure and each CSV row records its source.

![Actual RT60 temperatures and labelled estimate](figures/wax_temperature_actual_and_estimated.png)

## Results and files

- [Actual-results technical report](ACTUAL_FLUENT_REPORT.md) and [estimate method and limits](METHODS_AND_LIMITATIONS.md).
- [121-row temperature CSV: 86 actual readings and 35 estimates](data/wax_10h_observed_and_estimated.csv).
- [Actual Fluent observations every 10 seconds through 25,690 s](data/actual_Fluent_observations_10s.csv) and [original Fluent reports](data/original_fluent_reports_10s.csv).
- [Liquid fraction](figures/liquid_fraction.png), [latent heat release](figures/latent_released.png), [actual cooling](figures/temperature.png), [energy](figures/energy_remaining.png), [analytical comparison](figures/analytical_comparison.png), [phase contour at 600 s](figures/pcm_derived_liquid_fraction_00600.png), and [exterior contour at the 25,200 s checkpoint](figures/exterior_temperature_25200.png).
- [Verification results](validation/verification_summary.json), [material assumptions](materials/rt60_sources.md), and [reason production stopped](validation/production_failure.txt).

The actual wax mean cooled from 75°C to approximately 30°C by the last recorded time. At ten hours, 30°C is a **constant-ambient equilibrium estimate**. The integrated reported heat loss and Fluent enthalpy decrease differ by about 0.83% over the saved run. The actual 5 s refined mesh, 2.5 s time-step, alternative mesh, and convection-update comparisons pass the selected criteria over the first **1,800 s**, including the solidification interval. The source of the solver's later internal error is not established.

This is a fixed-density, **conduction-only** reference with external natural convection and radiation. Internal convection, contraction, voids and pressure safety are not represented; no experimental validation is claimed. The wax liquid fraction is derived from an assumed enthalpy distribution. RT60's 160 kJ/kg specified over 53–68°C includes sensible heat; the model uses 130 kJ/kg inferred latent heat, not 160 kJ/kg latent heat.

**The original Syltherm case began at 400°C; this RT60 case began at 75°C. They are not an equal-condition comparison.**

## Reproduction and native files

The scripts in this directory capture the RT60 automation and model; the original 7-hour native checkpoint is not hosted here. Reproducing requires Fluent Student 2026 R1, the parent repository's environment and supporting scripts, and its optimized and refined meshes. Those mesh files are available inside the [existing v1.0.0 faculty archive](https://github.com/vib06hav/syltherm-800-thermal-analysis/releases/tag/v1.0.0), under `geometry/`; copy them to the repository's `geometry/` directory. The full RT60 run has not been verified to completion. If independently launching a new wax run, use `phase_ii_wax/run_comparison.bat --wax-only` from Windows; it runs verification first and stops if a check fails. The older Syltherm v1.0.0 release is unchanged.

The labelled temperature estimate can be reproduced without Fluent using `python phase_ii_wax/scripts/generate_estimate_csv.py OUTPUT.csv`. The script reads only the published actual observations and refuses to overwrite an existing file.
