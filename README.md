# Syltherm 800 thermal energy retention

> **RT60 wax update:** [View the partial wax results and labelled ten-hour temperature estimate](phase_ii_wax/README.md). The Fluent wax run stopped at 7.14 h; the final 35 five-minute values are estimates, and the 75°C wax case is not an equal-condition comparison with the 400°C Syltherm case.

A ten-hour ANSYS Fluent study of cooling in a sealed serpentine copper tube. This repository contains the model inputs, automation, material data, numerical checks and results for a **fixed-density, conduction-only transient thermal reference**. External heat loss is represented by natural convection and thermal radiation.

**[Download the verified faculty submission, including the native Fluent case and data](https://github.com/vib06hav/syltherm-800-thermal-analysis/releases/download/v1.0.0/faculty_submission.zip)** · [Technical report](TECHNICAL_REPORT.md) · [121 temperature readings](data/faculty_temperature_121.csv) · [Verification audit](validation/overnight_run_audit.md)

## Overview

Thermal storage can help bridge the gap between solar heat availability and demand. This project isolates the **discharge stage**: a tube and its heat-transfer fluid are assumed to have already reached 400°C, and their subsequent cooling to an ambient environment is computed. It is a numerical reference, not a simulation of solar collection or a physical experiment.

## Physical system

| Parameter | Value |
| --- | --- |
| Tube | Serpentine copper, 12 mm inner diameter, 16 mm outer diameter, 2 mm wall |
| End caps | Flat copper disks, assumed 2 mm thick |
| Fluid | Syltherm 800; fixed reference density 547 kg/m³ |
| Initial temperature | 400°C, oil and copper |
| Ambient and radiative temperature | 30°C |
| External surface | Blackened; assumed emissivity 0.8 |
| Duration and reporting | 36,000 s; 121 observations every 300 s |

The source STEP geometry is authoritative. The tube is assumed to lie in a horizontal plane, with still external air and no external heating or insulation.

## Methodology

OpenCASCADE/Gmsh preparation forms a separate sealed oil volume and copper body with shared thermal interfaces. The production mesh has 456,556 tetrahedral cells. Fluent 2026 R1 solves the transient energy equation in double precision with oil flow disabled. Oil heat capacity and thermal conductivity use piecewise-linear manufacturer data with kelvin breakpoints; copper uses a temperature-dependent heat-capacity table. Viscosity is tabulated for completeness but does not drive motion in this model.

An isolated horizontal-cylinder Churchill–Chu correlation provides a natural-convection coefficient, updated from the exterior area-average temperature every 10 s. A Fluent Mixed boundary adds nonlinear radiation to a 30°C environment. The numerical time step is 1 s until 600 s and 2 s thereafter. A separate lumped energy balance provides an independent analytical comparison. Python, PyFluent and the mesh utilities automate preparation, reports, checkpoints and postprocessing.

## Results

| Time | Mean oil temperature | Mean copper temperature |
| ---: | ---: | ---: |
| 0 min | 400.00°C | 400.00°C |
| 5 min | 209.33°C | 185.43°C |
| 10 min | 121.07°C | 113.72°C |
| 30 min | 42.66°C | 42.09°C |
| 60 min | 31.39°C | 31.35°C |
| 120 min | 30.04°C | 30.04°C |
| 600 min | approximately 30.00°C | approximately 30.00°C |

The predicted oil mean drops approximately 370°C over ten hours. Sensible energy remaining above 30°C is **effectively zero at reporting resolution**. An earlier summary used an inconsistent copper heat-capacity integration and reported a spurious small nonzero fraction; [the audit](validation/overnight_run_audit.md) and [corrected energy summary](validation/corrected_energy_summary.json) explain the correction.

Under the stated exposed-tube assumptions, the reference cools rapidly: this geometry provides little long-duration retention without a lower-loss boundary. That is a conclusion about this simplified model, not a measured storage-system performance.

![Oil and copper cooling over ten hours](figures/temperature.png)

![Analytical and Fluent temperature comparison](figures/analytical_comparison.png)

The 30-minute contour uses an expanded color scale; the ten-hour contour uses a fixed 30–400°C scale to avoid exaggerating near-ambient numerical noise. They show exterior surface-element temperatures, not internal oil contours.

![Exterior surface elements at 30 minutes](figures/contour_1800.png)

![Exterior surface elements at 10 hours, fixed color scale](figures/contour_36000_fixed_scale.png)

## Numerical verification

**The mesh, time-step and convection-update comparisons cover the first 600 seconds only.** The values below are maximum oil/copper mean-temperature differences across those sampled intervals; they do not establish accuracy over the rest of the run.

| Screening check | Recorded result | Criterion |
| --- | --- | --- |
| Refined versus optimized mesh | 0.129 / 0.044 K | < 1 K |
| 1 s versus 2 s time step | 0.305 / 0.279 K | < 1 K |
| 10 s versus 5 s convection update | 0.055 / 0.053 K | < 1 K |
| Sampled oil maximum above initial temperature | 0.000072 K | < 0.1 K |
| Integrated exterior loss versus enthalpy decrease | 0.528% difference | < 2% |
| Sampled oil and copper mass change | 0% | < 0.01% |

All 121 five-minute observations match the 10-second Fluent output. The final native case and data were reopened together at 36,000 s. The [technical report](TECHNICAL_REPORT.md) and [independent run audit](validation/overnight_run_audit.md) describe the methods and their limits. The earlier pilot assessment is in the release archive.

## Scientific limitations

- Internal oil motion and buoyancy are disabled. Pilot temperature gradients suggest buoyancy could materially change the cooling curve.
- The exterior convection correlation treats segments approximately as isolated horizontal cylinders. Mutual radiation and plume interaction are omitted; emissivity 0.8 is an assumption, not a coating measurement.
- The fixed-density oil is an idealized thermal reference. A completely filled sealed tube undergoing thermal contraction needs additional pressure-dependent physics to represent pressure, void formation or mechanical response. **This study is not a pressure or mechanical-safety assessment.**
- The mechanism modeled is sensible heat storage; no phase-change or latent-heat model is used. There is no experimental validation.

## Reproduction

The successful calculation used Windows, ANSYS Fluent Student **2026 R1**, Python **3.12**, PyFluent **0.45.0**, Gmsh **4.15.2** and the dependencies pinned in [requirements.txt](requirements.txt). A local Fluent Student installation and license are required. The release contains the finished native files; the repository contains the authoritative [STEP](serpentine_tube_ID12_wall2.step), [prepared BRep](geometry/sealed_copper_oil.brep), material table, configuration and scripts. Meshes are generated locally rather than stored in Git. Do not run the long workflow just to inspect the finished results.

In PowerShell, from the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\prepare_meshes.py
.\run_overnight.bat --smoke
.\run_overnight.bat
```

The last command starts verification and, only if the gates pass, the full ten-hour reference run. It may take many hours. Outputs are placed in a new `overnight_runs/` directory. The launcher stops on failed checks, solver errors or less than 10 GiB free disk and preserves completed checkpoints. It does not automatically resume a crashed solve. Leave the computer awake and plugged in. If Fluent Student is not at the standard installation location, set `AWP_ROOT261` to the directory containing the `fluent` folder before running.

The source uses the corrected retained-energy postprocessing. The release preserves the exact runner used for the original calculation alongside its corrected successor. The original release ZIP also includes the native files and the full faculty technical report.

## Open the Fluent solution

Download and extract the [release archive](https://github.com/vib06hav/syltherm-800-thermal-analysis/releases/download/v1.0.0/faculty_submission.zip). In Fluent Student 2026 R1, start **3D double precision**, choose **File → Read → Case & Data**, and select `faculty_submission/fluent/production_final.cas.h5`. Keep the matching `production_final.dat.h5` in the same directory. These are Fluent files, not a Workbench project archive.

## Data and sources

- [Five-minute temperature table](data/faculty_temperature_121.csv) and [10-second Fluent reports](data/production.csv).
- [Sensitivity datasets](data/) and [material table](materials/syltherm_800_saturated_liquid.csv).
- [Sources and attribution](references/README.md).

No open-source license is specified for this repository. Third-party documentation remains subject to the respective owner's terms.
