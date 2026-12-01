# Transient cooling of Syltherm 800 in a serpentine copper tube

## Objective and method

This numerical study examines sensible thermal-energy retention during cooling of Syltherm 800 inside a sealed serpentine copper tube. The initial heating stage is assumed complete. The calculation is a **fixed-density, conduction-only transient thermal reference**, with external natural convection and radiation. It is not a solar-heating calculation or a phase-change model.

The supplied STEP geometry specifies a 12 mm inner diameter, 16 mm outer diameter and 2 mm copper wall. Its serpentine centreline and bends were retained. A separate oil volume was formed and two flat, 2 mm thick copper end caps were assumed beyond the original end planes. The prepared CAD oil volume is 147,817 mm³; the production mesh represents about 146,841 mm³. The tube is assumed to lie in a horizontal plane.

## Materials and boundary conditions

The oil was assigned a constant reference density of 547 kg/m³, corresponding to the tabulated saturated-liquid density at 400°C. Its heat capacity, conductivity and viscosity were entered as temperature-dependent piecewise-linear tables; breakpoints were converted to kelvin. Flow equations were disabled, so viscosity does not produce motion in this reference. Copper density was 8,933 kg/m³, conductivity 401 W/(m·K), and heat capacity was represented by a piecewise-linear tabulation of the NIST copper correlation. The oil and copper share a thermally coupled interface without an additional thin-wall thickness.

Both materials started at 400°C (673.15 K). Still air and the radiative surroundings were held at 30°C (303.15 K). There was no external heater or insulation. External natural convection was represented by the Churchill–Chu horizontal-cylinder correlation, recalculated every 10 s from the area-average outer-surface temperature; nonlinear radiation used a Fluent Mixed boundary condition, assumed emissivity 0.8 and unit environmental view factor. The coefficient decreased from approximately 11.93 to 0.64 W/(m²·K) over the run. Tube-to-tube radiation and plume interactions were not resolved.

## Solver and verification

The calculation used ANSYS Fluent Student 2026 R1, a three-dimensional double-precision transient formulation and CPU solving. The production mesh contained 456,556 tetrahedral cells. The numerical time step was 1 s through 600 s and 2 s thereafter, while solution observations were collected every 10 s. The accompanying 121-row CSV samples exactly every 300 s, including the initial condition and 36,000 s.

**All mesh, time-step and convection-update sensitivity comparisons covered the first 600 seconds only.** Against the existing optimized mesh, maximum oil/copper average differences were 0.129/0.044 K. The 1 s versus 2 s comparison gave 0.305/0.279 K; the 10 s versus 5 s convection-update comparison gave 0.055/0.053 K. These met the selected 1 K screening criterion over that interval. Sampled oil mass remained constant. Integrated exterior heat loss was 214.386 kJ, compared with a Fluent mass-averaged enthalpy decrease of 213.253 kJ: a 0.528% difference. Initial exterior flux was evaluated from the initialized boundary condition because the pre-iteration native flux report was zero.

The final native case and data were reopened together in Fluent; the reported flow time was 36,000 s and oil volume-average temperature was 303.15000000014 K. The reopening transcript is included in the faculty submission release archive. Numerical screening is not experimental validation, and the sensitivity checks do not establish accuracy throughout the remaining 35,400 s.

## Results

| Quantity | Result |
| --- | ---: |
| Initial oil volume-average temperature | 400.0°C |
| Final oil volume-average temperature | approximately 30.0°C |
| Final copper volume-average temperature | approximately 30.0°C |
| Oil mean temperature drop | approximately 370.0°C |
| Remaining sensible energy above 30°C | effectively zero at reporting resolution |

Initial sensible energy relative to 30°C, calculated using the same piecewise-linear heat-capacity tables and meshed masses, is approximately 213.253 kJ. The native Fluent enthalpy decrease is also approximately 213.253 kJ. Their tiny difference is within numerical/reporting precision and is not a meaningful retention measurement. The original overnight summary reported a small nonzero retained fraction because it integrated a different copper heat-capacity representation; the original is preserved for traceability and the corrected result is in `validation/corrected_energy_summary.json`.

Graphs show the oil and copper averages, temperature drop, and comparison with the independent lumped analytical baseline. The exterior-element contours show the model at 1,800 s and 36,000 s. The 36,000 s contour uses a fixed 30–400°C scale: auto-scaling at that time exaggerates numerical differences of order 1e-10°C.

## Limitations and sources

The physical sealed tube is idealized. Internal buoyancy is excluded; temperature gradients from the pilot indicate that it could affect the cooling rate. Temperature-dependent saturated-liquid densities are not a pressure-dependent equation of state for a completely filled rigid vessel. Thermal expansion/contraction, possible void formation, pressure and mechanical integrity are outside this model. No pressure-safety or physical-experiment claim follows from these results.

- [Dow Syltherm 800 product information](https://www.dow.com/en-us/pdp.syltherm-800-stabilized-heat-transfer-fluid.39260z.html); the manufacturer property table is preserved in the release archive and transcribed in `materials/`.
- [NIST copper heat capacity](https://webbook.nist.gov/cgi/inchi?ID=C7440508&Table=on&Type=JANAFS) and [copper density and conductivity reference](https://srd.nist.gov/jpcrdreprint/1.555614.pdf).
- Churchill and Chu, “Correlating equations for laminar and turbulent free convection from a horizontal cylinder,” 1975, [DOI 10.1016/0017-9310(75)90222-7](https://doi.org/10.1016/0017-9310(75)90222-7).
- [NIST air conductivity data](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=926438); [NASA black-coating emittance study](https://ntrs.nasa.gov/citations/19950062370), which supports plausibility but does not identify the actual unknown coating.
