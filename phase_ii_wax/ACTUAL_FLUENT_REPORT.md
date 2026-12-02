# RT60 wax cooling — saved partial Fluent results

**Repository note:** Native checkpoint files are not included in this public repository. The numerical tables, verification records and figures are provided below.

**Incomplete run.** The simulation stopped after the actual observation at 25,690 s (7.136 h). The five-minute CSV has 86 actual observations from 0 through 25,500 s. No results were generated for the remaining 10-hour interval. The native case/data pair is a checkpoint at 25,200 s (7 h), not a 36,000 s final solution. It was read by PyFluent FileSession to generate the exterior contour; no claim is made that it was reopened in the Fluent GUI.

## Model

RT60 wax in the existing sealed serpentine copper tube, 12 mm inner and 16 mm outer diameter, starts at 75°C; air and radiation surroundings are 30°C. The 456,556-cell model is a fixed-density, conduction-only transient thermal reference with an approximate exterior natural-convection boundary and nonlinear radiation at assumed emissivity 0.8. Wax density is fixed at the 770 kg/m³ value given at 80°C, used as an approximation at 75°C. Internal buoyancy, shrinkage, voids, contact changes, internal pressure and pressure safety are not modelled. This is not experimental validation.

The RT60 apparent heat-capacity model includes 130 kJ/kg inferred latent energy: the manufacturer's nominal 160 kJ/kg over 53–68°C less 30 kJ/kg sensible energy. Its 55–61°C phase distribution is an assumption because the cooling curve was not retrieved. Phase fraction is calculated cell-by-cell from that assumed relationship and volume averaged; it is not a native Fluent solidification-model output. See materials/rt60_sources.md.

## Saved results

| Quantity | Actual saved result |
|---|---:|
| Initial wax mean temperature | 75.00°C |
| Last observed wax mean temperature, 25,690 s | approximately 30.000000°C |
| Last observed copper mean temperature | approximately 30.000000°C |
| Wax mean temperature drop by last observation | approximately 45.000000°C |
| Initial material sensible energy above 30°C | 10176.09 J |
| Initial material latent energy | 14698.80 J |
| Initial copper sensible energy | 18084.56 J |
| Last model-derived mean liquid fraction | 0.000000 |
| Integrated exterior heat loss through 25,690 s | 43319.28 J |
| Fluent enthalpy decrease through 25,690 s | 42959.60 J |
| Heat-loss versus enthalpy difference | 0.830% |

The calculated raw whole-system remaining energy is -0.1435 J due to small numerical/reference integration offsets. It is effectively zero at the reporting resolution; a negative value is not physically meaningful. The raw estimates are retained in the CSV. Since the final actual temperature is extremely close to ambient, further cooling would have little effect under this model, but a 36,000 s result has not been calculated and is not represented here.

First recorded times at or below 60, 55, 50 and 40°C are 420, 1080, 1350 and 1910 s. First recorded mean liquid fractions ≤0.99 and ≤0.01 occur at 280 and 1290 s. These use 10-second output resolution and numerical conventions rather than measured phase-transition times.

## Verification and comparison

Mesh, 5 s versus 2.5 s time-step and 10 s versus 5 s convection-update screening were performed for the first 1,800 s, including solidification. The 5-second refined reference passed its 2% energy criterion with a discrepancy of 0.848%. These tests do not establish experimental accuracy or later-time discretization bounds. The screening datasets and numerical summary are in validation/; production_failure.txt describes the error.

The earlier completed Syltherm run started at 400°C, while this RT60 run started at 75°C. Their cooling curves and energy retention cannot be treated as an equal-initial-condition material comparison. The plotted analytical baseline is separate from the actual Fluent results.

The plots and CSV cover actual saved times only. The exterior temperature contours use native checkpoints at 1,800 and 25,200 s; the 25,200 s contour uses a fixed 30–75°C scale because automatic scaling exaggerates the tiny near-ambient differences. The wax temperature and phase plots use saved cell-centre data at 600 and 1,200 s. Native case/data files should be kept together.
