# Final status

The 36,000-second Fluent conduction-only reference simulation completed; the saved 3D double-precision case and matching data were reopened in Fluent. The 121-row five-minute dataset, figures, property data, model scripts, and verification records are in this repository. Native Fluent files are supplied separately in the [faculty submission release archive](https://github.com/vib06hav/syltherm-800-thermal-analysis/releases/download/v1.0.0/faculty_submission.zip).

Initial oil mean: 400°C. Final oil mean: approximately 30°C after 10 hours. Oil mean drop: approximately 370°C. Sensible energy remaining above 30°C is effectively zero at reporting resolution. The originally recorded small nonzero retained fraction was an inconsistent postprocessing calculation; see `validation/overnight_run_audit.md` and `validation/corrected_energy_summary.json`.

The numerical mesh, time-step and convection-update sensitivity comparisons cover only the first 600 s. Internal buoyancy, thermal contraction, pressure and mechanical integrity are outside the model. No experimental validation or phase-change storage is claimed.
